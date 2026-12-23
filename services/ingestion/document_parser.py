"""Document parsing module supporting PDF, DOCX, TXT, MD, and subtitle formats."""

import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional, Union
from pypdf import PdfReader

from services.ingestion.source import clean_subtitle_text


def extract_text_from_pdf(source: Union[str, Path, bytes, io.BytesIO]) -> str:
    """Extract clean text from PDF using pypdf with fitz/pdfplumber fallbacks."""
    stream: io.BytesIO
    if isinstance(source, (str, Path)):
        with open(source, "rb") as f:
            stream = io.BytesIO(f.read())
    elif isinstance(source, bytes):
        stream = io.BytesIO(source)
    else:
        stream = source

    text_pages = []
    try:
        reader = PdfReader(stream)
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_pages.append(page_text.strip())
    except Exception:
        pass

    # If pypdf yielded text, return it
    if text_pages:
        return "\n\n".join(text_pages).strip()

    # Fallback to PyMuPDF (fitz) if available
    try:
        import fitz

        stream.seek(0)
        doc = fitz.open(stream=stream.read(), filetype="pdf")
        fitz_pages = []
        for page in doc:
            pt = page.get_text() or ""
            if pt.strip():
                fitz_pages.append(pt.strip())
        if fitz_pages:
            return "\n\n".join(fitz_pages).strip()
    except Exception:
        pass

    return "\n\n".join(text_pages).strip()


def _extract_docx_xml_fallback(source: Union[str, Path, bytes, io.BytesIO]) -> str:
    """Zero-dependency fallback for .docx extraction via word/document.xml."""
    if isinstance(source, io.BytesIO):
        source.seek(0)
        zf_target: Union[str, Path, io.BytesIO] = source
    elif isinstance(source, bytes):
        zf_target = io.BytesIO(source)
    else:
        zf_target = source

    with zipfile.ZipFile(zf_target, "r") as zf:
        xml_bytes = zf.read("word/document.xml")

    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    blocks = []
    for p in root.findall(".//w:p", ns):
        parts = [t.text for t in p.findall(".//w:t", ns) if t.text]
        line = "".join(parts).strip()
        if line:
            blocks.append(line)
    return "\n\n".join(blocks).strip()


def extract_text_from_docx(source: Union[str, Path, bytes, io.BytesIO]) -> str:
    """Extract clean structured text from DOCX files including headings, paragraphs, and tables."""
    stream: Union[str, Path, io.BytesIO]
    if isinstance(source, bytes):
        stream = io.BytesIO(source)
    else:
        stream = source

    try:
        import docx
        doc = docx.Document(stream)
    except Exception:
        return _extract_docx_xml_fallback(source)

    text_blocks = []

    for paragraph in doc.paragraphs:
        txt = paragraph.text.strip()
        if not txt:
            continue
        # Preserve heading formatting if style starts with Heading
        style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ""
        if "heading 1" in style_name:
            text_blocks.append(f"# {txt}")
        elif "heading 2" in style_name:
            text_blocks.append(f"## {txt}")
        elif "heading 3" in style_name:
            text_blocks.append(f"### {txt}")
        else:
            text_blocks.append(txt)

    for table in doc.tables:
        rows_text = []
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
            if cells:
                rows_text.append(" | ".join(cells))
        if rows_text:
            text_blocks.append("\n".join(rows_text))

    return "\n\n".join(text_blocks).strip()


def extract_text_from_file(
    file_path: Optional[Union[str, Path]] = None,
    filename: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
) -> str:
    """Universal document extractor for PDF, DOCX, TXT, MD, SRT, VTT, etc."""
    if file_path is not None:
        try:
            path = Path(file_path)
            if path.exists() and path.is_file():
                ext = path.suffix.lower()
                if ext == ".pdf":
                    return extract_text_from_pdf(path)
                elif ext in [".docx", ".doc"]:
                    return extract_text_from_docx(path)
                elif ext in [".srt", ".vtt"]:
                    content = path.read_text(encoding="utf-8", errors="replace")
                    return clean_subtitle_text(content)
                else:
                    return path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            pass

        # If file_path is passed as raw text rather than a filesystem path
        if isinstance(file_path, str) and file_path.strip():
            return file_path.strip()

        raise FileNotFoundError(f"File not found: {file_path}")

    if file_bytes is not None:
        target_name = (filename or "document.txt").lower()
        if target_name.endswith(".pdf"):
            return extract_text_from_pdf(file_bytes)
        elif target_name.endswith(".docx") or target_name.endswith(".doc"):
            return extract_text_from_docx(file_bytes)
        elif target_name.endswith(".srt") or target_name.endswith(".vtt"):
            content = file_bytes.decode("utf-8", errors="replace")
            return clean_subtitle_text(content)
        else:
            return file_bytes.decode("utf-8", errors="replace").strip()

    raise ValueError("Either file_path or file_bytes must be provided")
