import re
from pathlib import Path

markdown_path = Path("customer_support/ingestion/extracted/document.md")
text = markdown_path.read_text(encoding="utf-8")

pattern = re.compile(r"Version 2\.0\s*•\s*Page\s+(\d+)")

for match in pattern.finditer(text):
    page_number = match.group(1)

    start = max(0, match.start() - 100)
    end = min(len(text), match.end() + 150)

    print("\n" + "=" * 70)
    print(f"PAGE MARKER: {page_number}")
    print(repr(text[start:end]))