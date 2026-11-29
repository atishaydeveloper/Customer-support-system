import os
import re
import math
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
from typing import Any

from dotenv import load_dotenv
import pymupdf4llm
from langchain_text_splitters import MarkdownHeaderTextSplitter
from azure.core.credentials import AzureKeyCredential
from azure.ai.inference import EmbeddingsClient
from azure.search.documents import SearchClient

load_dotenv()
load_dotenv("../.env")

AZURE_SEARCH_ENDPOINT = os.getenv("AZURE_SEARCH_ENDPOINT")
AZURE_SEARCH_ADMIN_KEY = os.getenv("AZURE_SEARCH_ADMIN_KEY")
INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX", "crackers-customer-support-v2")

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
EMBEDDING_KEY = os.getenv("EMBEDDING_KEY")
EMBEDDING_MODEL = os.getenv("EMBEDDING_DEPLOYMENT")

PAGE_PATTERN = re.compile(r"<!-- PAGE: (\d+) -->")
HEADERS_TO_SPLIT_ON = [
    ("#", "Header 1"),
    ("##", "Header 2"),
    ("###", "Header 3"),
    ("####", "Header 4"),
]
BATCH_SIZE = 16

def _create_search_client() -> SearchClient:
    return SearchClient(
        endpoint=AZURE_SEARCH_ENDPOINT,
        index_name=INDEX_NAME,
        credential=AzureKeyCredential(AZURE_SEARCH_ADMIN_KEY),
    )

def _create_embedding_client() -> EmbeddingsClient:
    return EmbeddingsClient(
        endpoint=AZURE_OPENAI_ENDPOINT,
        credential=AzureKeyCredential(EMBEDDING_KEY),
    )

def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().casefold())

def _remove_boilerplate(documents, max_length=120, min_freq=3):
    occurrences = defaultdict(set)
    for doc in documents:
        content = doc.page_content.strip()
        if content and len(content) <= max_length:
            normalized = _normalize_text(content)
            pages = [int(p) for p in PAGE_PATTERN.findall(content)]
            if pages:
                occurrences[normalized].update(pages)

    boilerplate = {
        text for text, pages in occurrences.items() if len(pages) >= min_freq
    }

    cleaned = []
    for doc in documents:
        content = doc.page_content.strip()
        if _normalize_text(content) not in boilerplate:
            cleaned.append(doc)
    return cleaned if cleaned else documents

def process_and_ingest_pdf(
    pdf_bytes: bytes,
    file_name: str,
    company_id: str,
    document_id: str,
    title: str | None = None,
) -> dict[str, Any]:
    """
    Full pipeline to extract, chunk, embed, and upload any company's PDF to the shared index.
    """
    doc_title = title or file_name.replace(".pdf", "").replace("_", " ").title()

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name

    try:
        # 1. Extraction via pymupdf4llm
        markdown_pages = pymupdf4llm.to_markdown(tmp_path, page_chunks=True)
        total_pages = len(markdown_pages)

        markdown_full = "\n\n".join(
            f"<!-- PAGE: {page.get('metadata', {}).get('page_number', i + 1)} -->\n{page.get('text', '')}"
            for i, page in enumerate(markdown_pages)
        )

        # 2. Structural chunking
        splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=HEADERS_TO_SPLIT_ON,
            strip_headers=False,
        )
        raw_chunks = splitter.split_text(markdown_full)

        # 3. Boilerplate removal
        filtered_chunks = _remove_boilerplate(raw_chunks)

        # 4. Enrich chunk metadata
        search_docs = []
        now_iso = datetime.now(timezone.utc).isoformat()

        for idx, doc in enumerate(filtered_chunks):
            content = doc.page_content.strip()
            if not content:
                continue

            page_matches = PAGE_PATTERN.findall(content)
            page_numbers = [int(p) for p in page_matches] if page_matches else [1]
            cleaned_content = PAGE_PATTERN.sub("", content).strip()

            headers = [
                doc.metadata.get("Header 1"),
                doc.metadata.get("Header 2"),
                doc.metadata.get("Header 3"),
                doc.metadata.get("Header 4"),
            ]
            section_path = " > ".join([h for h in headers if h]) or "General"

            # Unique deterministic chunk key (letters, digits, dashes, underscores)
            chunk_key = re.sub(r"[^a-zA-Z0-9_\-=]", "_", f"{company_id}-{document_id}-{idx}")

            search_docs.append({
                "chunk_id": chunk_key,
                "company_id": company_id,
                "document_id": document_id,
                "document_title": doc_title,
                "source_uri": file_name,
                "version": "1.0",
                "effective_date": now_iso,
                "is_active": True,
                "chunk_sequence": idx,
                "section_path": section_path,
                "page_numbers": page_numbers,
                "content": cleaned_content,
            })

        if not search_docs:
            raise ValueError(f"No extractable text chunks found in {file_name}.")

        # 5. Generate embeddings in batches
        embedding_client = _create_embedding_client()
        contents = [d["content"] for d in search_docs]

        for i in range(0, len(contents), BATCH_SIZE):
            batch = contents[i : i + BATCH_SIZE]
            response = embedding_client.embed(
                input=batch,
                model=EMBEDDING_MODEL,
            )
            for j, item in enumerate(response.data):
                search_docs[i + j]["content_vector"] = item.embedding

        # 6. Upload to shared Azure AI Search index
        search_client = _create_search_client()
        for i in range(0, len(search_docs), BATCH_SIZE):
            batch = search_docs[i : i + BATCH_SIZE]
            upload_results = search_client.upload_documents(documents=batch)
            for res in upload_results:
                if not res.succeeded:
                    raise RuntimeError(f"Failed to index chunk {res.key}: {res.error_message}")

        return {
            "pages": total_pages,
            "chunks": len(search_docs),
            "title": doc_title,
        }

    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
