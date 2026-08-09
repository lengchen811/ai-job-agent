"""面试模拟接口：开始一场模拟面试，逐题作答并评估。"""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...agents.interview_agent import evaluate_answer, generate_questions
from ...agents.job_analyzer import analyze_job
from ...agents.match_agent import match_resume_job
from ...database import get_db
from ...models import Resume
from ...schemas import InterviewFeedback, InterviewQuestion, InterviewStartResult, ResumeInfo

router = APIRouter(prefix="/api/interview", tags=["interview"])

# 内存会话（单用户 MVP；重启后清空）
_sessions: dict[str, dict] = {}


class StartRequest(BaseModel):
    jd_text: str = ""       # 可选：给岗位 JD 让面试更贴合
    num_questions: int = 6


class AnswerRequest(BaseModel):
    session_id: str
    answer: str


def _latest_resume(db: Session) -> ResumeInfo:
    rec = db.query(Resume).order_by(Resume.id.desc()).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="尚未上传简历，请先 POST /api/resume/upload")
    return ResumeInfo.model_validate(rec.resume_info)


@router.post("/start", response_model=InterviewStartResult)
def start(body: StartRequest, db: Session = Depends(get_db)):
    resume = _latest_resume(db)
    job = None
    match = None
    if body.jd_text.strip():
        job = analyze_job(body.jd_text)
        match = match_resume_job(resume, job)

    questions = generate_questions(resume, job, match, n=body.num_questions)
    sid = uuid.uuid4().hex[:12]
    _sessions[sid] = {
        "questions": questions,
        "index": 0,
        "resume": resume,
        "job": job,
    }
    return InterviewStartResult(session_id=sid, total=len(questions), question=questions[0])


@router.post("/answer", response_model=InterviewFeedback)
def answer(body: AnswerRequest, db: Session = Depends(get_db)):
    sess = _sessions.get(body.session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="会话不存在或已过期，请重新开始")
    if not body.answer.strip():
        raise HTTPException(status_code=400, detail="请先作答")

    idx = sess["index"]
    questions: list[InterviewQuestion] = sess["questions"]
    if idx >= len(questions):
        raise HTTPException(status_code=400, detail="已全部作答")

    feedback = evaluate_answer(questions[idx], body.answer, sess["resume"], sess["job"])
    # 返回时附带下一题（通过字段外信息，前端用 header 或单独字段）
    sess["index"] = idx + 1
    return feedback


@router.get("/next", response_model=InterviewQuestion)
def next_question(session_id: str):
    sess = _sessions.get(session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    idx = sess["index"]
    questions = sess["questions"]
    if idx >= len(questions):
        raise HTTPException(status_code=204, detail="已全部作答")
    return questions[idx]


@router.get("/sessions", response_model=list[dict])
def list_sessions():
    return [{"session_id": k, "progress": f"{v['index']}/{len(v['questions'])}"} for k, v in _sessions.items()]