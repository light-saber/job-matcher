"""Resume file format extraction."""

from io import BytesIO
from pathlib import Path


ALLOWED = {".pdf", ".docx", ".txt", ".md"}


def parse_resume(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise ValueError("Upload a PDF, DOCX, TXT, or MD file.")
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages)
        elif suffix == ".docx":
            from docx import Document
            text = "\n".join(paragraph.text for paragraph in Document(BytesIO(content)).paragraphs)
        else:
            text = content.decode("utf-8-sig")
    except Exception as exc:
        raise ValueError("Could not read this resume file. Check that it is valid and try again.") from exc
    text = text.strip()
    if not text:
        raise ValueError("This resume has no readable text. Upload a text-based file.")
    return text
