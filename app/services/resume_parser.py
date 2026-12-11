import io
import re
from fastapi import UploadFile
from pypdf import PdfReader
from docx import Document

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def _extract_legacy_doc_text(raw_bytes: bytes) -> str:
    utf16_chunks = re.findall(rb"(?:[\x20-\x7e]\x00){5,}", raw_bytes)
    text = "\n".join(c.decode("utf-16le", errors="ignore").strip() for c in utf16_chunks)
    if len(text) < 40:
        ascii_chunks = re.findall(rb"[\x20-\x7e]{6,}", raw_bytes)
        text = "\n".join(c.decode("latin-1", errors="ignore").strip() for c in ascii_chunks)
    return re.sub(r"\n{2,}", "\n", text).strip()


async def extract_text_from_upload(file: UploadFile, doc_label: str = "file") -> str:
    filename = (file.filename or "").lower()
    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)

    if not raw_bytes:
        raise ValueError(f"Uploaded {doc_label} is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError(f"Uploaded {doc_label} exceeds the 5 MB size limit.")

    try:
        if filename.endswith(".pdf"):
            reader = PdfReader(io.BytesIO(raw_bytes))
            if reader.is_encrypted:
                raise ValueError(f"Password-protected PDFs are not supported for {doc_label}.")
            text = "\n".join((p.extract_text() or "") for p in reader.pages).strip()
        elif filename.endswith(".docx"):
            doc = Document(io.BytesIO(raw_bytes))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                    if row_txt:
                        parts.append(row_txt)
            text = "\n".join(parts).strip()
        elif filename.endswith(".doc"):
            text = _extract_legacy_doc_text(raw_bytes)
        elif filename.endswith((".txt", ".md")):
            text = raw_bytes.decode("utf-8", errors="ignore").strip()
        else:
            raise ValueError(f"Unsupported {doc_label} format. Upload .pdf, .docx, .doc, or .txt.")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not parse {doc_label}: {exc}") from exc

    if len(text) < 40:
        raise ValueError(f"Could not extract readable text from {doc_label}. Paste the text directly instead.")
    return text[:20000]