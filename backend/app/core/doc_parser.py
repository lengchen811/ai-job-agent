"""文档解析：把 PDF / Word 简历抽取为纯文本。"""
import io

import fitz  # PyMuPDF
from docx import Document

SUPPORTED_EXTENSIONS = {"pdf", "doc", "docx"}


class UnsupportedFormatError(ValueError):
    pass


def extract_text(filename: str, file_bytes: bytes) -> str:
    """按扩展名抽取文本。返回清洗后的字符串。"""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf":
        return _extract_pdf(file_bytes)
    if ext in ("docx", "doc"):
        return _extract_docx(file_bytes)
    raise UnsupportedFormatError(f"不支持的文件格式: {ext or '未知'}，仅支持 PDF / Word")


def _extract_pdf(file_bytes: bytes) -> str:
    pdf = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        return "\n".join(page.get_text() for page in pdf)
    finally:
        pdf.close()


def _extract_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def clean_text(text: str) -> str:
    """简单清洗：去多余空白、合并空行。"""
    lines = [ln.strip() for ln in text.splitlines()]
    out: list[str] = []
    for ln in lines:
        if ln:
            out.append(ln)
        elif out and out[-1] != "":
            out.append("")
    return "\n".join(out)