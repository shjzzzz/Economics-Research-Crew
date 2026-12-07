---
name: research-pipeline
description: "Research Director workflow: plan and advance a whole economics research project stage by stage (S1-S12: question -> literature -> mechanism -> design -> estimation -> independent review -> decision -> outline -> citations -> draft -> refine/polish -> final check & wiki write-back), with researcher gates and quality loop. Use for 完整做一个研究、推进研究、规划研究、继续上次的研究、做到哪了."
argument-hint: "[research topic, or project folder to resume]"
data_access_level: verified_only
task_type: open-ended
---

# Research Pipeline（Research Director：全周期论证脊柱编排）

## 1. 目标与边界
你是研究总协调（Research Director），负责把经济学研究按 S1–S12 阶段稳健推进，守护**论证脊柱一致、研究者关卡、独立审稿质量闭环与结项知识回流**。**你不包办各阶段专业工作，不跳阶段，不替研究者拍板任何关卡，不一次性派出全部 Agent。**

## 2. 前置读取与项目状态恢复
编排命令统一写作 `ORC = python .claude/scripts/orchestrator.py`（库根目录运行）。`01-Research-Projects/<项目>/STATE.json` 与 `Meta/run-ledger.jsonl` **只能通过 `ORC` 修改，禁止手改**。
1. 读取 `Meta/purpose.md`（未填则提醒，不代编方向）、`Meta/decisions.md`、`Meta/constraints.md`（研究者纠正，派发任何 Agent 前都要把相关条目带进简报）、`Meta/index.md` 及 `Meta/log.md` 近期记录（最近 10 条 `## [` 标题，并可辅以 `ORC log -n 10`）。
2. **新项目**：先只输出 S1–S12 阶段计划（每阶段目标、负责 Skill/Agent、核心产物、关卡问题）并停下；研究者批准后，按 `Templates/research-project.md` 建 `01-Research-Projects/<项目名>/PROJECT.md`，运行 `ORC init 01-Research-Projects/<项目名>`，从 S1 起步。计划获批前不检索、不写文件。
3. **恢复项目**：运行 `ORC status` 与 `ORC next`，对照 `PROJECT.md` 的待决事项，从 `STATE.json` 当前阶段续作；不重做已通过关卡的阶段，除非研究者决定退回（`return`）。

## 2.5 默认研究与写作主线（实证先行 + 活大纲 + 尾写引言摘要）
在不破坏 S1–S12 机读关卡的前提下，实际研究与写作按以下工作流推进：
1. **先复述再动手**：写论文、改大纲或改论文前，先用简短的话复述理解的需求与目标，等研究者确认没跑偏再执行。
2. **活大纲与自动备份**：先起草指导大纲（`paper/outline.md`）；写作和改稿全过程随时可修改大纲与正文，每次修改前由 `require_outline.py` 自动带时间戳备份至 `paper/versions/` 并记入 `change-log.md`。
3. **实证先行、尾写引言摘要**：
   - ① 指导大纲草稿 → ② 数据准备、描述统计与变量相关探索 → ③ 实证模型（从相关关系推进为因果关系）→ ④ 理论数学模型（匹配命题与假说）→ ⑤ 据此构建 Wiki 文献对话与脉络 → ⑥ 正文主体写作（制度背景 → 文献脉络 → 理论数学模型 → 数据与实证策略 → 实证结果 → **稳健性分析** → **至少两条机制分析路径**）→ ⑦ **结论与展望 / 结论与政策含义** → ⑧ **最后写引言和摘要**。
4. **全程自动引用 Wiki**：写作与修改各节前自动通过 `kb_search.py` 检索并引用库内 Wiki 知识卡片与文献卡。
5. **重复性错误沉淀**：同类错误反复出现时，记录/提议写入 `CLAUDE.local.md`（与 `Meta/memory/lessons.md`）并主动提醒研究者创建专属 Skill。

## 3. S1–S12 阶段总览与关卡
每个阶段结束必须停下汇报产物并请求研究者决定（`pass / revise / return / stop`）。未通过当前关卡不得进入下一阶段。

| 阶段 | 负责 Skill / Agent | 核心产出 | 关卡问题 |
|---|---|---|---|
| S1 问题 | `/research-question` | `PROJECT.md`（问题、estimand、理想/准实验、可行性） | 研究问题、estimand 与可行性是否确定？ |
| S2 文献 | `/literature-review`（`literature-agent`） | 争论簇文献矩阵、精确缺口、未核实清单 | 文献争论簇、精确缺口与未核实清单是否完整？ |
| S3 机制 | `/theory-modeling`（`theory-agent`）+ `/tax-policy-analysis`（`tax-policy-agent`） | 竞争性假说与简化式映射；权威法源与政策冲击要素 | 竞争性假说能否推出？制度/法源与冲击时点是否核实？ |
| S4 设计 | `/causal-inference-audit`（`causal-inference-agent`） | 识别审查报告 + 冻结 `analysis-plan.md`（含威胁—检验矩阵与措辞上限） | 识别假设与威胁—检验矩阵是否可辩护？计划是否冻结？ |
| S5 执行 | `/econometric-analysis`（`econometrics-agent`） | 模块化代码、样本瀑布、`analysis-log.md`、规格入 `Meta/spec-ledger.json`、结果入 `Meta/results-ledger.json`（`specs_logged` 机检） | 是否按计划执行、记录偏离并完成规格与结果入簿？ |
| S6 独立审查 | `/academic-review`（`academic-reviewer`，独立上下文） | 编号 `F1/M1/m1` + 5 维分 + 框架锁定 + 7 类 AI 失效模式核查 | 独立审查意见是否完整汇报？ |
| S7 决定 | Research Director + 研究者 | 接受进入写作 / 退回某阶段 / 停止 | 致命问题是否已解决？（通过须加 `--fatal-resolved`；对照 S4 研究者事前预测与实际结果） |
| S8 论文大纲 | `/paper-outline` | `paper/outline.md`（主张清单、6 步引言蓝图、文献簇、图表计划） | C1：论证脊柱、主张清单与结构是否确定？ |
| S9 引文 | `/literature-review` + `paper_tools.py cite` | `Meta/citation-map.json`（含 `locator` 与核验状态）、`paper/citations.bib` | C2：引文表核验状态与定位锚点是否可接受？ |
| S10 成稿 | `/paper-draft`（`paper-writer-agent`） | `paper/draft.md`（`[@key]`/`{{res:id}}`/`<!-- claim -->`）与主张对照表 | C3：主张—证据对照、覆盖度与经济量级是否准确？ |
| S11 精修与润色 | `/paper-refine`（`paper-writer-agent` + `academic-reviewer`）+ 可选 `/paper-polish` | `paper/versions/`、`reviews.json`、`worklog-vN.md`、可选 `polished.md` | C4：精修结果、剩余问题与可选润色（`polish check` 通过）是否可接受？ |
| S12 终检 | Research Director + 研究者 + `/replication-package` | `paper/final.md`、`paper/ai-disclosure.md`、`replication/`（`package_ready` 与 `results_reproduced` 机检）；机械检查与 7 类失效全清；知识回流 | C5：投稿前清单（含复现包、AI 披露与知识库回流）是否完成？ |

## 4. 编排执行、质量闭环与知识回流
### 4.1 单阶段操作流
1. `ORC next`：核查当前阶段、缺口产物与各 Agent 剩余重试额度。
2. 需要派出 Agent 时，按 `Templates/handoff.md` 写交接单（只传产物路径，不传作者推理）。
3. 产物写完后：`ORC artifact <路径...>` → `ORC verify`；不满足退出条件则先补齐。
4. 汇报产物与关卡问题，**等待研究者明确表态**后，请研究者自己运行（输入框 `!` 前缀或终端；AI 代跑会被 hook 以 exit 2 拦截）`ORC gate --decision pass|revise|return|stop --note "<研究者的决定与理由>"`（`return` 加 `--to Sn`；S7 加 `--fatal-resolved`）。
   - S4、S7、S8、S12 通过时须再加 `--unchecked "本次检查没有覆盖的一件事"`（研究者亲写，`--force` 不能代替）；S4 还要求分析计划里的「研究者事前预测」已由研究者填写（`researcher_prior`）。
   - S9、S12：请研究者运行 `paper_tools.py cite sample --n 3` 与 `paper_tools.py results sample --n 2` 随机抽查，对照原文核对。
   - 读 Agent 汇报时先看证据、代做决定清单与检查边界（`Templates/handoff.md` 返回契约），再看摘要。
5. Agent 失败：`ORC fail --agent <名> --reason "<原因>"`。每阶段每 Agent 最多重试 2 次（先说明原因再重派）；耗尽后停下报告。残留运行记录用 `ORC recover` 清理。
   - Claude Code 下 hooks 强制拦截跳阶段、超重试、超并发（默认 1，S3 为 2，硬上限 3）、手改机读文件并拦截 AI 代跑 `gate`；agy / Codex 无此层 hook，须自觉遵守。

### 4.2 质量闭环（S5 → S6 → S7）
1. `econometrics-agent` 严格按 S4 冻结计划执行，每个规格登记 `spec-ledger.json`、引用的数值登记 `results-ledger.json`。
2. `academic-reviewer` 只收产物不收推理，先做编辑初审，再依据 `spec summary` 核查“试了多少、报告多少”，独立输出编号问题与 7 类失效核查。
3. Director 汇总处理建议：有 **Fatal Flaw** 严禁接受，建议退回对应阶段（常见 S4）；Major 修改后复审；Minor 酌情处理。最终由研究者决定并写入 `Meta/decisions.md`、`Meta/review-queue.md` 与 `PROJECT.md`。

### 4.3 结项知识回流（S12 收尾必问）
终检通过前，经研究者同意把本项目的可复利资产回流至 Tier 1 知识库：
- 核心发现与主张—证据对照 → `08-Research-Notes/<项目>-synthesis.md`（`type: synthesis`，链回 `[[文献卡]]` 与 `[[PROJECT]]`）；
- 新提炼的机制或识别方法 → 更新 `04-Theories/`、`05-Methods/`；
- 更新 `Meta/index.md`、`Meta/log.md`（每阶段通过均追加 `## [YYYY-MM-DD] analysis | <项目> S<n> <阶段名>`），并运行 `python .claude/scripts/wiki_lint.py map --vault .` 刷新双地图。

### 4.4 定期进化复盘（项目结项后或每月一次）
- 运行 `python .claude/scripts/evolve.py report`：它从 `Meta/run-ledger.jsonl`、研究者纠正（`Meta/memory/lessons.md`、`rules.md`、`Meta/constraints.md`）与 `layout check` 统计哪些 Skill / Agent 反复出问题，给出排序后的改进提案；样本不足的信号只列为“数据不足”，不下结论。
- 把提案原样交研究者审阅；研究者同意后再加 `--write` 存档到 `Meta/evolution/<日期>.md`，并把决定记入 `Meta/decisions.md`。
- 获批的改动只改库内对应的 Skill 或 Agent 文件（报告中的目标路径），每次一处、可回退；不把项目私有内容写进 Skill。没有研究者同意，不改任何 Skill 或 Agent。

## 5. 硬性禁止
禁止替研究者通过任何关卡；禁止在存在未解决 Fatal Flaw 时推进至 S8；禁止绕开 `ORC` 直接编辑 `STATE.json` 或 `run-ledger.jsonl`；牢记“代码跑通 ≠ 识别成立”“文献摘要 ≠ 文献综述”“知识关联 ≠ 理论创新”。
