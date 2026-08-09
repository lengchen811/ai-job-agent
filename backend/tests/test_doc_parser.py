"""文档解析测试。"""
import fitz

from app.core.doc_parser import UnsupportedFormatError, clean_text, extract_text

SAMPLE_TEXT = (
    "廖凯彬\n"
    "求职意向：AI 应用开发\n"
    "13692798083\n"
    "861964718@qq.com\n"
    "github.com/lengchen811\n"
    "专业技能\n"
    "Python 开发：熟练使用 FastAPI；掌握 LangChain 与 RAG；使用 FAISS 建向量索引。\n"
    "数据库&ORM：熟练 MySQL；SQLAlchemy。\n"
    "项目经验\n"
    "AI 企业知识库问答系统 2025.10-2025.12\n"
    "技术栈：Python、FastAPI、MySQL、LangChain、FAISS\n"
    "项目简介：基于 RAG 架构构建知识库问答系统，支持 8000+ 文本 Chunk 检索。\n"
)


def _make_pdf(tmp_path) -> bytes:
    path = tmp_path / "resume.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), SAMPLE_TEXT, fontsize=10, fontname="china-s")
    doc.save(path)
    doc.close()
    return path.read_bytes()


def test_extract_pdf(tmp_path):
    text = extract_text("resume.pdf", _make_pdf(tmp_path))
    assert "廖凯彬" in text
    assert "FastAPI" in text


def test_clean_text_dedupes_blank_lines():
    dirty = "a\n\n\nb\n\nc"
    assert clean_text(dirty) == "a\n\nb\n\nc"


def test_unsupported_format():
    try:
        extract_text("x.txt", b"hello")
    except UnsupportedFormatError:
        return
    raise AssertionError("应抛出 UnsupportedFormatError")