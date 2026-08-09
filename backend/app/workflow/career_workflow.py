"""LangGraph 全流程编排：简历 → 岗位分析 → 匹配 → 优化 → 话术 → 预答 → 投递卡。

用 LangGraph 状态机把多个 Agent 串成可复用管道，并展示条件分支：
匹配分过低时，自动走"补强提醒"分支在投递卡上附加警示。
"""
from datetime import datetime
from typing import TypedDict, Union

from langgraph.graph import END, START, StateGraph

from ..agents.job_analyzer import analyze_job
from ..agents.match_agent import match_resume_job
from ..agents.outreach_agent import generate_greetings
from ..agents.prep_agent import generate_prep_questions
from ..agents.resume_optimizer import optimize_resume
from ..database import SessionLocal
from ..models import Resume
from ..schemas import ApplicationCard, JobProfile, MatchResult, OptimizedResume, ResumeInfo

STRONG_THRESHOLD = 60.0


class CareerState(TypedDict):
    jd_text: str
    resume: dict
    job: dict
    match: dict
    match_score: float
    optimized: dict
    greetings: list
    prep: list
    caveat: str
    card: dict


# ---------- 节点 ----------
def load_resume_node(state: CareerState) -> dict:
    db = SessionLocal()
    try:
        rec = db.query(Resume).order_by(Resume.id.desc()).first()
        if rec is None:
            raise ValueError("尚未上传简历")
        return {"resume": ResumeInfo.model_validate(rec.resume_info).model_dump()}
    finally:
        db.close()


def analyze_job_node(state: CareerState) -> dict:
    job = analyze_job(state["jd_text"])
    return {"job": job.model_dump()}


def match_node(state: CareerState) -> dict:
    resume = ResumeInfo.model_validate(state["resume"])
    job = JobProfile.model_validate(state["job"])
    match = match_resume_job(resume, job)
    return {"match": match.model_dump(), "match_score": match.match_score}


def optimize_node(state: CareerState) -> dict:
    resume = ResumeInfo.model_validate(state["resume"])
    job = JobProfile.model_validate(state["job"])
    match = MatchResult.model_validate(state["match"])
    optimized = optimize_resume(resume, job, match)
    return {"optimized": optimized.model_dump()}


def greet_node(state: CareerState) -> dict:
    resume = ResumeInfo.model_validate(state["resume"])
    job = JobProfile.model_validate(state["job"])
    match = MatchResult.model_validate(state["match"])
    greetings = generate_greetings(resume, job, match)
    return {"greetings": [g.model_dump() for g in greetings]}


def prep_node(state: CareerState) -> dict:
    resume = ResumeInfo.model_validate(state["resume"])
    job = JobProfile.model_validate(state["job"])
    match = MatchResult.model_validate(state["match"])
    prep = generate_prep_questions(resume, job, match)
    return {"prep": [p.model_dump() for p in prep]}


def _compose_card(state: CareerState, caveat: str) -> dict:
    return {
        "card": ApplicationCard(
            job=JobProfile.model_validate(state["job"]),
            match=MatchResult.model_validate(state["match"]),
            optimized=OptimizedResume.model_validate(state["optimized"]),
            greetings=[g for g in state["greetings"]] or [],
            prep_questions=[p for p in state["prep"]] or [],
            caveat=caveat,
            created_at=datetime.now().isoformat(timespec="seconds"),
        ).model_dump()
    }


def compile_node(state: CareerState) -> dict:
    return _compose_card(state, caveat="")


def compile_weak_node(state: CareerState) -> dict:
    score = state.get("match_score", 0)
    gaps = state.get("match", {}).get("critical_gaps", [])
    caveat = (
        f"⚠️ 匹配度仅 {score:.0f}，当前不建议直接投递。"
        f"建议先补：{'、'.join(gaps) if gaps else '相关技能'}，或换更匹配的岗位。"
    )
    return _compose_card(state, caveat=caveat)


# ---------- 分支 ----------
def route_by_score(state: CareerState) -> str:
    return "weak" if state.get("match_score", 0) < STRONG_THRESHOLD else "strong"


def build_graph():
    g = StateGraph(CareerState)
    g.add_node("load_resume", load_resume_node)
    g.add_node("analyze_job", analyze_job_node)
    g.add_node("match_eval", match_node)  # 节点名避免与状态 key "match" 冲突
    g.add_node("optimize", optimize_node)
    g.add_node("greet", greet_node)
    g.add_node("prep_qa", prep_node)      # 节点名避免与状态 key "prep" 冲突
    g.add_node("compile", compile_node)
    g.add_node("compile_weak", compile_weak_node)

    g.add_edge(START, "load_resume")
    g.add_edge("load_resume", "analyze_job")
    g.add_edge("analyze_job", "match_eval")
    g.add_edge("match_eval", "optimize")
    g.add_edge("optimize", "greet")
    g.add_edge("greet", "prep_qa")
    g.add_conditional_edges(
        "prep_qa",
        route_by_score,
        {"strong": "compile", "weak": "compile_weak"},
    )
    g.add_edge("compile", END)
    g.add_edge("compile_weak", END)
    return g.compile()


# 模块级编译一次，供多处复用
workflow = build_graph()


def run_career_pipeline(jd_text: str) -> ApplicationCard:
    """跑完整流程，返回投递卡。"""
    result = workflow.invoke({"jd_text": jd_text})
    return ApplicationCard.model_validate(result["card"])