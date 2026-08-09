"""FastAPI 应用入口。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import applications, dashboard, interview, jobs, resumes
from .config import get_settings
from .database import Base, engine

settings = get_settings()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI求职智能Agent系统",
    description="面向 AI 应用开发实习求职的简历解析与质量分析服务（阶段0）",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # MVP 阶段放开；生产按需收紧
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(resumes.router)
app.include_router(jobs.router)
app.include_router(applications.router)
app.include_router(interview.router)
app.include_router(dashboard.router)


@app.get("/health")
def health():
    return {"status": "ok", "provider": settings.llm_provider}