---
name: rehearse-qa
description: "Rehearse academic seminar, conference talk, or thesis defense Q&A with economics audience personas, dreaded-question prep cards, and deterministic transcript grading (timing, hedge openers, buried answers). Use for 答辩演练、组会QA、模拟提问、宣讲问答、rehearse qa."
argument-hint: "[paper or slides path, optional: seminar|conference|defense]"
data_access_level: verified_only
task_type: open-ended
---

# Rehearse Q&A（学术报告 / 组会 / 答辩 Q&A 对抗演练）

## 1. 目标
针对经济学 seminar、学术会议宣讲或学位论文答辩，基于论文真实的识别假设、样本边界、删减内容与审稿历史做对抗演练，帮助研究者把高频致命问题练到“先给结论、一个证据、收口”。
- 诚实回答比话术重要：可修复的硬伤先回到改稿或补稳健性。
- 追问若提到已有文献，最好经 `Meta/citation-map.json` 或 `/literature-review` 核实，否则泛称“听众提出某替代解释”。
- 演练是准备，不预测现场必问什么。

## 2. 流程（参考）
1. **定场景与时长**：`seminar`（60–90 分钟随时打断）/ `conference`（15–20 分钟集中 Q&A）/ `defense`（学位答辩）；单题目标时长默认 45 秒，上限参考 75 秒。
2. **“最怕被问清单”（Dreaded Questions）**：读稿件、规格账本（`spec-ledger.json`）与审稿/修改日志，按 `概率 × 杀伤力` 提炼 8–12 个核心问题，常覆盖：
   - 识别假设与排他性约束（外生冲击是否混杂同期政策、平行趋势/预检验功效）；
   - 样本选择、极端值与度量误差；
   - 替代机制与竞争假说；
   - 经济量级与外部有效性（政策外推边界）。
3. **分角色追问**：可按热身 clarification → 计量/识别挑刺者 → 领域专家/制度质疑者 → 宏观/政策意义追问者 → 极端追问（curveball）推进。逐题发问、等研究者作答更像真实场景；研究者想要整份清单时直接给。
4. **作答后的教练反馈**：① 判定（通过/需复练）；② 做得好的点；③ 最关键的一处修正；④ 仅基于本文已有证据的示范答法（结论先行 → 一条数据/机制证据 → 停顿交回）；⑤ 未通过题可记入复练队列稍后重问。
5. **确定性评分与宣讲前小抄**：把问答整理为 `Q1:/A1:` 文本后运行：
   - `python .claude/scripts/paper_tools.py qa grade <transcript.md> --target-sec 45 --max-sec 75`
   - 机检项：预估语速时长、开头对冲词（“嗯/那个/好问题我觉得可能…”）、口头禅密度、是非题结论后置。
   - 可收尾输出**宣讲前小抄（Crib Sheet）**：每题压缩为“问题 → 一句话核心结论 → 一个账本数字/机制锚点”。
6. **学术年会海报 / 一页纸研究简报检查（可选）**：制作 ASSA/AOM/ASA/中国经济学学年会海报或政策/管理一页纸简报时，运行 `python .claude/scripts/paper_tools.py poster check <poster.md>`，核查中英文字数密度、社科四要素（研究问题 / 识别与数据方法 / 核心发现 / 政策或管理启示）、图表引用与 30 秒电梯陈述时长。
