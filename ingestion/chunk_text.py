import re
from pathlib import Path
from collections import defaultdict
import re
from langchain_text_splitters import MarkdownHeaderTextSplitter

#initialize variables
MARKDOWN_PATH = Path(
    "customer_support/ingestion/extracted/document.md"
)

HEADERS_TO_SPLIT_ON = [
    ("#", "Header 1"),
    ("##", "Header 2"),
    ("###", "Header 3"),
    ("####", "Header 4"),
]

PAGE_PATTERN = re.compile(r"<!-- PAGE: (\d+) -->")

DOCUMENT_ID = "crackers-customer-support-kb"

DOCUMENT_TITLE = "Crackers Customer Support Knowledge Base"

DOCUMENT_VERSION = "2.0"

EFFECTIVE_DATE = "2026-11-18T00:00:00Z"

DOCUMENT_ACTIVE = True

SOURCE_URI = (
    "customer_support/knowledge_base/data/"
    "Crackers_Complete_Customer_Support_Knowledge_Base_v2.pdf"
)

# main function
def normalize_text(text: str) -> str:
    """Normalize text for duplicate detection."""
    text = text.strip().casefold()
    text = re.sub(r"\s+", " ", text)
    return text


def remove_boilerplate_chunks(documents, max_length=120, min_page_frequency=3):
    """
    Remove short chunks that repeat across multiple pages.

    A chunk is considered boilerplate when:
    - Its content is relatively short.
    - The same normalized content appears on at least
      `min_page_frequency` distinct pages.
    """

    occurrences = defaultdict(set)

    # Identify repeated short chunks.
    for index, document in enumerate(documents):
        content = document.page_content.strip()

        if not content or len(content) > max_length:
            continue

        normalized = normalize_text(content)

        page_numbers = document.metadata.get("page_numbers", [])

        for page_number in page_numbers:
            occurrences[normalized].add(page_number)

    # Identify boilerplate candidates.
    boilerplate = {
        text
        for text, pages in occurrences.items()
        if len(pages) >= min_page_frequency
    }

    # Remove only matching chunks.
    filtered_documents = []

    removed_documents = []

    for document in documents:
        normalized = normalize_text(document.page_content)

        if normalized in boilerplate:
            removed_documents.append(document)
        else:
            filtered_documents.append(document)

    print("\n========== BOILERPLATE DETECTION ==========")
    print(f"Original chunks: {len(documents)}")
    print(f"Removed chunks: {len(removed_documents)}")
    print(f"Remaining chunks: {len(filtered_documents)}")

    if removed_documents:
        print("\nRemoved content:")
        for document in removed_documents:
            print(
                f"Pages: {document.metadata.get('page_numbers', [])} | "
                f"Content: {document.page_content[:100]!r}"
            )

    return filtered_documents

def enrich_chunk_metadata(documents):
    """
    Add document-level and chunk-level metadata
    to structurally generated chunks.
    """

    for index, document in enumerate(documents, start=1):

        metadata = document.metadata

        # Build hierarchical section path.
        section_headers = [
            metadata.get(header_name)
            for _, header_name in HEADERS_TO_SPLIT_ON
            if metadata.get(header_name)
        ]

        section_path = " > ".join(section_headers)

        # Generate deterministic chunk identifier.
        safe_version = DOCUMENT_VERSION.replace(".", "_")

        chunk_id = f"{DOCUMENT_ID}-v{safe_version}-{index:04d}"

        # Add document and chunk metadata.
        metadata.update({

            # Document-level metadata
            "document_id": DOCUMENT_ID,
            "document_title": DOCUMENT_TITLE,
            "source_uri": SOURCE_URI,
            "version": DOCUMENT_VERSION,
            "effective_date": EFFECTIVE_DATE,
            "is_active": DOCUMENT_ACTIVE,

            # Chunk-level metadata
            "chunk_id": chunk_id,
            "chunk_sequence": index,
            "section_path": section_path,

        })

        document.metadata = metadata

    return documents

def extract_page_segments(markdown_text):
    """Extract Markdown content with its physical PDF page number."""

    matches = list(PAGE_PATTERN.finditer(markdown_text))

    pages = []

    for index, match in enumerate(matches):
        page_number = int(match.group(1))

        start = match.end()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(markdown_text)
        )

        content = markdown_text[start:end].strip()

        pages.append({
            "page_number": page_number,
            "content": content
        })

    return pages


def clean_heading_metadata(metadata):
    """Remove Markdown formatting from heading metadata."""

    cleaned = {}

    for key, value in metadata.items():
        cleaned[key] = (
            value.strip()
            .removeprefix("**")
            .removesuffix("**")
            .strip()
        )

    return cleaned


def chunk_document(markdown_text):
    """Perform structural chunking while retaining page provenance."""

    pages = extract_page_segments(markdown_text)

    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=HEADERS_TO_SPLIT_ON,
        strip_headers=False
    )

    documents = []
    heading_context = {}

    for page in pages:

        page_documents = splitter.split_text(page["content"])


        for document in page_documents:

            metadata = clean_heading_metadata(document.metadata)

            # Update heading context.
            for key in HEADERS_TO_SPLIT_ON:
                metadata_key = key[1]

                if metadata_key in metadata:
                    heading_context[metadata_key] = metadata[metadata_key]

                    # Remove deeper heading levels when a parent changes.
                    current_level = HEADERS_TO_SPLIT_ON.index(key)

                    for deeper_key in HEADERS_TO_SPLIT_ON[current_level + 1:]:
                        heading_context.pop(deeper_key[1], None)

            document.metadata = {
                **heading_context,
                "page_numbers": [page["page_number"]]
            }

            documents.append(document)

    return documents

def validate_chunks(documents):

    assert documents, "No chunks generated."

    chunk_ids = [
        doc.metadata["chunk_id"]
        for doc in documents
    ]

    # Check unique chunk IDs.
    assert len(chunk_ids) == len(set(chunk_ids)), (
        "Duplicate chunk IDs detected."
    )

    required_fields = [
        "document_id",
        "document_title",
        "source_uri",
        "version",
        "effective_date",
        "is_active",
        "chunk_id",
        "chunk_sequence",
        "section_path",
        "page_numbers",
    ]

    for index, document in enumerate(documents, start=1):

        metadata = document.metadata

        missing_fields = [
            field
            for field in required_fields
            if field not in metadata
        ]

        assert not missing_fields, (
            f"Chunk {index} is missing metadata: {missing_fields}"
        )

        assert document.page_content.strip(), (
            f"Chunk {index} has empty content."
        )

        assert metadata["chunk_sequence"] == index, (
            f"Incorrect sequence number in chunk {index}."
        )

        assert metadata["page_numbers"], (
            f"Chunk {index} has no page provenance."
        )

    print("\n========== VALIDATION ==========")
    print("All chunks passed metadata validation.")


def load_and_chunk_document():
    """
    Load Markdown, perform structural chunking,
    remove boilerplate, enrich metadata and validate chunks.
    """

    markdown_text = MARKDOWN_PATH.read_text(encoding="utf-8")

    # 1. Structural chunking
    documents = chunk_document(markdown_text)

    # 2. Remove repeated boilerplate
    documents = remove_boilerplate_chunks(documents)

    # 3. Enrich metadata
    documents = enrich_chunk_metadata(documents)

    # 4. Validate chunks
    validate_chunks(documents)

    return documents

if __name__ == "__main__":

    documents = load_and_chunk_document()

    print("\n========== CHUNK DISTRIBUTION ==========")

    for i, doc in enumerate(documents):

        content = doc.page_content
        metadata = doc.metadata

        print(f"\nChunk {i + 1}")
        print(f"Metadata: {metadata}")
        print(f"Characters: {len(content)}")
        print(f"Words: {len(content.split())}")
        print(f"Preview: {content[:180].replace(chr(10), ' ')}")

    print("\n========== SIZE SUMMARY ==========")

    sizes = [len(doc.page_content) for doc in documents]

    print(f"Total chunks: {len(sizes)}")
    print(f"Smallest: {min(sizes)} characters")
    print(f"Largest: {max(sizes)} characters")
    print(f"Average: {sum(sizes) / len(sizes):.2f} characters")
    print(f"Above 2,000: {sum(s > 2000 for s in sizes)}")
    print(f"Above 3,000: {sum(s > 3000 for s in sizes)}")

    print("\n========== EXAMPLE CHUNK ==========")
    print(documents[0].page_content)

    print("\n========== EXAMPLE CHUNK METADATA ==========")
    print(documents[0].metadata)