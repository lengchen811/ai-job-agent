"""学习路线 Agent：根据匹配差距生成短期补强清单。"""
from ..core import llm
from ..schemas import JobProfile, LearningPlan, LearningTask, MatchResult, ResumeInfo

SYSTEM_PROMPT = """你是一名求职教练。请根据求职者与目标岗位的匹配差距，生成一份 1-2 周的补强学习计划。
要求：
1. 只补"对方看重但你缺"的技能，按优先级排序（priority 1/2/3，1 最优先）。
2. 每个任务包含：skill 技能名、reason 为什么补、estimated_time 预计耗时、action 具体学什么/做什么小练习、example_topic 一个可做的练习主题。
3. 输出 3-5 个任务 JSON 数组。只输出 JSON。"""


def generate_learning_plan(
    resume: ResumeInfo, job: JobProfile, match: MatchResult
) -> LearningPlan:
    resp = llm.extract_structured(
        list[LearningTask],
        SYSTEM_PROMPT,
        f"【求职者简历】\n{resume.model_dump_json()}\n【目标岗位】\n{job.model_dump_json()}\n【匹配评估】\n{match.model_dump_json()}\n\n请生成补强学习计划 JSON 数组。",
        mock_factory=lambda: _mock_plan(job, match),
    )
    return LearningPlan(target_job=job.title, tasks=resp, summary="按优先级逐项补强岗位要求但当前欠缺的技能。")


def _mock_plan(job: JobProfile, match: MatchResult) -> list[dict]:
    gaps = match.critical_gaps or match.gaps
    tasks: list[LearningTask] = []
    priority = 1
    for g in gaps:
        tasks.append(
            LearningTask(
                priority=priority,
                skill=g,
                reason=f"岗位「{job.title}」要求，当前简历未体现",
                estimated_time="3-4 小时",
                action=f"学习 {g} 基础并做一个最小 Demo，写进对应项目",
                example_topic=f"用 {g} 实现一个能讲清原理的小功能",
            )
        )
        priority += 1
    if not tasks:
        tasks.append(
            LearningTask(
                priority=1,
                skill="深度学习规划",
                reason="当前匹配较好，可往更高阶方向补强",
                estimated_time="持续",
                action="在现有 RAG 项目上叠加 Agent/LangGraph 或提升检索精度",
                example_topic="给 RAG 系统加一个多 Agent 或混合检索重排",
            )
        )
    return [t.model_dump() for t in tasks]