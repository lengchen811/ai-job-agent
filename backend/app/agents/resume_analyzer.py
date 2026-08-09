"""简历质量分析 Agent：对结构化简历打分、列优势/不足/建议。"""
from ..core import llm
from ..schemas import ResumeAnalysis, ResumeInfo

SYSTEM_PROMPT = """你是一名资深技术面试官与简历顾问，专门评估"AI 应用开发 / 后端开发"方向的求职者简历。
请对简历做客观、可执行的质量评估，输出 JSON：
1. total_score: 0-100 的总分。
2. dimensions: 五个分维度得分（0-100）：tech_stack 技术栈完整度、project_quality 项目描述质量、
   data_metrics 数据指标合理性、job_match 与目标岗位匹配度、expression 表达与逻辑。
3. strengths: 3-5 条已具备的优势（具体、可确认）。
4. weaknesses: 3-5 条存在的不足（具体，对应到项目或技能）。
5. suggestions: 3-5 条可落地的优化建议（针对"AI 应用开发"求职方向，可结合目标岗位）。
6. summary: 一句话总结。
只输出 JSON，不要任何解释或 markdown 代码块标记。"""


def analyze_resume(resume: ResumeInfo, target_job: str | None = None) -> ResumeAnalysis:
    """对结构化简历做质量分析。"""
    job_hint = f"\n求职者的目标岗位：{target_job}（评估时参考，若无则按通用 AI 应用开发方向）" if target_job else ""
    payload = resume.model_dump_json()
    resp = llm.extract_structured(
        ResumeAnalysis,
        SYSTEM_PROMPT,
        f"以下是结构化简历：\n{payload}\n{job_hint}\n\n请输出质量评估 JSON。",
        mock_factory=lambda: _mock_analyze(resume, target_job),
    )
    return resp


# ---------- mock / 兜底分析（无 Key 时用于跑通与测试） ----------
def _mock_analyze(resume: ResumeInfo, target_job: str | None) -> dict:
    skills = [s.lower() for s in resume.skills]
    has_rag = any(k in " ".join(skills) for k in ("rag", "langchain", "faiss", "检索"))
    has_agent = any("agent" in s or "langgraph" in s for s in skills)
    has_deploy = any(k in " ".join(skills) for k in ("docker", "k8s", "部署"))
    has_metrics = any("8000" in p.model_dump_json() or "5000" in p.model_dump_json() for p in resume.projects)

    score = 70.0
    strengths = ["具备完整的后端开发能力（FastAPI/数据库/鉴权）"]
    weaknesses: list[str] = []
    suggestions: list[str] = []

    if has_rag:
        strengths.append("有 RAG 知识库实战经验，贴近 AI 应用开发方向")
    else:
        weaknesses.append("缺少 AI 应用（RAG/向量检索）相关项目经验")
        suggestions.append("补充一个 RAG 或 LLM 应用项目，贴合 AI 应用开发岗位")

    if has_agent:
        strengths.append("具备 Agent / LangGraph 开发经验")
    else:
        weaknesses.append("缺少 Agent / LangGraph 编排实战，这是 AI 应用开发的高频考点")
        suggestions.append("用 LangGraph 实现一个多 Agent 协作流程，积累 Agent 工程化经验")

    if has_deploy:
        strengths.append("具备容器化/部署经验")
    else:
        weaknesses.append("缺少部署(Docker)经验")
        suggestions.append("为项目补充 Docker 容器化部署并写清部署文档")

    if has_metrics:
        strengths.append("项目描述包含具体数据指标，说服力强")
    else:
        weaknesses.append("项目描述缺少量化指标（如数据量、时延、优化效果）")
        suggestions.append("在项目描述中补充具体数字：数据规模、接口数量、性能指标、优化前后对比")

    if not resume.projects:
        weaknesses.append("缺少项目经历")
        suggestions.append("至少补充 1-2 个有技术深度的项目")

    if len(resume.projects) < 2:
        suggestions.append("建议补充至 2-3 个项目，形成技能互补")

    if target_job:
        suggestions.append(f"针对目标岗位「{target_job}」，在简历中突出与其需求最匹配的项目和技术关键词")

    score = min(92.0, score + 8 if has_rag else score - 8)
    return ResumeAnalysis(
        total_score=round(score, 1),
        dimensions={
            "tech_stack": 78.0,
            "project_quality": round(72.0 + (6 if has_metrics else 0), 1),
            "data_metrics": round(70.0 + (10 if has_metrics else 0), 1),
            "job_match": round(80.0 if (has_rag and has_agent) else 68.0, 1),
            "expression": 75.0,
        },
        strengths=strengths,
        weaknesses=weaknesses,
        suggestions=suggestions,
        summary="简历整体扎实，若补上 Agent/部署经验并强化数据指标，将明显提升对 AI 应用开发岗位的竞争力。",
    ).model_dump()