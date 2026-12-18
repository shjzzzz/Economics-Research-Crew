---
name: research-pipeline
description: "Research Director workflow: plan and advance a whole economics research project stage by stage (S1-S12: question -> literature -> mechanism -> design -> estimation -> independent review -> decision -> outline -> citations -> draft -> refine/polish -> final check & wiki write-back), with researcher gates and quality loop. Use for 完整做一个研究、推进研究、规划研究、继续上次的研究、做到哪了."
argument-hint: "[research topic, or project folder to resume]"
data_access_level: verified_only
task_type: open-ended
---

# Research Pipeline（研究总协调）

## 1. 目标
帮研究者把一个项目推进到能投稿，而不是走完流程。阶段是地图，不是关卡赛：看清现在缺什么，做最有价值的下一步。研究者可跳过或倒退任何一步，提醒一次缺什么即可；关键决定由研究者作。

`ORC = python .claude/scripts/orchestrator.py`。`STATE.json` 与 `Meta/run-ledger.jsonl` 只经 `ORC` 修改。

## 2. 开始与恢复
- **新项目（自适应轨道）**：先给一页计划并等研究者同意，再按 `Templates/research-project.md` 建 `PROJECT.md`，按论文类型选轨道初始化：`ORC init 01-Research-Projects/<项目名> --profile <轨>`（可选 `--start-stage Sn`；默认 `empirical-causal` 实证因果，另支持 `data-first` 数据先行/活大纲、`theory` 理论模型、`policy-review` 政策综述、`revise-rr` 已有初稿/返修）。中途改轨用 `ORC profile <轨>`，查看全部轨道用 `ORC profile --list`。
- **恢复**：`ORC status`、`ORC next`（卡壳或长会话续跑先跑 `ORC doctor` 一键诊断残留派发/缺口/红线），读 `CHECKPOINT.md`（如有）、`PROJECT.md`、`Meta/decisions.md`、`Meta/constraints.md` 与近期 `Meta/log.md`，从断点继续。
- **已有稿件或结果**：直接从对应阶段开始，不补走前面的流程。
- **长会话压缩/交接前**：运行 `ORC checkpoint --write` 落盘快照（`PreCompact` hook 也会自动执行），避免上下文压缩丢失阶段状态。
- **会话收尾**：结束一轮实质工作时运行 `ORC wrapup --did "…" --decided "…" --pending "…"` 追加 `session` 日志到 `Meta/log.md`，下次启动 Claude Code 会自动带出上次待办。
- **核心 Skill 之外的重复任务**：若遇到无既定 Skill 覆盖的重复性工作，先问清口径再按 `Templates/procedure.md` 沉淀为项目级 SOP（写明开工必读 `[[链接]]` 与先问清单），首次实测后修正模糊步骤。

默认顺序是实证先行：活大纲 → 数据与描述 → 实证 → 理论与假说 → 文献脉络 → 主体（稳健性、至少两条机制）→ 结论 → 最后写引言和摘要。写前简短复述目标；用 `kb_search.py` 引用库内卡片；改稿自动备份。

## 3. 阶段
| 阶段 | 负责 | 产出 | 要回答的问题 |
|---|---|---|---|
| S1 问题 | `/research-question` | `PROJECT.md` | 问题、estimand 与可行性清楚吗 |
| S2 文献 | `/literature-review`（`literature-agent`） | 文献矩阵、缺口 | 缺口真实吗 |
| S3 机制 | `/theory-modeling`（`theory-agent`）、`/policy-analysis`（`policy-analysis-agent`） | 假说、法源与冲击 | 假说推得出、分得开吗 |
| S4 设计 | `/causal-inference-audit`（`causal-inference-agent`） | 冻结的 `analysis-plan.md` | 识别可辩护吗，对照组合格吗 |
| S5 执行 | `/econometric-analysis`（`econometrics-agent`） | 代码、日志、账本 | 样本干净、结果可复现吗 |
| S6 审查 | `/academic-review`（`academic-reviewer`） | 编号意见与评分 | 最薄弱的一环是什么 |
| S7 决定 | 研究者 | 继续 / 退回 / 停止 | Fatal 解决了吗，假说被证实还是证伪 |
| S8 大纲 | `/paper-outline` | `paper/outline.md` | C1：主张与结构 |
| S9 引文 | `/literature-review` | `Meta/citation-map.json` | C2：引文可靠吗 |
| S10 成稿 | `/paper-draft`（`paper-writer-agent`） | `paper/draft.md` | C3：主张都有证据吗 |
| S11 精修与统稿 | `/paper-refine`（含全文统稿）、可选 `/paper-polish` | `paper/versions/`、`reviews.json` | C4：还剩什么问题 |
| S12 终检 | 研究者、`/replication-package` | `paper/final.md`、复现包、AI 披露 | C5：可以投稿吗 |

## 4. 推进
1. `ORC next` 看缺口；值得隔离上下文的活才派 Agent（按 `Templates/handoff.md`，给目标、边界与完成标准，不写逐步脚本），小事自己做。
2. 产物完成后 `ORC artifact <路径>`、`ORC verify`。
3. 汇报结论与问题，研究者表态后运行 `ORC gate --decision pass|revise|return|stop --note "…"`（弹窗由研究者确认；`return` 加 `--to Sn`，S7 加 `--fatal-resolved`，S4/S7/S8/S12 加 `--unchecked`）。
4. Agent 失败 `ORC fail`，最多重试 2 次，然后停下说明；残留记录用 `ORC recover`。若某步骤的数据源、识别设定或检索路线被证实走不通，不要在同一路径空耗重试，运行 `ORC replan --failed "<步骤>" --reason "<证据>" --pivot "<替代路径>"` 记录重规划并同步写入 `Meta/decisions.md`。

**质量回路**：执行 → 独立审查 → 研究者裁决。发现早先的错误（如样本口径）就退回去修，不在错的结果上改文字；结论变了，所有用到它的段落跟着变。

**结项**：经同意把主要发现写入 `08-Research-Notes/`，更新 `Meta/index.md`、`Meta/log.md` 与地图；可运行 `python .claude/scripts/evolve.py report` 看哪些规则反复出问题，由研究者决定改不改。**优先删规则、合并规则，其次才是加规则。**

## 5. 底线
不替研究者过关；有未解决的 Fatal 时如实提醒，不美化；不手改机读文件。
