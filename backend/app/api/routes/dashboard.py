"""求职数据看板：聚合已入库岗位与投递记录，输出技能/城市/薪资/漏斗洞察。"""
from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ...database import get_db
from ...models import Application, Job
from ...schemas import CityStat, DashboardInsights, FunnelStats, JobProfile, SkillStat

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

_job_profile = TypeAdapter(JobProfile)


@router.get("/insights", response_model=DashboardInsights)
def insights(db: Session = Depends(get_db)):
    jobs = db.query(Job).all()
    apps = db.query(Application).all()

    skill_counter: Counter[str] = Counter()
    city_counter: Counter[str] = Counter()
    salaries: list[float] = []
    match_scores: list[float] = []

    for j in jobs:
        try:
            p = _job_profile.validate_python(j.profile)
        except Exception:
            continue
        for s in p.tech_requirements:
            skill_counter[s] += 1
        if p.city and p.city != "远程":
            city_counter[p.city] += 1
        if p.salary_min and p.salary_max:
            salaries.append((p.salary_min + p.salary_max) / 2.0)

    for a in apps:
        # a.card 含 match 分数；也可用 a.match_score
        score = a.match_score
        if score:
            match_scores.append(score)

    funnel = FunnelStats(total=len(apps))
    for a in apps:
        if a.status == "has_applied":
            funnel.applied += 1
        elif a.status == "viewed":
            funnel.viewed += 1
        elif a.status == "interviewed":
            funnel.interviewed += 1
        elif a.status == "rejected":
            funnel.rejected += 1
    if funnel.total:
        funnel.interview_rate = round(funnel.interviewed / funnel.total * 100, 1)

    return DashboardInsights(
        total_jobs=len(jobs),
        total_applications=len(apps),
        funnel=funnel,
        top_skills=[SkillStat(skill=k, count=v) for k, v in skill_counter.most_common(10)],
        city_distribution=[CityStat(city=k, count=v) for k, v in city_counter.most_common(8)],
        avg_salary=round(sum(salaries) / len(salaries), 1) if salaries else 0.0,
        avg_match_score=round(sum(match_scores) / len(match_scores), 1) if match_scores else 0.0,
    )