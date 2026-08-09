"""阶段1 测试：岗位分析 + 匹配 + 简历优化（mock provider）。"""
import fitz
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

JD = (
    "岗位：AI 应用开发实习生（Python）\n"
    "城市：广州\n"
    "薪资：200-300/天\n"
    "岗位职责：参与 RAG 问答与大模型应用开发；负责向量检索与接口开发。\n"
    "任职要求：熟悉 Python、FastAPI、MySQL、LangChain、FAISS；了解 RAG 原理；有项目经验者优先。\n"
    "实习时长：3个月以上。"
)

RESUME = (
    "廖凯彬\n求职意向：AI 应用开发实习\n13692798083\n861964718@qq.com\n"
    "专业技能\nPython 开发：熟练 FastAPI、Pandas。\n"
    "AI 大模型应用：掌握 LangChain、RAG、FAISS。\n"
    "数据库&ORM：MySQL、SQLAlchemy。\n"
    "项目经验\n"
    "AI 企业知识库问答系统 2025.10-2025.12\n技术栈：Python、FastAPI、MySQL、LangChain、FAISS\n"
    "项目简介：基于 RAG 构建知识库问答系统，支持 8000+ Chunk 检索。\n"
)


def _upload_resume():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), RESUME, fontsize=10, fontname="china-s")
    data = doc.tobytes()
    doc.close()
    r = client.post("/api/resume/upload", files={"file": ("r.pdf", data, "application/pdf")})
    assert r.status_code == 200, r.text
    return r.json()


def test_job_analyze():
    resp = client.post("/api/job/analyze", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    p = resp.json()
    assert p["is_intern"] is True
    assert p["city"] == "广州"
    assert any("python" in s.lower() for s in p["tech_requirements"])
    assert p["must_skills"]


def test_job_match():
    _upload_resume()
    resp = client.post("/api/job/match", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    m = resp.json()
    assert isinstance(m["match_score"], (int, float))
    assert m["matched_skills"] or not m["missing_skills"]
    # 简历含 RAG/LangChain，应命中必备技能
    assert any("rag" in s.lower() or "langchain" in s.lower() for s in m["matched_skills"])
    assert m["recommendation"]


def test_job_optimize():
    _upload_resume()
    resp = client.post("/api/job/optimize", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    o = resp.json()
    assert o["target_job"]
    assert o["summary_line"]
    assert len(o["project_rewrites"]) >= 1
    assert o["full_text"]


def test_job_process_end_to_end():
    _upload_resume()
    resp = client.post("/api/job/process", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["profile"]["title"]
    assert data["match"]["match_score"] > 0
    assert data["optimized"]["full_text"]


def test_job_analyze_empty_jd():
    resp = client.post("/api/job/analyze", json={"jd_text": "  "})
    assert resp.status_code == 400