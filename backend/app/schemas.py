"""Pydantic 数据模型：结构化简历、质量分析报告。"""
from typing import Optional

from pydantic import BaseModel, Field


# ---------- 简历结构化 ----------
class BasicInfo(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""
    github: str = ""
    job_intent: str = ""
    school: str = ""
    major: str = ""
    edu_period: str = ""


class Project(BaseModel):
    name: str = ""
    period: str = ""
    tech_stack: str = ""
    summary: str = ""
    highlights: list[str] = Field(default_factory=list)


class ResumeInfo(BaseModel):
    basic: BasicInfo = Field(default_factory=BasicInfo)
    skills: list[str] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    self_eval: str = ""


# ---------- 质量分析 ----------
class DimensionScores(BaseModel):
    tech_stack: float = 0.0
    project_quality: float = 0.0
    data_metrics: float = 0.0
    job_match: float = 0.0
    expression: float = 0.0


class ResumeAnalysis(BaseModel):
    total_score: float = 0.0
    dimensions: DimensionScores = Field(default_factory=DimensionScores)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    summary: str = ""


# ---------- 分析请求 / 响应 ----------
class AnalyzeRequest(BaseModel):
    target_job: Optional[str] = None  # 目标岗位，用于"岗位匹配度"维度与针对性建议


class AnalysisResult(BaseModel):
    resume_info: ResumeInfo
    analysis: ResumeAnalysis
    target_job: Optional[str] = None


# ---------- 岗位分析 ----------
class JobProfile(BaseModel):
    title: str = ""
    company: str = ""
    city: str = ""
    salary_min: int = 0
    salary_max: int = 0
    duration: str = ""                       # 实习时长要求
    is_intern: bool = True
    tech_requirements: list[str] = Field(default_factory=list)
    must_skills: list[str] = Field(default_factory=list)
    plus_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    summary: str = ""


# ---------- 匹配评估 ----------
class MatchResult(BaseModel):
    match_score: float = 0.0                 # 0-100
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)          # 对方看重但你缺
    critical_gaps: list[str] = Field(default_factory=list) # 需要重点补/面试重点
    recommendation: str = ""


# ---------- 简历优化 ----------
class ProjectRewrite(BaseModel):
    original_name: str = ""
    rewritten: str = ""


class OptimizedResume(BaseModel):
    target_job: str = ""
    target_company: str = ""
    summary_line: str = ""
    skill_highlights: list[str] = Field(default_factory=list)
    project_rewrites: list[ProjectRewrite] = Field(default_factory=list)
    self_eval: str = ""
    keywords_added: list[str] = Field(default_factory=list)
    full_text: str = ""


# 岗位分析请求
class JobAnalyzeRequest(BaseModel):
    jd_text: str = ""


class JobAnalyzeResult(BaseModel):
    profile: JobProfile
    match: Optional[MatchResult] = None
    optimized: Optional[OptimizedResume] = None


# ---------- 打招呼话术 / 面试预答 ----------
class GreetingVariant(BaseModel):
    angle: str = ""          # 角度说明（突出项目/技能/诚意）
    text: str = ""           # 话术正文
    char_len: int = 0        # 实际字数


class PrepQuestion(BaseModel):
    question: str = ""
    answer_hint: str = ""


# ---------- 投递卡 ----------
class ApplicationCard(BaseModel):
    job: JobProfile
    match: MatchResult
    optimized: OptimizedResume
    greetings: list[GreetingVariant] = Field(default_factory=list)
    prep_questions: list[PrepQuestion] = Field(default_factory=list)
    caveat: str = ""         # 匹配度低时的补强提醒
    created_at: Optional[str] = None


# ---------- 投递状态 ----------
class ApplicationStatusUpdate(BaseModel):
    status: str = ""  # applied / viewed / interviewed / rejected（已投/已读/已约面/已拒）


class ApplicationOut(BaseModel):
    id: int
    job: JobProfile
    match_score: float
    status: str
    applied_at: Optional[str] = None
    feedback_at: Optional[str] = None


class FunnelStats(BaseModel):
    total: int = 0
    applied: int = 0
    viewed: int = 0
    interviewed: int = 0
    rejected: int = 0
    interview_rate: float = 0.0  # 约面率


APP_STATUS_LABELS = {
    "has_applied": "已投",
    "viewed": "已读",
    "interviewed": "已约面",
    "rejected": "已拒",
}


# ---------- 面试模拟 ----------
class InterviewQuestion(BaseModel):
    id: int = 0
    category: str = ""          # 项目/技术/行为
    question: str = ""
    reference_answer: str = ""


class InterviewFeedback(BaseModel):
    score: float = 0.0          # 0-100
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    reference_answer: str = ""
    summary: str = ""


class InterviewStartResult(BaseModel):
    session_id: str = ""
    total: int = 0
    question: InterviewQuestion


# ---------- 学习路线 ----------
class LearningTask(BaseModel):
    priority: int = 1
    skill: str = ""
    reason: str = ""            # 为什么补（对应岗位/差距）
    estimated_time: str = ""
    action: str = ""
    example_topic: str = ""


class LearningPlan(BaseModel):
    target_job: str = ""
    summary: str = ""
    tasks: list[LearningTask] = Field(default_factory=list)


# ---------- 数据看板 ----------
class SkillStat(BaseModel):
    skill: str = ""
    count: int = 0


class CityStat(BaseModel):
    city: str = ""
    count: int = 0


class DashboardInsights(BaseModel):
    total_jobs: int = 0
    total_applications: int = 0
    funnel: FunnelStats = Field(default_factory=FunnelStats)
    top_skills: list[SkillStat] = Field(default_factory=list)
    city_distribution: list[CityStat] = Field(default_factory=list)
    avg_salary: float = 0.0
    avg_match_score: float = 0.0