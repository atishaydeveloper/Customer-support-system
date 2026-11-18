import pymupdf4llm
from pathlib import Path

PDF_PATH = (
    Path("customer_support")
    / "knowledge_base"
    / "data"
    / "Crackers_Complete_Customer_Support_Knowledge_Base_v2.pdf"
)

OUTPUT_DIR = Path("customer_support/ingestion/extracted")

MARKDOWN_PATH = OUTPUT_DIR / "document.md"
JSON_PATH = OUTPUT_DIR / "document.json"


def extract_pdf(pdf_path: Path):

    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF not found: {pdf_path.resolve()}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Markdown extraction
    markdown_pages = pymupdf4llm.to_markdown(
        str(pdf_path),
        page_chunks=True
    )

    # Inspect page-level extraction
    for page in markdown_pages:
        print(
            f"Page: {page['metadata']['page_number']} | "
            f"Characters: {len(page['text'])}"
        )

    # Combine page-level Markdown while preserving page boundaries
    markdown = "\n\n".join(
        f"<!-- PAGE: {page['metadata']['page_number']} -->\n"
        f"{page['text']}"
        for page in markdown_pages
    )

    MARKDOWN_PATH.write_text(markdown, encoding="utf-8")

    # Structured JSON extraction
    structured_data = pymupdf4llm.to_json(
        str(pdf_path)
    )

    JSON_PATH.write_text(
        structured_data,
        encoding="utf-8"
    )

    print("Extraction completed.")
    print(f"Markdown: {MARKDOWN_PATH.resolve()}")
    print(f"JSON: {JSON_PATH.resolve()}")


if __name__ == "__main__":
    extract_pdf(PDF_PATH)