"""简历相关接口：上传 → 解析 → 分析。"""
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from ...agents.resume_analyzer import analyze_resume
from ...agents.resume_parser import parse_resume
from ...config import get_settings
from ...core.doc_parser import UnsupportedFormatError, clean_text, extract_text
from ...database import get_db
from ...models import AnalysisRecord, Resume
from ...schemas import AnalyzeRequest, AnalysisResult, ResumeInfo

router = APIRouter(prefix="/api/resume", tags=["resume"])
settings = get_settings()


@router.post("/upload", response_model=ResumeInfo)
def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """上传简历并解析为结构化数据。"""
    content = file.file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"文件超过 {settings.max_upload_mb}MB 限制")

    try:
        raw = clean_text(extract_text(file.filename or "", content))
    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not raw.strip():
        raise HTTPException(status_code=422, detail="未能从文件中提取到文本，请确认文件内容是文字而非扫描图片")

    info = parse_resume(raw)

    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    record = Resume(
        file_name=file.filename or "resume",
        file_type=ext,
        raw_text=raw[:20000],
        resume_info=info.model_dump(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return info


@router.post("/analyze", response_model=AnalysisResult)
def analyze(body: AnalyzeRequest, db: Session = Depends(get_db)):
    """对最近一次上传的简历做质量分析（MVP 简化：无账号体系，取最新一条）。"""
    rec = db.query(Resume).order_by(Resume.id.desc()).first()
    if rec is None:
        raise HTTPException(status_code=404, detail="尚未上传简历，请先 POST /api/resume/upload")

    info = ResumeInfo.model_validate(rec.resume_info)
    analysis = analyze_resume(info, body.target_job)

    db.add(
        AnalysisRecord(
            resume_id=rec.id,
            target_job=body.target_job or "",
            total_score=analysis.total_score,
            report=analysis.model_dump(),
        )
    )
    db.commit()
    return AnalysisResult(resume_info=info, analysis=analysis, target_job=body.target_job)