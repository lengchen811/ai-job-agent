"""岗位分析 Agent：把岗位 JD 解析为结构化 JobProfile。"""
import re

from ..core import llm, rag_store
from ..schemas import JobProfile

SYSTEM_PROMPT = """你是一名资深招聘分析师。请把一份岗位 JD 解析为结构化 JSON：
1. title 岗位名称；company 公司（若未提及则为空）；city 城市；is_intern 是否实习岗。
2. salary_min/salary_max：薪资区间（月薪，单位千/元均可，解析为数字；无则0）。
3. duration 实习时长要求（如"3个月以上"）。
4. tech_requirements 技术栈要求；must_skills 必备技能；plus_skills 加分技能。
5. responsibilities 岗位职责要点；keywords 岗位关键词（技术+业务）。
6. summary 一句话岗位总结。
只输出 JSON，不要任何解释或 markdown 代码块标记。"""


def analyze_job(jd_text: str) -> JobProfile:
    """解析岗位 JD。真实模式会结合知识库中的岗位样本作参考。"""
    ctx = ""
    try:
        ctx = rag_store.get_store().context(f"岗位 JD 样本 {jd_text[:120]}", k=2)
    except Exception:
        ctx = ""

    extra = f"\n\n【知识库参考样本】\n{ctx}" if ctx else ""
    resp = llm.extract_structured(
        JobProfile,
        SYSTEM_PROMPT,
        f"以下是岗位 JD：\n{jd_text}\n{extra}\n\n请输出结构化 JSON。",
        mock_factory=lambda: _mock_analyze_job(jd_text),
    )
    return resp


_CITIES = ["北京", "上海", "深圳", "广州", "杭州", "成都", "武汉", "南京", "苏州", "西安", "长沙", "远程"]
_TECH_WORDS = [
    "python", "java", "golang", "c++", "c#", "typescript", "javascript", "flask", "fastapi",
    "django", "spring", "mysql", "sqlite", "mongodb", "redis", "kafka", "docker", "k8s",
    "kubernetes", "git", "langchain", "langgraph", "rag", "faiss", "embedding", "vector",
    "prompt", "大模型", "llm", "agent", "fastapi", "sqlalchemy", "jwt", "pandas", "numpy",
    "matplotlib", "pytorch", "tensorflow", "spark", "hadoop", "linux",
]


def _mock_analyze_job(jd_text: str) -> dict:
    texts = jd_text.lower()
    title = ""
    for line in jd_text.splitlines():
        if "实习" in line or "实习生" in line:
            if "岗位" in line or "开发" in line or "工程师" in line:
                title = line.strip()
                break
    if not title:
        m = re.search(r"(AI|大模型|后端|Python|算法)[^\n]{0,20}?(实习|开发|工程师)", jd_text)
        title = m.group(0) if m else "AI 应用开发实习"
    title = re.sub(r"^岗位[:：]\s*", "", title).strip()

    city = "远程"
    for c in _CITIES:
        if c in jd_text:
            city = c
            break

    salary_min = salary_max = 0
    for m in re.finditer(r"(\d+)[~\-~至](\d+)\s*(K|k|千|元)?", jd_text):
        salary_min, salary_max = int(m.group(1)), int(m.group(2))
        break

    duration = ""
    m = re.search(r"(\d+\s*周?|半年|一学期|长期|3个月以上|三个月)", jd_text)
    for line in jd_text.splitlines():
        if "实习" in line and re.search(r"月|周|期", line):
            duration = line.strip()[:30]
            break

    tech = [w for w in _TECH_WORDS if w in texts]
    # 必备技能：优先取"核心技术关键词"（语言/框架/AI 栈），保证错车间能识别出技能不匹配
    core = ["python", "java", "golang", "c++", "c#", "typescript", "javascript", "flask", "fastapi",
            "django", "spring", "rag", "langchain", "faiss", "pytorch", "tensorflow", "mysql"]
    must_skills = list(dict.fromkeys([w for w in tech if w in core])) or ["python"]
    plus_skills = list(dict.fromkeys([w for w in tech if w not in must_skills]))

    keywords = list(dict.fromkeys(tech + [k for k in ("AI", "大模型", "RAG", "Agent", "实习") if k in jd_text]))

    return JobProfile(
        title=title,
        company="",
        city=city,
        salary_min=salary_min,
        salary_max=salary_max,
        duration=duration,
        is_intern="实习" in jd_text,
        tech_requirements=tech,
        must_skills=must_skills,
        plus_skills=plus_skills,
        responsibilities=[ln.strip() for ln in jd_text.splitlines() if "负责" in ln or "职责" in ln][:5],
        keywords=keywords,
        summary=jd_text.strip().replace("\n", "")[:120],
    ).model_dump()