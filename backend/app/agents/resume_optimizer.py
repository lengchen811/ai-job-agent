"""简历优化 Agent：针对具体岗位生成定制化简历版本。"""
from ..core import llm, rag_store
from ..schemas import JobProfile, MatchResult, OptimizedResume, ProjectRewrite, ResumeInfo

SYSTEM_PROMPT = """你是一名资深简历优化师。请针对给定"目标岗位"，把求职者的简历改写为更贴合该岗位的版本。
要求：
1. 只优化表述、强调与岗位匹配的点，不编造不存在的经历或技能。
2. summary_line: 10-20 字的一句话自我定位（贴合岗位）。
3. skill_highlights: 3-5 个需要突出展示的技能（优先岗位必备且你具备的）。
4. project_rewrites: 对每个项目给出 rewritten 改写文本，突出与岗位相关的技术点与量化结果。
5. self_eval: 改写后的自我评价（贴合岗位、含可到岗信息）。
6. keywords_added: 建议补充进简历的关键词（岗位要求但当前缺失的）。
7. full_text: 完整可复制的优化后简历文本。
只输出 JSON。"""


def optimize_resume(
    resume: ResumeInfo,
    job: JobProfile,
    match: MatchResult | None = None,
) -> OptimizedResume:
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"简历优化 岗位 {job.title}", k=2)
    except Exception:
        ctx = ""
    extra = f"\n\n【知识库参考】\n{ctx}" if ctx else ""
    match_hint = f"\n\n【匹配评估】\n{match.model_dump_json()}" if match else ""
    resp = llm.extract_structured(
        OptimizedResume,
        SYSTEM_PROMPT,
        f"【岗位画像】\n{job.model_dump_json()}\n\n【求职者简历】\n{resume.model_dump_json()}\n{match_hint}\n{extra}\n\n请输出优化后的简历 JSON。",
        mock_factory=lambda: _mock_optimize(resume, job, match),
    )
    return resp


def _mock_optimize(resume: ResumeInfo, job: JobProfile, match: MatchResult | None) -> dict:
    resume_text = " ".join(s.lower() for s in resume.skills)
    for p in resume.projects:
        resume_text += " " + (p.tech_stack or "").lower()
    matched = match.matched_skills if match else [
        s for s in job.must_skills if s.lower() in resume_text
    ]
    missing = match.missing_skills if match else [
        s for s in job.must_skills if s.lower() not in resume_text
    ]

    skill_highlights = list(dict.fromkeys(matched + resume.skills))[:5]

    rewrites: list[ProjectRewrite] = []
    for p in resume.projects:
        tech = (p.tech_stack or "").lower()
        hit = [s for s in matched if s.lower() in tech]
        emphasize = f"，重点契合岗位要求的 {'、'.join(hit)}" if hit else ""
        has_metric = any(k in (p.highlights and " ".join(p.highlights) or "").lower() for k in ("8000", "5000", "120", "毫秒", "%", "个接口"))
        metric_tip = "（建议补充具体数字：数据规模/接口数/性能指标）" if not has_metric else ""
        points = "；".join(p.highlights[:3]) if p.highlights else p.summary[:80]
        rewrites.append(
            ProjectRewrite(
                original_name=p.name,
                rewritten=f"{p.name}：{p.summary[:50]}。{emphasize}{metric_tip}。要点：{points}",
            )
        )

    keywords_added = list(dict.fromkeys(missing))

    summary_line = f"{resume.basic.job_intent or 'AI 应用开发'}，擅长 {('、'.join(skill_highlights[:3])) or 'Python 后端'}，目标：{job.title}"

    lines = [f"# {resume.basic.name or '姓名'}"]
    lines.append(f"求职意向：{job.title}")
    lines.append(f"一句话定位：{summary_line}")
    lines.append("\n## 技能")
    lines.append("、".join(skill_highlights))
    lines.append("\n## 项目")
    for r in rewrites:
        lines.append(f"- {r.rewritten}")
    lines.append("\n## 自我评价")
    lines.append(
        f"以 AI 应用开发为目标，具备 {'、'.join(skill_highlights[:3])} 能力，可稳定实习 3 个月以上、到岗灵活。"
    )
    if keywords_added:
        lines.append("\n## 建议补充关键词")
        lines.append("、".join(keywords_added))

    return OptimizedResume(
        target_job=job.title,
        target_company=job.company,
        summary_line=summary_line,
        skill_highlights=skill_highlights,
        project_rewrites=rewrites,
        self_eval=lines[-2],
        keywords_added=keywords_added,
        full_text="\n".join(lines),
    ).model_dump()