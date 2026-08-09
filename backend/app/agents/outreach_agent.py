"""打招呼话术 Agent：针对岗位生成符合字数限制、高回复率的开场话术（多版本）。"""
from ..config import get_settings
from ..core import llm, rag_store
from ..schemas import GreetingVariant, JobProfile, MatchResult, ResumeInfo

settings = get_settings()

SYSTEM_PROMPT = """你是一名"求职开场白"专家，专门为 Boss 直聘等平台的打招呼/开聊话术做优化。
要求：
1. 生成 {n} 条不同角度的话术，每条都符合"称呼/身份 + 1 个最亮眼的匹配点 + 一句克制有力的合适理由"。
2. 每条**字数不超过 {limit} 字**（中文场景按字符计），要有个人针对性，避免"群发感"。
3. angle 注明该条主打角度（如突出项目 / 突出技能 / 突出诚意）。
4. 只输出 JSON 数组，形如 [{{"angle": "...", "text": "..."}}]。"""


def generate_greetings(
    resume: ResumeInfo,
    job: JobProfile,
    match: MatchResult,
    n: int = 3,
) -> list[GreetingVariant]:
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"打招呼话术 岗位 {job.title}", k=2)
    except Exception:
        ctx = ""
    extra = f"\n\n【知识库参考】\n{ctx}" if ctx else ""
    limit = settings.greeting_max_chars

    resp = llm.extract_structured(
        list[GreetingVariant],
        SYSTEM_PROMPT.format(n=n, limit=limit),
        f"【岗位】\n{job.model_dump_json()}\n【求职者简历】\n{resume.model_dump_json()}\n【匹配评估】\n{match.model_dump_json()}\n{extra}\n\n请输出 {n} 条话术 JSON 数组。",
        mock_factory=lambda: _mock_greetings(resume, job, match, n, limit),
    )
    for g in resp:
        g.char_len = len(g.text)
    return resp


def _mock_greetings(
    resume: ResumeInfo, job: JobProfile, match: MatchResult, n: int, limit: int
) -> list[dict]:
    name = resume.basic.name or "同学"
    matched = match.matched_skills[:2]
    top_project = resume.projects[0].name if resume.projects else ""
    skill_str = "、".join(matched) if matched else "Python"
    project_str = (
        f"独立做过 {top_project}" if top_project else "有多段后端项目经历"
    )

    variants = [
        {
            "angle": "突出项目",
            "text": f"您好，我是{name}，独立做过{top_project or 'RAG 知识库项目'}，对{job.title}很感兴趣，随时可到岗。",
        },
        {
            "angle": "突出技能",
            "text": f"{name}，熟悉{skill_str}，贴合{job.title}岗位要求，希望能有机会实习锻炼。",
        },
        {
            "angle": "突出诚意",
            "text": f"您好，我主攻 AI 应用开发，{project_str}，可实习 3 个月以上，想申请{job.title}。",
        },
    ]
    # 截断到字数上限附近
    for v in variants:
        v["text"] = v["text"][:limit]
        v["char_len"] = len(v["text"])
    return variants[:n]