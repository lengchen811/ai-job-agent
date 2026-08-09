"""阶段3 测试：面试模拟、学习路线、数据看板。"""
import fitz
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

JD = (
    "岗位：AI 应用开发实习生（Python / RAG）\n"
    "城市：广州\n"
    "岗位职责：RAG 问答与大模型应用开发。\n"
    "任职要求：熟悉 Python、FastAPI、LangChain、FAISS；了解 RAG；有 Agent 经验优先。\n"
)

RESUME = (
    "廖凯彬\n求职意向：AI 应用开发实习\n13692798083\n"
    "专业技能\nPython 开发：熟练 FastAPI。\nAI 大模型应用：掌握 LangChain、RAG、FAISS。\n"
    "项目经验\nAI 企业知识库问答系统 2025.10-2025.12\n技术栈：Python、FastAPI、LangChain、FAISS\n"
    "项目简介：基于 RAG 建知识库问答系统，支持 8000+ Chunk 检索。\n"
)


def _upload():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), RESUME, fontsize=10, fontname="china-s")
    data = doc.tobytes()
    doc.close()
    r = client.post("/api/resume/upload", files={"file": ("r.pdf", data, "application/pdf")})
    assert r.status_code == 200, r.text


def test_interview_start_and_answer():
    _upload()
    r = client.post("/api/interview/start", json={"jd_text": JD, "num_questions": 4})
    assert r.status_code == 200, r.text
    data = r.json()
    sid = data["session_id"]
    assert sid
    assert data["total"] == 4
    assert data["question"]["question"]

    # 作答第一题
    a = client.post("/api/interview/answer", json={"session_id": sid, "answer": "我通过调整 chunk 大小和 Top-K 来优化检索，项目支持 8000+ Chunk。"})
    assert a.status_code == 200, a.text
    fb = a.json()
    assert isinstance(fb["score"], (int, float))
    assert fb["weaknesses"]
    assert fb["reference_answer"]

    # 获取下一题
    n = client.get(f"/api/interview/next?session_id={sid}")
    assert n.status_code == 200
    assert n.json()["question"]


def test_interview_bad_session():
    r = client.post("/api/interview/answer", json={"session_id": "nope", "answer": "答案"})
    assert r.status_code == 404


def test_learning_plan():
    _upload()
    r = client.post("/api/job/plan", json={"jd_text": JD})
    assert r.status_code == 200, r.text
    plan = r.json()
    assert plan["target_job"]
    assert plan["tasks"]
    t = plan["tasks"][0]
    assert t["skill"] and t["action"] and t["estimated_time"]


def test_dashboard_insights():
    _upload()
    client.post("/api/applications", json={"jd_text": JD})
    r = client.get("/api/dashboard/insights")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total_jobs"] >= 1
    assert d["total_applications"] >= 1
    assert d["funnel"]["total"] >= 1
    assert isinstance(d["avg_match_score"], float)