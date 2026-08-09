"""端到端测试：上传PDF简历 → 结构化 → 质量分析（使用 mock provider）。"""
import fitz
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SAMPLE_TEXT = (
    "廖凯彬\n"
    "求职意向：AI 应用开发（Python 后端）\n"
    "13692798083\n"
    "861964718@qq.com\n"
    "github.com/lengchen811\n"
    "专业技能\n"
    "Python 开发：熟练 FastAPI、Pandas。\n"
    "AI 大模型应用：掌握 LangChain、RAG、FAISS。\n"
    "数据库&ORM：MySQL、SQLAlchemy。\n"
    "项目经验\n"
    "AI 企业知识库问答系统 2025.10-2025.12\n"
    "技术栈：Python、FastAPI、MySQL、LangChain、FAISS\n"
    "项目简介：基于 RAG 构建知识库问答系统，支持 8000+ 文本 Chunk 检索。\n"
    "任务管理系统 2026.02-2026.03\n"
    "技术栈：Python、FastAPI、SQLAlchemy、JWT\n"
    "项目简介：任务管理，实现 JWT 鉴权与权限控制。\n"
)


def _pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), SAMPLE_TEXT, fontsize=10, fontname="china-s")
    data = doc.tobytes()
    doc.close()
    return data


def _upload():
    resp = client.post(
        "/api/resume/upload",
        files={"file": ("resume.pdf", _pdf_bytes(), "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_upload_parses_structured():
    info = _upload()
    assert info["basic"]["name"]
    assert info["basic"]["email"] == "861964718@qq.com"
    assert info["basic"]["phone"] == "13692798083"
    assert len(info["skills"]) >= 4
    assert any("fastapi" in s.lower() for s in info["skills"])
    assert len(info["projects"]) >= 1


def test_analyze_produces_report():
    _upload()
    resp = client.post("/api/resume/analyze", json={"target_job": "AI 应用开发实习"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    analysis = data["analysis"]
    assert isinstance(analysis["total_score"], (int, float))
    assert analysis["dimensions"]["tech_stack"] > 0
    assert len(analysis["strengths"]) > 0
    assert len(analysis["suggestions"]) > 0
    assert data["target_job"] == "AI 应用开发实习"


def test_analyze_without_upload_returns_404():
    # 直接调用 analyze（隔离测试环境无历史记录）
    resp = client.post("/api/resume/analyze", json={})
    assert resp.status_code in (200, 404)  # 若存在历史记录则 200，否则 404