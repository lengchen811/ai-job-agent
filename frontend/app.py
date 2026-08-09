"""AI求职智能Agent系统 · 阶段0 前端（Streamlit）

运行：streamlit run frontend/app.py
后端默认地址：http://localhost:8000
"""
import requests
import streamlit as st

API_BASE = st.sidebar.text_input("后端地址", value="http://localhost:8000")

st.set_page_config(page_title="AI求职Agent · 求职工作台", page_icon="📄", layout="wide")
st.title("📄 AI 求职智能 Agent · 求职工作台")
st.caption("阶段0-3：简历 → 岗位 → 投递 → 面试 → 看板（面向 AI 应用开发实习）")

tab_upload, tab_parse, tab_analyze, tab_job, tab_workbench, tab_interview, tab_dash = st.tabs(
    ["1. 上传", "2. 结构化", "3. 分析", "4. 岗位", "5. 投递", "6. 面试模拟", "7. 学习与看板"]
)

with tab_upload:
    st.subheader("上传简历")
    st.info("支持 PDF / Word。后端为 mock 模式时无需 API Key 即可体验。")
    file = st.file_uploader("选择简历文件", type=["pdf", "docx", "doc"])
    if st.button("上传并解析", type="primary", disabled=file is None):
        if file:
            with st.spinner("正在解析简历..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/resume/upload",
                        files={"file": (file.name, file.getvalue())},
                        timeout=60,
                    )
                    resp.raise_for_status()
                    st.session_state["resume_info"] = resp.json()
                    st.success("解析成功，请到「2. 结构化结果」查看。")
                except requests.exceptions.RequestException as exc:
                    detail = ""
                    if isinstance(getattr(exc, "response", None), requests.Response):
                        try:
                            detail = exc.response.json().get("detail", "")
                        except Exception:
                            detail = exc.response.text
                    st.error(f"解析失败：{detail or exc}")

with tab_parse:
    st.subheader("结构化简历")
    info = st.session_state.get("resume_info")
    if not info:
        st.info("请先在上方上传简历。")
    else:
        col1, col2 = st.columns([1, 1])
        with col1:
            st.markdown("**基本信息**")
            b = info.get("basic", {})
            st.markdown(f"- **姓名**：{b.get('name', '')}")
            st.markdown(f"- **电话**：{b.get('phone', '')}")
            st.markdown(f"- **邮箱**：{b.get('email', '')}")
            st.markdown(f"- **求职意向**：{b.get('job_intent', '')}")
            st.markdown(f"- **学校**：{b.get('school', '')}")
            st.markdown(f"- **专业**：{b.get('major', '')}")
            st.markdown(f"- **在校时间**：{b.get('edu_period', '')}")
            if b.get("github"):
                st.markdown(f"- **GitHub**：{b.get('github', '')}")
            st.markdown("**技能栈**")
            st.write("、".join(info.get("skills", [])) or "（空）")
        with col2:
            st.markdown(f"**项目（{len(info.get('projects', []))} 个）**")
            for p in info.get("projects", []):
                st.markdown(f"- **{p.get('name')}** `{p.get('tech_stack')}`")
                if p.get("highlights"):
                    for h in p.get("highlights", []):
                        st.markdown(f"  - {h}")

with tab_analyze:
    st.subheader("简历质量分析")
    target_job = st.text_input("目标岗位（可选，用于匹配度与针对性建议）", value="AI 应用开发实习")
    if st.button("生成分析报告", type="primary"):
        if "resume_info" not in st.session_state:
            # 未上传时也尝试调用后端（后端会取数据库最新一条）
            pass
        with st.spinner("AI 正在评估简历..."):
            try:
                resp = requests.post(
                    f"{API_BASE}/api/resume/analyze",
                    json={"target_job": target_job or None},
                    timeout=120,
                )
                resp.raise_for_status()
                st.session_state["analysis_result"] = resp.json()
                st.success("分析完成。")
            except requests.exceptions.RequestException as exc:
                detail = ""
                if isinstance(getattr(exc, "response", None), requests.Response):
                    try:
                        detail = exc.response.json().get("detail", "")
                    except Exception:
                        detail = exc.response.text
                st.error(f"分析失败：{detail or exc}")

    result = st.session_state.get("analysis_result")
    if result:
        analysis = result["analysis"]
        dims = analysis.get("dimensions", {})
        score = analysis.get("total_score", 0)

        st.markdown(f"## 总分：**{score:.1f}** / 100")
        c1, c2, c3, c4, c5 = st.columns(5)
        for col, (key, label) in zip(
            (c1, c2, c3, c4, c5),
            [
                ("tech_stack", "技术栈"),
                ("project_quality", "项目质量"),
                ("data_metrics", "数据指标"),
                ("job_match", "岗位匹配"),
                ("expression", "表达逻辑"),
            ],
        ):
            col.metric(label, f"{dims.get(key, 0):.0f}")

        st.markdown("**总结**")
        st.write(analysis.get("summary", ""))

        colA, colB = st.columns(2)
        with colA:
            st.markdown("**✅ 优势**")
            for s in analysis.get("strengths", []):
                st.markdown(f"- {s}")
        with colB:
            st.markdown("**⚠️ 不足**")
            for w in analysis.get("weaknesses", []):
                st.markdown(f"- {w}")

        st.markdown("**💡 优化建议**")
        for s in analysis.get("suggestions", []):
            st.markdown(f"- {s}")

        st.caption("提示：报告基于通义千问/OpenAI（或 mock）。阶段0 仅做分析，简历优化/投递在后续阶段。")

with tab_job:
    st.subheader("岗位分析 · 匹配评估 · 简历优化")
    st.info("粘贴一个岗位 JD（如 Boss 直聘的岗位描述），系统自动完成：岗位画像 → 匹配度 → 定制简历。")
    jd = st.text_area("岗位 JD 文本", height=220, placeholder="粘贴岗位描述…")
    if st.button("一键分析岗位", type="primary"):
        if not jd.strip():
            st.warning("请先粘贴岗位 JD。")
        else:
            with st.spinner("正在分析岗位并评估匹配、生成定制简历..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/job/process",
                        json={"jd_text": jd},
                        timeout=180,
                    )
                    resp.raise_for_status()
                    st.session_state["job_result"] = resp.json()
                    st.success("分析完成。")
                except requests.exceptions.RequestException as exc:
                    detail = ""
                    if isinstance(getattr(exc, "response", None), requests.Response):
                        try:
                            detail = exc.response.json().get("detail", "")
                        except Exception:
                            detail = exc.response.text
                    st.error(f"分析失败：{detail or exc}")

    result = st.session_state.get("job_result")
    if result:
        profile = result["profile"]
        match = result["match"]
        optimized = result["optimized"]

        st.markdown(f"### 🎯 {profile.get('title')}")
        meta = f"{profile.get('city') or '城市未知'} ｜ 实习岗：{'是' if profile.get('is_intern') else '否'}"
        if profile.get("salary_min"):
            meta += f" ｜ 薪资：{profile.get('salary_min')}~{profile.get('salary_max')}"
        if profile.get("duration"):
            meta += f" ｜ {profile.get('duration')}"
        st.caption(meta)

        st.markdown("**技能要求**")
        st.write("、".join(profile.get("tech_requirements", [])) or "（未提取到）")
        st.markdown("**必备技能**")
        st.write("、".join(profile.get("must_skills", [])) or "（无）")
        st.markdown("**加分技能**")
        st.write("、".join(profile.get("plus_skills", [])) or "（无）")

        st.divider()
        st.markdown(f"### 📊 匹配度：**{match.get('match_score', 0):.0f}** / 100")
        st.progress(min(max(match.get("match_score", 0) / 100, 0), 1.0))
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**✅ 命中技能**")
            for s in match.get("matched_skills", []):
                st.markdown(f"- {s}")
            st.markdown("**💪 优势**")
            for s in match.get("strengths", []):
                st.markdown(f"- {s}")
        with col2:
            st.markdown("**❌ 缺失技能**")
            for s in match.get("missing_skills", []):
                st.markdown(f"- {s}")
            st.markdown("**⚠️ 差距**")
            for s in match.get("gaps", []):
                st.markdown(f"- {s}")
            st.markdown("**🔴 重点补**")
            for s in match.get("critical_gaps", []):
                st.markdown(f"- {s}")
        st.info(match.get("recommendation", ""))

        st.divider()
        st.markdown("### ✍️ 定制化简历")
        st.markdown(f"**一句话定位**：{optimized.get('summary_line', '')}")
        st.markdown("**技能亮点**")
        st.write("、".join(optimized.get("skill_highlights", [])))
        st.markdown("**项目改写**")
        for pr in optimized.get("project_rewrites", []):
            st.markdown(f"- **{pr.get('original_name')}**")
            st.markdown(f"  {pr.get('rewritten')}")
        st.markdown("**建议补充关键词**")
        st.write("、".join(optimized.get("keywords_added", [])) or "（无）")
        with st.expander("查看完整优化后简历文本（可复制）"):
            st.text(optimized.get("full_text", ""))

with tab_workbench:
    st.subheader("投递工作台（半自动）")
    st.info("半自动流程：系统生成「投递卡」（定制话术 + 定制简历 + 面试预答）→ 你一键复制去 Boss 直聘投递 → 回来标记状态。系统不替你在平台点击投递。")

    st.markdown("#### 生成投递卡")
    wb_jd = st.text_area("粘贴岗位 JD（生成该岗位的投递卡）", height=120, key="wb_jd")
    if st.button("🚀 生成投递卡", type="primary"):
        if not wb_jd.strip():
            st.warning("请先粘贴岗位 JD。")
        else:
            with st.spinner("LangGraph 全流程编排中（岗位→匹配→优化→话术→预答）..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/applications",
                        json={"jd_text": wb_jd},
                        timeout=180,
                    )
                    resp.raise_for_status()
                    st.session_state["card"] = resp.json()
                    st.success("投递卡已生成。")
                except requests.exceptions.RequestException as exc:
                    detail = ""
                    if isinstance(getattr(exc, "response", None), requests.Response):
                        try:
                            detail = exc.response.json().get("detail", "")
                        except Exception:
                            detail = exc.response.text
                    st.error(f"生成失败：{detail or exc}")

    card = st.session_state.get("card")
    if card:
        if card.get("caveat"):
            st.warning(card["caveat"])
        st.markdown(f"### 🎯 {card['job'].get('title', '')} ｜ 匹配度 {card['match'].get('match_score', 0):.0f}")
        st.markdown("**💬 打招呼话术（复制后去 Boss 直聘发送）**")
        for g in card.get("greetings", []):
            st.code(g.get("text", ""), language=None)
            st.caption(f"角度：{g.get('angle', '')} ｜ {g.get('char_len', 0)}字")
        st.markdown("**📝 面试预答准备**")
        for q in card.get("prep_questions", []):
            st.markdown(f"- **Q**：{q.get('question', '')}")
            st.markdown(f"  *A*：{q.get('answer_hint', '')}")
        with st.expander("定制化简历（可复制）"):
            st.text(card.get("optimized", {}).get("full_text", ""))

    st.divider()
    st.markdown("#### 投递记录与漏斗")
    col_s, col_f = st.columns([1, 1])
    with col_s:
        if st.button("🔄 刷新投递列表"):
            st.session_state.pop("apps", None)
    with col_f:
        if st.button("📊 查看漏斗"):
            try:
                fu = requests.get(f"{API_BASE}/api/applications/funnel", timeout=10).json()
                st.session_state["funnel"] = fu
            except requests.exceptions.RequestException as exc:
                st.error(f"获取漏斗失败：{exc}")

    if "apps" not in st.session_state or st.button("读取投递记录"):
        try:
            st.session_state["apps"] = requests.get(f"{API_BASE}/api/applications", timeout=10).json()
        except requests.exceptions.RequestException as exc:
            st.session_state["apps"] = []
            st.error(f"读取失败：{exc}")

    for a in st.session_state.get("apps", []):
        job = a.get("job", {})
        with st.expander(f"#{a.get('id')} {job.get('title', '')}（{job.get('city', '?')}）· {a.get('status', '')}"):
            st.caption(f"匹配度 {a.get('match_score', 0):.0f} ｜ 投递时间 {a.get('applied_at', '')}")
            st.selectbox(
                "更新状态",
                options=["has_applied", "viewed", "interviewed", "rejected"],
                index=["has_applied", "viewed", "interviewed", "rejected"].index(a.get("status", "has_applied")),
                key=f"status_{a.get('id')}",
            )
            if st.button("保存状态", key=f"save_{a.get('id')}"):
                status = st.session_state[f"status_{a.get('id')}"]
                try:
                    requests.patch(
                        f"{API_BASE}/api/applications/{a.get('id')}/status",
                        json={"status": status},
                        timeout=10,
                    ).raise_for_status()
                    st.success("已更新")
                    st.session_state["apps"] = requests.get(f"{API_BASE}/api/applications", timeout=10).json()
                except requests.exceptions.RequestException as exc:
                    st.error(f"更新失败：{exc}")

    fu = st.session_state.get("funnel")
    if fu:
        st.markdown(
            f"**投递 {fu.get('total', 0)} ｜ 已投 {fu.get('applied', 0)} ｜ "
            f"已读 {fu.get('viewed', 0)} ｜ 约面 {fu.get('interviewed', 0)} ｜ "
            f"拒绝 {fu.get('rejected', 0)} ｜ 约面率 {fu.get('interview_rate', 0)}%**"
        )

with tab_interview:
    st.subheader("🤝 面试模拟")
    st.info("基于你的简历 + 目标岗位出题，逐题作答并评估。建议对正在投的岗位提前练习。")
    iv_jd = st.text_area("目标岗位 JD（可选，让面试更贴合）", height=90, key="iv_jd")
    c_s, c_q = st.columns([1, 1])
    with c_s:
        iv_n = st.number_input("题目数量", min_value=3, max_value=8, value=6, step=1)
    with c_q:
        if st.button("🎤 开始模拟面试", type="primary"):
            with st.spinner("面试官正在出题..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/interview/start",
                        json={"jd_text": iv_jd or "", "num_questions": int(iv_n)},
                        timeout=120,
                    )
                    resp.raise_for_status()
                    st.session_state["interview"] = resp.json()
                    st.session_state["iv_count"] = 1
                    st.session_state.pop("iv_feedback", None)
                    st.session_state.pop("iv_done", None)
                    st.success("面试开始！")
                except requests.exceptions.RequestException as exc:
                    st.error(f"启动失败：{exc}")

    iv = st.session_state.get("interview")
    if iv:
        q = iv.get("question", {})
        cur = st.session_state.get("iv_count", 1)
        st.markdown(f"### 第 {cur} / {iv.get('total', '?')} 题")
        st.markdown(f"**{q.get('category', '')}**：{q.get('question', '')}")
        answer = st.text_area("你的回答", height=140, key="iv_answer")
        if st.button("提交回答并评估", type="primary"):
            if not answer.strip():
                st.warning("请先输入回答。")
            else:
                with st.spinner("评估中..."):
                    try:
                        resp = requests.post(
                            f"{API_BASE}/api/interview/answer",
                            json={"session_id": iv.get("session_id"), "answer": answer},
                            timeout=120,
                        )
                        resp.raise_for_status()
                        st.session_state["iv_feedback"] = resp.json()
                        # 取下一题
                        nid = st.session_state["interview"]["session_id"]
                        nxt = requests.get(f"{API_BASE}/api/interview/next", params={"session_id": nid}, timeout=30)
                        cur = st.session_state.get("iv_count", 1)
                        if nxt.status_code == 200:
                            iv["question"] = nxt.json()
                            st.session_state["iv_count"] = cur + 1
                        else:
                            st.session_state.pop("interview", None)
                            st.session_state["iv_done"] = True
                    except requests.exceptions.RequestException as exc:
                        st.error(f"评估失败：{exc}")

        fb = st.session_state.get("iv_feedback")
        if fb:
            st.markdown(f"#### 评分：{fb.get('score', 0):.0f} / 100")
            st.progress(min(max(fb.get("score", 0) / 100, 0), 1.0))
            colA, colB = st.columns(2)
            with colA:
                st.markdown("**✅ 亮点**")
                for s in fb.get("strengths", []):
                    st.markdown(f"- {s}")
            with colB:
                st.markdown("**⚠️ 不足**")
                for w in fb.get("weaknesses", []):
                    st.markdown(f"- {w}")
            st.markdown("**📖 参考回答**")
            st.write(fb.get("reference_answer", ""))
            st.info(fb.get("summary", ""))
        if st.session_state.get("iv_done"):
            st.success("本轮面试全部完成！点击「开始模拟面试」可再来一轮。")

with tab_dash:
    st.subheader("📊 学习路线 与 求职数据看板")
    st.markdown("#### 学习路线（针对岗位补强）")
    lp_jd = st.text_area("粘贴岗位 JD 生成补强计划", height=90, key="lp_jd")
    if st.button("生成学习计划", type="primary"):
        with st.spinner("生成补强清单..."):
            try:
                r = requests.post(f"{API_BASE}/api/job/plan", json={"jd_text": lp_jd or ""}, timeout=120)
                r.raise_for_status()
                st.session_state["plan"] = r.json()
            except requests.exceptions.RequestException as exc:
                st.error(f"生成失败：{exc}")
    plan = st.session_state.get("plan")
    if plan:
        st.markdown(f"**{plan.get('target_job', '')}**")
        for t in plan.get("tasks", []):
            prio = t.get("priority", 1)
            st.markdown(
                f"- **P{prio} · {t.get('skill', '')}**（{t.get('estimated_time', '')}）\n"
                f"  - 为什么：{t.get('reason', '')}\n"
                f"  - 怎么做：{t.get('action', '')}\n"
                f"  - 练习：{t.get('example_topic', '')}"
            )

    st.divider()
    st.markdown("#### 求职数据看板")
    if st.button("📊 加载看板数据"):
        with st.spinner("聚合数据中..."):
            try:
                d = requests.get(f"{API_BASE}/api/dashboard/insights", timeout=30).json()
                st.session_state["dash"] = d
            except requests.exceptions.RequestException as exc:
                st.error(f"加载失败：{exc}")
    d = st.session_state.get("dash")
    if d:
        fu = d.get("funnel", {})
        st.markdown(
            f"**岗位 {d.get('total_jobs', 0)} ｜ 投递 {d.get('total_applications', 0)} ｜ "
            f"平均匹配分 {d.get('avg_match_score', 0)} ｜ 平均薪资 {d.get('avg_salary', 0)}**"
        )
        st.markdown(
            f"🚀 投递漏斗：投 {fu.get('applied', 0)} ｜ 读 {fu.get('viewed', 0)} ｜ "
            f"约面 {fu.get('interviewed', 0)} ｜ 拒 {fu.get('rejected', 0)} ｜ 约面率 {fu.get('interview_rate', 0)}%"
        )
        st.markdown("**热门技能需求**")
        st.write("、".join(f"{s.get('skill')}({s.get('count')})" for s in d.get("top_skills", [])) or "暂无数据")
        st.markdown("**岗位城市分布**")
        st.write("、".join(f"{c.get('city')}({c.get('count')})" for c in d.get("city_distribution", [])) or "暂无数据")