"""匹配评估 Agent：把个人能力画像与岗位画像匹配，输出匹配度 + 优势 + 差距。"""
from ..core import llm, rag_store
from ..schemas import JobProfile, MatchResult, ResumeInfo

SYSTEM_PROMPT = """你是一名求职顾问，负责评估求职者（简历）与一个岗位（JD）的匹配程度。
请输出 JSON：
1. match_score: 0-100 的匹配度。
2. matched_skills: 简历中命中岗位要求的技能。
3. missing_skills: 岗位要求但简历中缺失的技能。
4. strengths: 2-4 个"你对该岗位具备的优势"（结合项目与技能，具体）。
5. gaps: 2-4 个"对方看重但你还欠缺"的点。
6. critical_gaps: 其中最需要优先补/面试会被问的 1-3 项。
7. recommendation: 一句话建议（投或不投、怎么补）。
要客观、可解释。只输出 JSON。"""


def match_resume_job(resume: ResumeInfo, job: JobProfile, jd_keywords: list[str] | None = None) -> MatchResult:
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"岗位匹配 简历 {job.title}", k=2)
    except Exception:
        ctx = ""
    extra = f"\n\n【知识库参考】\n{ctx}" if ctx else ""
    resp = llm.extract_structured(
        MatchResult,
        SYSTEM_PROMPT,
        f"【求职者简历】\n{resume.model_dump_json()}\n\n【岗位画像】\n{job.model_dump_json()}\n{extra}\n\n请输出匹配评估 JSON。",
        mock_factory=lambda: _mock_match(resume, job),
    )
    return resp


def _mock_match(resume: ResumeInfo, job: JobProfile) -> dict:
    resume_skills = [s.lower() for s in resume.skills]
    resume_text = " ".join(resume_skills).lower()
    # 项目技术栈也纳入
    for p in resume.projects:
        resume_text += " " + (p.tech_stack or "").lower()

    matched = [s for s in job.must_skills if s.lower() in resume_text]
    missing = [s for s in job.must_skills if s.lower() not in resume_text]

    matched_plus = [s for s in job.plus_skills if s.lower() in resume_text]
    has_rag = "rag" in resume_text or "langchain" in resume_text or "faiss" in resume_text
    has_agent = "agent" in resume_text or "langgraph" in resume_text

    n_must = len(job.must_skills) or 1
    score = 100 * (len(matched) / n_must)
    if has_rag:
        score += 10
    if has_agent:
        score += 10
    if not job.is_intern:
        score -= 5
    score = max(0, min(95, round(score, 1)))

    strengths = []
    if matched:
        strengths.append(f"具备岗位必备技能：{'、'.join(matched)}")
    if has_rag:
        strengths.append("有 RAG 知识库实战经验，与 AI 应用开发岗位高度对口")
    if resume.projects:
        strengths.append(f"有 {len(resume.projects)} 个项目经历，工程落地能力可验证")
    if not strengths:
        strengths.append("具备 Python 后端开发基础")

    gaps = []
    if missing:
        gaps.append(f"缺少{'、'.join(missing)}")
    if has_agent is False and any("agent" in s.lower() or "langgraph" in s.lower() for s in job.plus_skills + job.keywords):
        gaps.append("缺少 Agent/LangGraph 编排经验，岗位可能加分要求")
    if not job.is_intern:
        gaps.append("该岗位非实习岗，竞争与要求更高")

    critical = missing[:3] if missing else ([gaps[0]] if gaps else [])
    recommendation = (
        f"匹配度 {score:.0f}。建议投递前重点补：{'、'.join(critical) if critical else '暂无硬伤'}，并把相关经验写进简历。"
    )

    return MatchResult(
        match_score=score,
        matched_skills=matched + matched_plus,
        missing_skills=missing,
        strengths=strengths,
        gaps=gaps,
        critical_gaps=critical,
        recommendation=recommendation,
    ).model_dump()