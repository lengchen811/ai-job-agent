"""面试预答 Agent：针对岗位与匹配差距，生成 2-3 个可能被问的问题及答题要点。"""
from ..core import llm, rag_store
from ..schemas import JobProfile, MatchResult, PrepQuestion, ResumeInfo

SYSTEM_PROMPT = """你是一名技术面试官。请站在面试官角度，针对求职者申请的这个 AI 应用开发岗位，预测 2-3 个最可能被问的问题，并给出答题要点。
要点：
1. 问题要贴合岗位技术要求与该岗位的加分项。
2. 每个问题给出 answer_hint：3-5 句答题思路/要点，结合求职者的真实项目经历。
3. 优先覆盖匹配差距（critical_gaps）对应的技术点。
4. 只输出 JSON 数组，形如 [{"question": "...", "answer_hint": "..."}]。"""


def generate_prep_questions(
    resume: ResumeInfo, job: JobProfile, match: MatchResult, n: int = 3
) -> list[PrepQuestion]:
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"面试预答 岗位 {job.title}", k=2)
    except Exception:
        ctx = ""
    extra = f"\n\n【知识库参考】\n{ctx}" if ctx else ""
    resp = llm.extract_structured(
        list[PrepQuestion],
        SYSTEM_PROMPT,
        f"【岗位】\n{job.model_dump_json()}\n【求职者简历】\n{resume.model_dump_json()}\n【匹配评估】\n{match.model_dump_json()}\n{extra}\n\n请输出 {n} 个面试预答 JSON 数组。",
        mock_factory=lambda: _mock_prep(resume, job, match, n),
    )
    return resp


def _mock_prep(resume: ResumeInfo, job: JobProfile, match: MatchResult, n: int) -> list[dict]:
    gaps = match.critical_gaps or match.gaps
    top_project = resume.projects[0] if resume.projects else None
    questions: list[dict] = []

    if any("rag" in s.lower() or "检索" in s for s in " ".join(job.must_skills) + " ".join(job.keywords)):
        questions.append({
            "question": "请讲一下你的 RAG 知识库项目：整体链路是怎样的？遇到过长文档上下文丢失时你怎么处理？",
            "answer_hint": (
                f"结合项目「{top_project.name if top_project else '你的RAG项目'}」讲清：文档解析→切分→向量化→检索→生成。"
                "说明你对比过 chunk=300/500/800 与 Top-3/5，最终采用 500+overlap100+Top5，兼顾完整性与准确性。"
            ),
        })
    if any("agent" in s.lower() or "langgraph" in s.lower() for s in job.plus_skills + job.keywords):
        questions.append({
            "question": "你了解 LangGraph / Agent 吗？一个多 Agent 协作流程你会怎么设计？",
            "answer_hint": (
                "说明会用 StateGraph 定义状态与节点，节点间通过共享状态传递；"
                "用条件分支处理不同结果（如匹配分低时走补强分支）；每个 Agent 可挂载工具（检索、模板）。"
            ),
        })
    if questions and len(questions) < n:
        questions.append({
            "question": f"为什么想申请「{job.title}」？你的职业规划是什么？",
            "answer_hint": "结合目标岗位谈 AI 应用开发方向，突出已有 RAG 项目基础与继续深入 Agent 的意愿，说明可实习时长与到岗时间。",
        })
    if not questions:
        questions.append({
            "question": "请自我介绍并讲讲你最有代表性的项目。",
            "answer_hint": f"突出「{top_project.name if top_project else '项目'}」的难点与量化结果，说明你作为 AI 应用开发候选人的匹配点。",
        })
    return questions[:n]