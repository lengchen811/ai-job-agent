"""简历解析 Agent：把简历纯文本抽取为结构化 ResumeInfo。"""
import re

from ..core import llm
from ..schemas import BasicInfo, Project, ResumeInfo

SYSTEM_PROMPT = """你是一名资深简历解析引擎。请把求职者的简历文本，抽取为结构化 JSON，字段名必须与示例完全一致。
要求：
1. 如实抽取，缺失用空字符串/空数组。
2. skills 拆成单个技能字符串，如 "FastAPI"、"LangChain"。
3. 重要：projects 必须把简历中的【每一个】项目都抽取为一个对象，不要遗漏、不要留空；highlights 提取有数据感的要点（数字、调优、指标）。
4. 只输出 JSON，不要任何解释或 markdown 代码块标记。

示例输出结构（值仅为占位，请替换为简历真实内容）：
{
  "basic": {"name": "张三", "phone": "13800000000", "email": "x@x.com", "github": "", "job_intent": "AI应用开发", "school": "某某大学", "major": "计算机科学与技术", "edu_period": "2021.09-2025.06"},
  "skills": ["FastAPI", "LangChain", "RAG"],
  "projects": [
    {"name": "项目一名称", "period": "2024.01-2024.06", "tech_stack": "Python,FastAPI", "summary": "项目简介", "highlights": ["要点1如支持8000+检索", "要点2"]}
  ],
  "self_eval": "自我评价"
}"""


def parse_resume(text: str) -> ResumeInfo:
    """解析简历文本为结构化数据。"""
    resp = llm.extract_structured(
        ResumeInfo,
        SYSTEM_PROMPT,
        f"以下是求职者简历的纯文本内容：\n\n{text}\n\n请输出结构化 JSON。",
        mock_factory=lambda: _mock_parse(text),
    )
    return resp


# ---------- mock / 兜底解析（无 Key 时用于跑通与测试） ----------
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE_RE = re.compile(r"1[3-9]\d{9}")
_HEADER_WORDS = {"个人简历", "简历", "resume", "简历模板", "基本信息"}


def _mock_parse(text: str) -> dict:
    """启发式解析：抽取明显字段，返回符合 ResumeInfo 的结构。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    basic = BasicInfo()

    # 姓名：通常在首行附近，取第一个非路径、非符号、非标题头的段
    for ln in lines[:6]:
        if _HEADER_WORDS & {ln.lower(), ln}:
            continue
        if len(ln) <= 12 and not ln.startswith(("http", "www", ".")) and not re.search(r"[\d_#]", ln):
            basic.name = ln
            break

    for ln in lines:
        m = _EMAIL_RE.search(ln)
        if m and not basic.email:
            basic.email = m.group(0)
        m = _PHONE_RE.search(ln)
        if m and not basic.phone:
            basic.phone = m.group(0)
        if "github" in ln.lower() or "gitee" in ln.lower():
            basic.github = ln

    # 技能：从"专业技能"小节所在行到"项目经验"小节之间抓冒号后内容
    skills: list[str] = []
    in_skills = False
    for ln in lines:
        if "专业技能" in ln or "技能" == ln:
            in_skills = True
            continue
        if in_skills and ("项目经验" in ln or "项目" == ln):
            in_skills = False
            continue
        if in_skills:
            for part in ln.split("；"):
                if "：" in part:
                    part = part.split("：", 1)[1]
                skills.extend(s.strip() for s in re.split(r"[,，、/]", part) if s.strip())

    # 项目：以"技术栈"行为锚点，取它上一行作为项目名
    projects: list[Project] = []
    for i, ln in enumerate(lines):
        if "技术栈" in ln:
            name = lines[i - 1].strip() if i > 0 else ""
            tech = ln.split("：", 1)[1] if "：" in ln else ln
            # 收集该技术栈之后到下一个"技术栈"之前的描述行
            desc: list[str] = []
            for j in range(i + 1, len(lines)):
                if "技术栈" in lines[j]:
                    break
                desc.append(lines[j].strip())
            projects.append(
                Project(
                    name=name,
                    tech_stack=tech,
                    summary="\n".join(desc)[:200],
                    highlights=[d for d in desc if len(d) > 20][:3],
                )
            )

    return ResumeInfo(
        basic=basic,
        skills=list(dict.fromkeys(skills)),
        projects=projects,
        self_eval="",
    ).model_dump()