"""面试模拟 Agent：基于简历与岗位出题、评估回答、给参考答与评分。"""
import re

from ..core import llm, rag_store
from ..schemas import InterviewFeedback, InterviewQuestion, JobProfile, MatchResult, ResumeInfo

QUESTION_SYSTEM = """你是一名 AI 应用开发方向的面试官。请基于求职者的简历与目标岗位，生成 {n} 个面试问题。
要求：
1. 覆盖：项目深挖（2-3个）、岗位核心技术（1-2个）、行为/动机（1个）。
2. 每个问题给出 category（项目/技术/行为）与 reference_answer（3-5句参考回答，结合求职者真实项目）。
3. 优先考察岗位要求与匹配差距涉及的技术点。
4. 只输出 JSON 数组，形如 [{{"id":1,"category":"技术","question":"...","reference_answer":"..."}}]。"""

EVAL_SYSTEM = """你是一名严格的 AI 应用开发面试官。请评估求职者对一个面试问题的回答。
输出 JSON：
1. score: 0-100。
2. strengths: 2-3 条回答中的亮点。
3. weaknesses: 2-3 条不足（如不具体、没量化、没讲清原理）。
4. reference_answer: 3-5 句参考回答（结合求职者项目）。
5. summary: 一句话总结。
只输出 JSON。"""


def generate_questions(
    resume: ResumeInfo, job: JobProfile | None, match: MatchResult | None, n: int = 6
) -> list[InterviewQuestion]:
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"面试官题库 {job.title if job else 'AI应用开发'}", k=2)
    except Exception:
        ctx = ""
    extra = f"\n\n【知识库参考】\n{ctx}" if ctx else ""
    job_json = job.model_dump_json() if job else '{"title": "AI 应用开发实习生"}'
    match_json = match.model_dump_json() if match else "null"
    resp = llm.extract_structured(
        list[InterviewQuestion],
        QUESTION_SYSTEM.format(n=n),
        f"【求职者简历】\n{resume.model_dump_json()}\n【岗位画像】\n{job_json}\n【匹配评估】\n{match_json}\n{extra}\n\n请生成 {n} 个面试问题 JSON 数组。",
        mock_factory=lambda: _mock_questions(resume, job, match, n),
    )
    return resp


def evaluate_answer(
    question: InterviewQuestion,
    answer: str,
    resume: ResumeInfo,
    job: JobProfile | None,
) -> InterviewFeedback:
    job_json = job.model_dump_json() if job else "null"
    resp = llm.extract_structured(
        InterviewFeedback,
        EVAL_SYSTEM,
        f"【问题】{question.question}\n【求职者回答】{answer}\n【求职者简历】{resume.model_dump_json()}\n【目标岗位】{job_json}\n\n请评估该回答并输出 JSON。",
        mock_factory=lambda: _mock_evaluate(question, answer, resume),
    )
    return resp


# ---------- mock ----------
def _mock_questions(
    resume: ResumeInfo, job: JobProfile | None, match: MatchResult | None, n: int
) -> list[dict]:
    proj = resume.projects
    gaps = match.critical_gaps if match else []
    qs: list[InterviewQuestion] = []

    if proj:
        top = proj[0]
        qs.append(InterviewQuestion(id=1, category="项目", question=f"请讲一下「{top.name}」的整体架构与核心难点，遇到长文本上下文丢失你怎么处理的？", reference_answer=f"结合项目讲清 RAG 链路，说明对比 chunk/Top-K 后的调优选择与量化结果。"))
        if len(proj) > 1:
            p2 = proj[1]
            qs.append(InterviewQuestion(id=2, category="项目", question=f"「{p2.name}」里权限/鉴权你是如何设计与实现的？", reference_answer="讲清 JWT 流程、依赖注入、数据隔离与接口分级。"))
    qs.append(InterviewQuestion(id=3, category="技术", question="简述 RAG 的完整流程，以及检索召回率不高时你会怎么调优？", reference_answer="文档解析→切分→向量化→检索→重排→生成；从 chunk 大小、overlap、Top-K、混合检索、重排模型等角度调优。"))
    if any("agent" in s.lower() or "langgraph" in s.lower() for s in (job.plus_skills + job.keywords if job else [])):
        qs.append(InterviewQuestion(id=4, category="技术", question="你了解 LangGraph / Agent 吗？多 Agent 协作流程你会怎么设计？", reference_answer="StateGraph 定义状态与节点，共享状态传递，条件分支处理不同结果，节点可挂载工具。"))
    qs.append(InterviewQuestion(id=5, category="技术", question=f"FastAPI 里你是如何做异常处理与统一的响应结构设计的？", reference_answer="全局异常处理器 + 统一响应体 + 参数校验，降低联调成本。"))
    qs.append(InterviewQuestion(id=6, category="行为", question=f"为什么想投 AI 应用开发方向？你接下来的学习打算？", reference_answer="结合兴趣与已有 RAG 项目，说明向 Agent/工程化深入的计划与可实习时间。"))

    if gaps and len(qs) < n:
        qs.append(InterviewQuestion(id=len(qs) + 1, category="技术", question=f"关于{gaps[0]}，你了解多少？如果现在要你用起来会怎么做？", reference_answer="承认待补，给出学习路径与一个最小实践思路。"))
    return [q.model_dump() for q in qs[:n]]


def _mock_evaluate(question: InterviewQuestion, answer: str, resume: ResumeInfo) -> dict:
    length = len(answer.strip())
    score = 40.0
    strengths: list[str] = []
    weaknesses: list[str] = []

    if length > 80:
        score += 15
        strengths.append("回答较具体，有细节展开")
    else:
        weaknesses.append("回答偏短，建议结合项目细节展开，讲清流程与结果")

    if any(k in answer for k in ("8000", "5000", "12", "毫秒", "%")):
        score += 15
        strengths.append("提到量化指标，说服力强")
    else:
        weaknesses.append("缺少量化结果（数据量/时延/优化效果）")

    if any(k in answer for k in ("chunk", "top", "向量", "召回")):
        score += 10
        strengths.append("涉及检索/调优原理")

    if any(k in answer for k in ("FastAPI", "LangChain", "RAG", "Agent", "JWT")):
        score += 10
        strengths.append("结合了简历中的技术栈")

    score = min(95, score)
    return InterviewFeedback(
        score=round(score, 1),
        strengths=strengths or ["有基本作答"],
        weaknesses=weaknesses or ["可进一步突出项目亮点"],
        reference_answer=question.reference_answer,
        summary=f"回答评分 {score:.0f}，建议多用『背景-方案-量化结果』结构组织。",
    ).model_dump()