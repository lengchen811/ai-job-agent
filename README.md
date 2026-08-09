# AI 求职智能 Agent 系统

一个面向 **AI 应用开发实习**求职者的智能求职助手：从简历诊断、岗位匹配、定制简历优化，到 Boss 直聘半自动投递、面试模拟与求职数据复盘，形成求职**全流程闭环**。

基于 **LangGraph 多 Agent 编排 + RAG** 构建，既能帮你高效找实习，也是一个可部署的 LLM 应用工程示例。

---

## ✨ 核心功能

| 模块 | 说明 |
|---|---|
| 📄 **简历分析** | 上传 PDF/Word → 结构化抽取 → 五维度质量评分（技术栈/项目质量/数据指标/岗位匹配/表达）+ 优势/不足/改进建议 |
| 🎯 **岗位匹配** | 粘贴岗位 JD → 提取岗位画像 → 匹配度评分 + 命中/缺失技能 + 差距定位 + 重点补强项 |
| ✍️ **定制简历优化** | 针对具体岗位生成定制化简历版本（一句话定位/技能亮点/项目改写/完整文本） |
| 💬 **打招呼话术** | 生成多条符合字数限制（Boss 直聘）的高回复率开场话术 |
| 📇 **投递工作台** | 一键生成"投递卡"（话术+定制简历+面试预答），投递状态跟踪（已投/已读/约面/拒绝）+ 漏斗统计 |
| 🎤 **面试模拟** | 基于简历与岗位出题，逐题作答评估（评分/亮点/不足/参考回答） |
| 🧭 **学习路线** | 根据匹配差距生成短期补强清单（优先级/耗时/动作/练习） |
| 📊 **求职看板** | 聚合岗位与投递记录，输出热门技能/城市分布/薪资/漏斗洞察 |

## 🏗️ 技术架构

```
前端 Streamlit ──► FastAPI 后端 ──► LangGraph Agent 编排 ──► LLM(qwen/openai/mock)
                                      │                          │
                                      └──► 9 个专用 Agent         └── RAG 知识库(FAISS)
```

- **LangGraph 状态机**编排「简历 → 岗位分析 → 匹配 → 优化 → 话术 → 预答」全流程，支持按匹配分**条件分支**
- **9 个专用 Agent**：简历解析 / 简历分析 / 岗位分析 / 匹配评估 / 简历优化 / 话术生成 / 面试预答 / 面试模拟 / 学习规划
- **RAG 求职知识库**：FAISS 向量索引 + 混合检索，单次语义检索约 **300ms**（亚秒级），支撑各 Agent 检索增强
- **16 个 RESTful API**，统一异常处理与标准响应
- **三模型 Provider 可切换**：通义千问 / OpenAI / **Mock（无需 Key 即可跑通与测试）**

## 📁 项目结构

```
backend/
  app/
    main.py              # FastAPI 入口
    config.py            # 配置（.env）
    schemas.py           # Pydantic 数据模型（27 个）
    core/
      llm.py             # LLM 抽象层（qwen/openai/mock）+ 结构化输出
      doc_parser.py      # PDF / Word 解析
      embeddings.py      # Embedding 抽象
      rag_store.py       # RAG 知识库（FAISS）
    agents/              # 9 个专用 Agent
    workflow/
      career_workflow.py # LangGraph 全流程编排
    api/routes/          # resumes / jobs / applications / interview / dashboard
  knowledge_base/        # RAG 知识库文档（可自行增补）
  scripts/               # rebuild_kb / measure_rag_perf
  tests/                 # pytest 测试（21 个用例）
frontend/
  app.py                 # Streamlit 界面（7 个 Tab）
```

## 🚀 快速开始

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
cd backend
uvicorn app.main:app --reload --port 8000
# 健康检查：curl http://localhost:8000/health
# 接口文档：http://localhost:8000/docs
```

### 4. 启动前端

```bash
cd frontend
streamlit run app.py
```

浏览器打开 Streamlit，按 7 个 Tab 顺序使用：上传简历 → 结构化 → 质量分析 → 岗位分析 → 投递工作台 → 面试模拟 → 学习与看板。

## 🔌 API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/api/resume/upload` | 上传简历，返回结构化数据 |
| POST | `/api/resume/analyze` | 对最近上传的简历做质量分析 |
| POST | `/api/job/analyze` | 解析岗位 JD 为画像 |
| POST | `/api/job/match` | 匹配评估（个人 vs 岗位） |
| POST | `/api/job/optimize` | 针对岗位生成定制简历 |
| POST | `/api/job/process` | 一键完整流程（LangGraph） |
| POST | `/api/job/plan` | 生成学习补强计划 |
| POST | `/api/applications` | 生成投递卡 |
| GET | `/api/applications` | 投递记录列表 |
| PATCH | `/api/applications/{id}/status` | 更新投递状态 |
| GET | `/api/applications/funnel` | 投递漏斗统计 |
| POST | `/api/interview/start` | 开始模拟面试 |
| POST | `/api/interview/answer` | 提交回答并评估 |
| GET | `/api/interview/next` | 获取下一题 |
| GET | `/api/dashboard/insights` | 求职数据看板聚合 |

## 🧪 测试

```bash
cd backend
python -m pytest tests/ -q   # 21 个用例全部通过（mock provider，无需 API Key）
```

## 🐳 Docker 部署

前置：`backend/.env` 已配置（含 `LLM_PROVIDER` 与 API Key）。

```bash
docker compose up -d --build
# 访问 http://localhost:8000/health 验证
```

数据（SQLite、RAG 索引）通过卷持久化到 `backend/data` 与 `backend/career.db`。

## 📚 RAG 知识库

启动时自动从 `knowledge_base/` 构建索引（若已存在则加载）。增补文档后重建：

```bash
cd backend
python -m scripts.rebuild_kb
```

## ⚠️ 合规说明

本项目为**半自动**求职辅助工具：系统负责"生成材料、节省时间"（话术、定制简历、匹配分析），**实际点击投递由用户完成**，不爬取、不模拟平台投递，规避平台反爬与封号风险。

## 📄 License

MIT