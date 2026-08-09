"""阶段2 测试：话术生成、面试预答、LangGraph 全流程、投递工作台。"""
import fitz
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

JD = (
    "岗位：AI 应用开发实习生（Python / RAG）\n"
    "城市：广州\n"
    "岗位职责：参与 RAG 问答与大模型应用开发；负责向量检索与接口开发。\n"
    "任职要求：熟悉 Python、FastAPI、MySQL、LangChain、FAISS；了解 RAG 原理。\n"
    "实习时长：3个月以上。"
)

JD_LOW_MATCH = (
    "岗位：C++ 游戏引擎开发实习生\n"
    "城市：北京\n"
    "任职要求：精通 C++、Unreal 引擎、图形学、Shader。\n"
)

RESUME = (
    "廖凯彬\n求职意向：AI 应用开发实习\n13692798083\n861964718@qq.com\n"
    "专业技能\nPython 开发：熟练 FastAPI、Pandas。\n"
    "AI 大模型应用：掌握 LangChain、RAG、FAISS。\n"
    "项目经验\n"
    "AI 企业知识库问答系统 2025.10-2025.12\n技术栈：Python、FastAPI、MySQL、LangChain、FAISS\n"
    "项目简介：基于 RAG 构建知识库问答系统，支持 8000+ Chunk 检索。\n"
)


def _upload():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), RESUME, fontsize=10, fontname="china-s")
    data = doc.tobytes()
    doc.close()
    r = client.post("/api/resume/upload", files={"file": ("r.pdf", data, "application/pdf")})
    assert r.status_code == 200, r.text


def test_workflow_process_returns_full_card():
    _upload()
    resp = client.post("/api/job/process", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["profile"]["title"]
    assert data["match"]["match_score"] > 0
    assert data["optimized"]["full_text"]


def test_create_application_card():
    _upload()
    resp = client.post("/api/applications", json={"jd_text": JD})
    assert resp.status_code == 200, resp.text
    card = resp.json()
    assert card["job"]["title"]
    assert card["match"]["match_score"] > 0
    assert card["optimized"]["full_text"]
    assert len(card["greetings"]) >= 1
    assert card["prep_questions"]
    # 话术应满足字数限制
    for g in card["greetings"]:
        assert len(g["text"]) <= 50


def test_application_status_flow():
    _upload()
    resp = client.post("/api/applications", json={"jd_text": JD})
    app_id = resp.json()["id"] if "id" in resp.json() else None
    # create 接口返回的是 card，不含 id；通过 list 获取
    listing = client.get("/api/applications").json()
    assert listing, "应有至少一条投递记录"
    app_id = listing[0]["id"]

    r = client.patch(f"/api/applications/{app_id}/status", json={"status": "interviewed"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "interviewed"

    bad = client.patch(f"/api/applications/{app_id}/status", json={"status": "bogus"})
    assert bad.status_code == 400


def test_funnel_stats():
    _upload()
    client.post("/api/applications", json={"jd_text": JD})
    r = client.get("/api/applications/funnel").json()
    assert r["total"] >= 1
    assert r["applied"] >= 1
    assert isinstance(r["interview_rate"], float)


def test_low_match_triggers_caveat():
    """匹配低于阈值时，投递卡应带补强警示。"""
    _upload()
    resp = client.post("/api/applications", json={"jd_text": JD_LOW_MATCH})
    assert resp.status_code == 200, resp.text
    card = resp.json()
    assert card["caveat"], "低匹配应产生补强提示"
    assert "不建议" in card["caveat"]