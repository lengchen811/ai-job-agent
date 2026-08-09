"""投递工作台：投递卡、状态跟踪、漏斗统计。"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ...agents.job_analyzer import analyze_job
from ...agents.match_agent import match_resume_job
from ...agents.outreach_agent import generate_greetings
from ...agents.prep_agent import generate_prep_questions
from ...agents.resume_optimizer import optimize_resume
from ...database import get_db
from ...models import Application, Job, Resume
from ...schemas import (
    ApplicationCard,
    ApplicationOut,
    ApplicationStatusUpdate,
    FunnelStats,
    JobAnalyzeRequest,
    JobProfile,
    MatchResult,
    OptimizedResume,
    ResumeInfo,
)

router = APIRouter(prefix="/api/applications", tags=["applications"])

_job_profile_adapter = TypeAdapter(JobProfile)


def _latest_resume(db: Session) -> Resume:
    rec = db.query(Resume).order_by(Resume.id.desc()).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="尚未上传简历，请先 POST /api/resume/upload")
    return rec


def _build_card(db: Session, jd_text: str) -> ApplicationCard:
    """把单个岗位 JD 跑成一张完整投递卡（岗位→匹配→优化→话术→预答）。"""
    resume = _latest_resume(db)
    resume_info = ResumeInfo.model_validate(resume.resume_info)

    job = analyze_job(jd_text)
    match = match_resume_job(resume_info, job)
    optimized = optimize_resume(resume_info, job, match)
    greetings = generate_greetings(resume_info, job, match)
    prep = generate_prep_questions(resume_info, job, match)

    caveat = ""
    if match.match_score < 60:
        caveat = (
            f"⚠️ 匹配度仅 {match.match_score:.0f}，当前**不建议直接投递**。"
            f"建议先补：{'、'.join(match.critical_gaps) if match.critical_gaps else '相关技能'}，或换更匹配的岗位。"
        )

    return ApplicationCard(
        job=job,
        match=match,
        optimized=optimized,
        greetings=greetings,
        prep_questions=prep,
        caveat=caveat,
        created_at=datetime.now().isoformat(timespec="seconds"),
    )


@router.post("", response_model=ApplicationCard)
def create_application(body: JobAnalyzeRequest, db: Session = Depends(get_db)):
    """生成一张投递卡（不投递，仅产出材料）。"""
    if not body.jd_text.strip():
        raise HTTPException(status_code=400, detail="岗位 JD 不能为空")
    card = _build_card(db, body.jd_text)

    job = Job(title=card.job.title, company=card.job.company, raw_jd=body.jd_text, profile=card.job.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    db.add(
        Application(
            job_id=job.id,
            status="has_applied",  # 生成投递卡即视为已投待跟踪
            match_score=card.match.match_score,
            card=card.model_dump(),
        )
    )
    db.commit()
    return card


@router.get("", response_model=list[ApplicationOut])
def list_applications(db: Session = Depends(get_db)):
    """列出投递记录（含岗位画像与状态）。"""
    rows = db.query(Application).order_by(Application.id.desc()).all()
    out = []
    for app in rows:
        job = db.query(Job).filter(Job.id == app.job_id).first()
        profile = JobProfile.model_validate(job.profile) if job else JobProfile()
        out.append(
            ApplicationOut(
                id=app.id,
                job=profile,
                match_score=app.match_score,
                status=app.status,
                applied_at=app.applied_at.isoformat() if app.applied_at else None,
                feedback_at=app.feedback_at.isoformat() if app.feedback_at else None,
            )
        )
    return out


@router.patch("/{app_id}/status", response_model=ApplicationOut)
def update_status(app_id: int, body: ApplicationStatusUpdate, db: Session = Depends(get_db)):
    """更新投递状态：has_applied/viewed/interviewed/rejected。"""
    valid = {"has_applied", "viewed", "interviewed", "rejected"}
    if body.status not in valid:
        raise HTTPException(status_code=400, detail=f"status 必须为 {valid}")
    app = db.query(Application).filter(Application.id == app_id).first()
    if app is None:
        raise HTTPException(status_code=404, detail="投递记录不存在")
    app.status = body.status
    app.feedback_at = datetime.now()
    db.commit()
    job = db.query(Job).filter(Job.id == app.job_id).first()
    profile = JobProfile.model_validate(job.profile) if job else JobProfile()
    return ApplicationOut(
        id=app.id,
        job=profile,
        match_score=app.match_score,
        status=app.status,
        applied_at=app.applied_at.isoformat() if app.applied_at else None,
        feedback_at=app.feedback_at.isoformat() if app.feedback_at else None,
    )


@router.get("/funnel", response_model=FunnelStats)
def funnel_stats(db: Session = Depends(get_db)):
    """投递漏斗统计。"""
    rows = db.query(Application).all()
    stats = FunnelStats(total=len(rows))
    for app in rows:
        if app.status == "has_applied":
            stats.applied += 1
        elif app.status == "viewed":
            stats.viewed += 1
        elif app.status == "interviewed":
            stats.interviewed += 1
        elif app.status == "rejected":
            stats.rejected += 1
    if stats.total:
        stats.interview_rate = round(stats.interviewed / stats.total * 100, 1)
    return stats