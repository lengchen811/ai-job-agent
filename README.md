# AI求职智能Agent系统

面向"AI 应用开发实习"求职者的智能求职助手。

- **阶段0**：上传简历 → 结构化 → 简历质量分析报告
- **阶段1**：岗位 JD 分析 → 匹配评估 → 定制化简历优化（含 RAG 知识库）
- **阶段2**：投递工作台（打招呼话术 + 面试预答 + 投递状态跟踪漏斗）+ LangGraph 全流程编排
- **阶段3**：面试模拟 + 学习路线 + 求职数据看板 + Docker 部署

## 已实现功能

- 上传 PDF / Word 简历，自动抽取为结构化数据（基本信息、技能、项目）
- LLM 质量分析：总分 + 五维分项（技术栈 / 项目质量 / 数据指标 / 岗位匹配 / 表达）+ 优势 / 不足 / 建议
- **岗位分析**：粘贴岗位 JD → 提取岗位画像（技能要求 / 必备 / 加分 / 职责 / 薪资 / 城市 / 实习时长）
- **匹配评估**：个人 vs 岗位 → 匹配度 + 命中/缺失技能 + 优势/差距 + 重点补强项
- **简历优化**：针对岗位生成定制化简历版本（一句话定位 / 技能亮点 / 项目改写 / 完整文本）
- **打招呼话术**：针对岗位生成多条符合字数限制（Boss 直聘）的高回复率开场话术
- **面试预答**：预测该岗位可能被问的问题并给出答题要点（覆盖匹配差距）
- **投递工作台（半自动）**：一键生成"投递卡"，投递状态跟踪（已投/已读/约面/拒绝）+ 漏斗统计
- **LangGraph 全流程编排**：状态机串联 简历→岗位→匹配→优化→话术→预答，含低匹配补强分支
- **面试模拟**：基于简历与岗位出题，逐题作答评估（评分/亮点/不足/参考回答）
- **学习路线**：根据匹配差距生成短期补强清单（优先级/耗时/动作）
- **求职数据看板**：聚合岗位与投递记录，输出技能/城市/薪资/漏斗洞察
- **RAG 求职知识库**：岗位样本/简历范例/求职技巧向量检索，辅助各 Agent
- **Docker 部署**：容器化一键启动后端
- 三种大模型 Provider 可切换：通义千问 / OpenAI / **Mock（无 Key 可跑）**

## 项目结构

```
backend/
  app/
    main.py              # FastAPI 入口
    config.py            # 配置（.env）
    database.py          # SQLAlchemy（默认 SQLite，可切 MySQL）
    models.py            # ORM 模型
    schemas.py           # Pydantic 数据模型
    core/
      llm.py             # LLM 抽象层（qwen/openai/mock）
      doc_parser.py      # PDF / Word 解析
      embeddings.py      # Embedding 抽象（mock / 真实）
      rag_store.py       # RAG 知识库（FAISS 建库/检索/持久化）
    agents/
      resume_parser.py   # 简历解析 Agent
      resume_analyzer.py # 简历质量分析 Agent
      job_analyzer.py    # 岗位分析 Agent
      match_agent.py     # 匹配评估 Agent
      resume_optimizer.py# 简历优化 Agent
      outreach_agent.py  # 打招呼话术 Agent
      prep_agent.py      # 面试预答 Agent
      interview_agent.py # 面试模拟 Agent
      learning_plan_agent.py # 学习路线 Agent
    workflow/
      career_workflow.py # LangGraph 全流程编排（状态机 + 条件分支）
    api/routes/
      resumes.py         # 上传 + 分析接口
      jobs.py            # 岗位分析/匹配/优化/学习计划接口
      applications.py    # 投递工作台（投递卡/状态/漏斗）
      interview.py       # 面试模拟接口
      dashboard.py       # 求职数据看板
  knowledge_base/        # RAG 知识库文档（可自行增补）
  scripts/rebuild_kb.py  # 重建知识库索引
  tests/                 # pytest 测试
frontend/
  app.py                 # Streamlit 界面（7 个 Tab）
```

## 快速开始

### 1. 安装依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 配置大模型

```bash
cp .env.example .env
# 编辑 .env：LLM_PROVIDER 与相应 Key
```

- `LLM_PROVIDER=mock`：无需 Key，直接可跑（用于体验与测试）
- `LLM_PROVIDER=qwen`：填入 `DASHSCOPE_API_KEY`（通义千问/DashScope）
- `LLM_PROVIDER=openai`：填入 `OPENAI_API_KEY`（或任意 OpenAI 兼容接口）

### 3. 启动后端

```bash
uvicorn app.main:app --reload --port 8000
# 健康检查：curl http://localhost:8000/health
# 接口文档：http://localhost:8000/docs
```

### 4. 启动前端

```bash
cd ../frontend
streamlit run app.py
```

浏览器打开 Streamlit：上传简历 → 查看结构化 → 质量分析 → 粘贴岗位 JD 做匹配与简历优化。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/api/resume/upload` | 上传简历，返回结构化数据 |
| POST | `/api/resume/analyze` | 对最近上传的简历做质量分析 |
| POST | `/api/job/analyze` | 解析岗位 JD 为画像 |
| POST | `/api/job/match` | 匹配评估（个人 vs 岗位） |
| POST | `/api/job/optimize` | 针对岗位生成定制简历 |
| POST | `/api/job/process` | 一键：岗位分析 → 匹配 → 优化（LangGraph） |
| POST | `/api/applications` | 生成一张投递卡（岗位+匹配+话术+预答） |
| GET | `/api/applications` | 投递记录列表 |
| PATCH | `/api/applications/{id}/status` | 更新投递状态 |
| GET | `/api/applications/funnel` | 投递漏斗统计 |
| POST | `/api/interview/start` | 开始模拟面试 |
| POST | `/api/interview/answer` | 提交回答并评估 |
| GET | `/api/interview/next` | 获取下一题 |
| POST | `/api/job/plan` | 生成学习补强计划 |
| GET | `/api/dashboard/insights` | 求职数据看板聚合

## 投递工作台（半自动）

在 Streamlit「投递工作台」Tab：粘贴岗位 JD → 系统生成投递卡（打招呼话术 + 定制简历 + 面试预答）→ 你复制话术去 Boss 直聘发送 → 回来标记状态（已投/已读/约面/拒绝）→ 查看漏斗约面率。

> 半自动定位：系统负责"生成材料、节省时间"，**点击投递由你完成**，规避平台反爬与封号风险。

## RAG 知识库

启动时若检测到索引文件（`data/kb_index.faiss`）会自动加载；否则自动从 `knowledge_base/` 构建。增补文档后重建：

```bash
cd backend
python -m scripts.rebuild_kb
```

## Docker 部署（后端）

前置：`backend/.env` 已配置（含 `LLM_PROVIDER` 与 API Key）。

```bash
cd E:\实习\AI求职智能Agent系统
docker compose up -d --build
# 访问 http://localhost:8000/health 验证
```

- 数据（SQLite 数据库、RAG 索引）通过卷持久化到 `backend/data` 与 `backend/career.db`。
- 前端仍用 `streamlit run app.py` 本地启动，或如需容器化前端可后续补充。

## 测试

```bash
cd backend
python -m pytest tests/ -q   # 全部通过（mock provider，无需 API Key）
```

## 下一步（阶段3+）

面试模拟 Agent、学习路线 Agent、求职数据看板、Docker 部署与端到端打磨等，按实施计划推进。

> 合规说明：本项目为半自动求职辅助工具，不爬取、不模拟平台投递。