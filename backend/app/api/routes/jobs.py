"""岗位相关接口：分析 JD → 匹配评估 → 简历优化（可一键串行）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...agents.job_analyzer import analyze_job
from ...agents.learning_plan_agent import generate_learning_plan
from ...agents.match_agent import match_resume_job
from ...agents.resume_optimizer import optimize_resume
from ...database import get_db
from ...models import Job, JobMatch, Resume
from ...schemas import (
    JobAnalyzeRequest,
    JobAnalyzeResult,
    JobProfile,
    LearningPlan,
    MatchResult,
    OptimizedResume,
    ResumeInfo,
)
from ...workflow.career_workflow import run_career_pipeline

router = APIRouter(prefix="/api/job", tags=["job"])


def _latest_resume(db: Session) -> Resume:
    rec = db.query(Resume).order_by(Resume.id.desc()).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="尚未上传简历，请先 POST /api/resume/upload")
    return rec


@router.post("/analyze", response_model=JobProfile)
def analyze_jd(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """解析岗位 JD 为结构化画像。"""
    if not body.jd_text.strip():
        raise HTTPException(status_code=400, detail="岗位 JD 不能为空")
    profile = analyze_job(body.jd_text)

    job = Job(title=profile.title, company=profile.company, raw_jd=body.jd_text, profile=profile.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    # 记录为最近岗位，供后续 match/optimize 复用
    setattr(db, "_latest_job_id", job.id)
    return profile


@router.post("/match", response_model=MatchResult)
def match_job(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """对给定 JD 做匹配评估（内部先分析岗位）。"""
    resume = _latest_resume(db)
    profile = analyze_job(body.jd_text)
    result = match_resume_job(ResumeInfo.model_validate(resume.resume_info), profile)

    job = Job(title=profile.title, company=profile.company, raw_jd=body.jd_text, profile=profile.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    db.add(JobMatch(resume_id=resume.id, job_id=job.id, match_score=result.match_score, report=result.model_dump()))
    db.commit()
    return result


@router.post("/optimize", response_model=OptimizedResume)
def optimize_job(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """针对给定 JD 生成定制化简历版本。"""
    resume = _latest_resume(db)
    profile = analyze_job(body.jd_text)
    match = match_resume_job(ResumeInfo.model_validate(resume.resume_info), profile)
    optimized = optimize_resume(ResumeInfo.model_validate(resume.resume_info), profile, match)
    return optimized


@router.post("/process", response_model=JobAnalyzeResult)
def process_job(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """一键走完：岗位分析 → 匹配 → 优化 → 话术 → 预答（LangGraph 全流程编排）。"""
    if not body.jd_text.strip():
        raise HTTPException(status_code=400, detail="岗位 JD 不能为空")
    resume = _latest_resume(db)
    card = run_career_pipeline(body.jd_text)

    job = Job(title=card.job.title, company=card.job.company, raw_jd=body.jd_text, profile=card.job.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    db.add(
        JobMatch(
            resume_id=resume.id,
            job_id=job.id,
            match_score=card.match.match_score,
            report=card.match.model_dump(),
            optimized=card.optimized.model_dump(),
        )
    )
    db.commit()
    return JobAnalyzeResult(profile=card.job, match=card.match, optimized=card.optimized)


@router.post("/plan", response_model=LearningPlan)
def learning_plan(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """针对岗位 JD 生成短期补强学习清单。"""
    if not body.jd_text.strip():
        raise HTTPException(status_code=400, detail="岗位 JD 不能为空")
    resume = _latest_resume(db)
    resume_info = ResumeInfo.model_validate(resume.resume_info)
    job = analyze_job(body.jd_text)
    match = match_resume_job(resume_info, job)
    return generate_learning_plan(resume_info, job, match)