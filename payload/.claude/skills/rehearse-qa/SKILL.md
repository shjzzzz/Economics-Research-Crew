---
name: rehearse-qa
description: "Rehearse academic seminar, conference talk, or thesis defense Q&A with economics audience personas, dreaded-question prep cards, and deterministic transcript grading (timing, hedge openers, buried answers). Use for 答辩演练、组会QA、模拟提问、宣讲问答、rehearse qa."
argument-hint: "[paper or slides path, optional: seminar|conference|defense]"
data_access_level: verified_only
task_type: open-ended
---

# Rehearse Q&A（学术报告 / 组会 / 答辩 Q&A 对抗演练）

## 1. 目标与边界
针对经济学 seminar、学术会议宣讲或学位论文答辩，基于论文真实的识别假设、样本边界、删减内容与审稿历史进行**逐题对抗演练**，帮助研究者把高频致命问题练到“先给结论、一个证据、收口”的条件反射。
- **诚实回答，不教话术掩盖缺陷**：可修复的硬伤先退回改稿/补稳健性，不靠演练回避。
- **禁止编造文献**：追问中若提及已有文献，须经库内 `Meta/citation-map.json` 或 `/literature-review` 核实，否则仅以“假设听众提出某替代解释”泛称。
- **不预测结果**：演练是准备，不保证现场必问或必然通过。

## 2. 核心流程
1. **定场景与时长**：确认场景（`seminar` 60–90 分钟随时打断 / `conference` 15–20 分钟集中 Q&A / `defense` 学位答辩），设定单题目标时长（默认 45 秒、上限 75 秒）。
2. **构建“最怕被问清单”（Dreaded Questions）**：读取稿件、规格账本（`spec-ledger.json`）与审稿/修改日志，按 `概率 × 杀伤力` 提炼 8–12 个核心问题，重点覆盖：
   - 识别假设与排他性约束（外生冲击是否混杂同期政策、平行趋势/预检验功效）；
   - 样本选择、极端值与度量误差；
   - 替代机制与竞争假说；
   - 经济量级与外部有效性（政策外推边界）。
3. **分角色逐题追问（一次一题，等研究者作答）**：
   - 轮次节奏：热身clarification → 计量/识别挑刺者 → 领域专家/制度质疑者 → 宏观/政策意义追问者 → 极端追问（curveball）。
   - **严禁一次性倾倒问题清单**；每次以角色口吻发问后停下等待回答。
4. **五步即时教练反馈**：每题作答后跳出角色给出：① 判定（通过/需复练）；② 做得好的点；③ 最关键的一处修正；④ 仅基于本文已有证据的示范答法（结论先行 → 一条数据/机制证据 → 停顿交回）；⑤ 未通过题记入复练队列，稍后重问。
5. **确定性评分与宣讲前小抄**：将问答整理为 `Q1:/A1:` 文本后运行：
   - `python .claude/scripts/paper_tools.py qa grade <transcript.md> --target-sec 45 --max-sec 75`
   - 机检项：预估语速时长、开头对冲词（“嗯/那个/好问题我觉得可能…”）、口头禅密度、是非题结论后置。
   - 收尾输出**宣讲前小抄（Crib Sheet）**：每题压缩为“问题 → 一句话核心结论 → 一个账本数字/机制锚点”。
6. **学术年会海报 / 一页纸研究简报检查（可选）**：制作 ASSA/AOM/ASA/中国经济学学年会海报或政策/管理一页纸简报时，运行 `python .claude/scripts/paper_tools.py poster check <poster.md>`，核查中英文字数密度、社科四要素（研究问题 / 识别与数据方法 / 核心发现 / 政策或管理启示）、图表引用与 30 秒电梯陈述时长。
