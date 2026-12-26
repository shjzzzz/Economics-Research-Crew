---
name: paper-refine
description: "Refine a paper draft through independent review rounds (F1/M1/m1 checklist + 5 scores, accept only on measurable improvement, else revert, max 3 rounds) and manage external journal R&R via a traceability matrix. Use for 精修、修改稿、返修、R&R、按审稿意见修改、润色并审阅、多轮修改、全文统稿、一致性审查."
argument-hint: "[project folder / draft path]"
data_access_level: verified_only
task_type: open-ended
---

# Paper Refine（S11：改稿与返修）

## 1. 目标
让论文变好，不是让评分变好。先修实质（样本、识别、推导、结论），再修表达（学科思维与语言见 `.claude/skills/paper-draft/references/expert-voice.md`）；实质有错时先退回去修，不在错的结果上润色。重写先动结构：调整段落顺序、删去最不承重的段落、找出句子里真正的主张，不把研究者粗糙但真实的原话磨平；删减后补回被误伤的具体细节。

## 2. 先判断是哪种改稿
| 情形 | 做法 |
|---|---|
| 研究者直接提意见 | 简短复述后直接改，改完说明；不必走评审循环 |
| 要系统提升质量 | 3.1 评审循环 |
| 期刊审稿意见 | 3.2 返修 |
| 各节已改完，要全文统稿或一致性审查 | 按 `references/integration.md` 统稿：先给发现分级，再做七项统稿任务 |
| 只要语言 | `/paper-polish` |

改前自动备份到 `paper/versions/`。同一个意见适用全文时一次改到位，包括摘要、英文摘要、结论和表注。同类问题反复出现时，找出造成它的规则并提议修改。

## 3. 做法
### 3.1 评审循环
`PT = python .claude/scripts/paper_tools.py`
0. **双视角分离反思（可选，长稿大改前有用）**：将反思拆为两个独立视角——**Researcher Pass**（只查主张与证据对齐、识别风险、引文锚点与相关性、规格覆盖）与 **Writer Pass**（只查叙事主线、摘要/引言契约、段落起承转合、表图可读性与行文摩擦），分别记录后再合并为一份修订清单，避免文字润色掩盖技术漏洞。
1. `PT refine start paper/draft.md` 建基线；按 `/academic-review` 审稿并 `review verify`。
2. `PT refine record --version v0 --fatal F --major M --minor m --scores ident=5,contrib=6,inst=6,consist=7,write=6 [--metrics hedge=11,translationese=0,list_patterns=0,errors=0]`（写作指标可由 `PT polish scan <稿件>` 直接统计）。
3. 改成 `paper/versions/vN.md`（长改派 `paper-writer-agent`，局部改稿先跑 `PT envelope <稿件> --section <节>` 生成全局脊柱锚点），在 `paper/worklog-vN.md` 记下回应了什么。**按缺陷类型自适应派驻专业子智能体**：理论推导缺陷派 `theory-agent`，边界反例与假设消融独立核查派 `theory-verifier-agent`（更新并重跑 `theory/verify_model.py`）；法源与政策时点问题派 `policy-analysis-agent`；补查文献派 `literature-agent`，核对引文归因忠实度派 `citation-auditor`；识别威胁与因果措辞超界派 `causal-inference-agent`；需补跑规格、数据体检或稳健性边界派 `econometrics-agent`。化解不了的问题写入内部 `worklog-vN.md` 与 `Meta/review-queue.md` 交研究者裁决；要新分析的写入 `Meta/review-queue.md`（分析结果不凭空补造）。新增引文先 `cite add` / `cite verify`。
4. 对照原清单复评（尽量同一审稿人），`PT refine record --version vN --carried-fatal a --carried-major b --new-fatal c --new-major d --minor m --scores … [--metrics …]`。脚本按 **KEEP / REVERT / TIE** 给出回归判定：客观指标退步时通常宜 `revert`，“读起来更顺”不是理由；回退就从采用版重改。
5. Fatal 与 Major 归零，或几轮下来没有增益时，可以停步。`PT refine status` 看轨迹；可复用的改稿教训用 `python .claude/scripts/evolve.py lesson append --skill paper-refine --scope recurring --issue "…" --rec "…"` 沉淀至 `Meta/memory/lessons.md`。

**表图与正文数字同源**：表图更新后 `results refresh`（或 `import`）→ `render` → `results check`，重读所有用到它的句子（含摘要、引言、结论），连同脚注、表注和图注一起改解释（`.claude/skills/paper-draft/references/figure-table-sync.md`）。

### 3.2 期刊返修
1. **结构化分诊**：先将原始审稿意见（保密文件，不提交公开仓库）用 `PT review triage <reviews.txt> --out paper/triage.json` 解析为原子条目（`R1.1`, `R1.2`…），逐条填写分类（`misunderstanding` / `real_flaw` / `requested_experiment` / `clarification` / `disagreement`）、`severity`、`effort` 与 `topic`（标为 `misunderstanding` 时给出原文定位锚点 `evidence_anchor`，`--validate` 会检查），再运行 `PT review triage --validate paper/triage.json --matrix paper/rebuttal-triage.md` 校验并生成多人同提自动升级的 Must / Should / Brief 优先级矩阵。
2. **矩阵回应与三件套对账**：按 `Templates/rebuttal-matrix.md` 建 `paper/rebuttal-matrix.md`，回应每条实质性审稿意见前先运行 `python .claude/scripts/kb_search.py context '<审稿意见关键词>' --section rebuttal --vault .` 联合核查规格账本（是否已跑过对应稳健性）与库内文献依据，再把意见归为：改稿；需新分析（进 `Meta/review-queue.md`）；有证据地反驳。改稿、回复信与证据三者一致；交稿前运行 `PT triad check --clean <Clean稿> --tracked <修订稿.docx> --response <回复信>` 对账三件套。`.docx` 意见用 `pandoc <文件> -t gfm --wrap=none` 读；要在原件上改用 `officecli`，改前另存。
3. **漏改排查**（交稿前）：逐条对照矩阵，“已改稿”的要在修订稿 diff 里找到对应改动；同一改动联动查摘要、引言、结论、表注图注、脚注、附录和回复信里引用的页码与表号。回复信承诺了而稿里没有的、稿里改了而信里没交代的，都列出。`triad check` 只核对两稿一致与回复条目非空，不能代替这一步。合并意见、一信多问要拆开逐问核对。
- 项目内部 `analysis-log.md` 中对分析过程的记录供研究者内部调整；编辑或审稿人问到、或期刊政策要求说明时，在回复信或期刊指定位置如实说明。

## 4. 收尾与 Word
- 向研究者说明：改了什么、还剩什么、需要他决定什么。Word 深度改稿/定稿须实际落盘修改（**不接受仅提建议不改文档**），默认交付四件套：**修订模式终稿** + **清洁版终稿** + **修改说明** + **待作者确认事项**（仅列现有材料无法可靠解决的问题）；C4 由研究者决定采用版。
- **Word 优先，用修订模式**：稿子已有 Word 版时，改稿直接改 docx，并默认以修订（Track Changes，`w:ins`/`w:del`）留下每处改动，方便研究者逐条接受或拒绝；优先用 docx Skill 的修订流程，`officecli` 次之；保留原有批注、修订和版式；研究者说不要修订时直接改。作者已在 Word 里改过的原件，文字改动用中文期刊排版 Skill 的 `tracked_edit_docx.py`：`captions` 把表题图题的数据来源移入注并给注分点，`edit` 按 `EDITS` 文件改段（按 Panel 合并分点、括号改直述等，数字有增删即拒绝），`verify` 核对拒绝全部修订后与改前一致、数字/脚注/引文不变；改动写在 markdown 里时，先重新生成 docx，再用 `compare <作者原件> <新生成稿> -o <修订稿>` 把差异写成修订；改前先确认 Word 已关闭并 `cmp` 工作副本与备份，看到作者已接受修订或手改了文字，以当前文件为基础重算，不套用旧版本。改完运行 `paper_tools.py sync <稿.docx> <源稿.md>` 把正文改动同步回 markdown（按全部接受修订后的文字同步，删除的文字不计入；自动备份原稿；占位符按原值复位，Word 中新增的数字会提示核对；表格、公式、脚注、图和列表不自动同步，要回 md 手改）。没有 md 源稿时只改 Word。
- **导出**：`paper_tools.py build paper/final.md -o paper/final.docx` 一步完成渲染、星号、去注释、拆表格行和排版（本机有中文期刊排版 Skill 时自动用它，否则 pandoc），并自动 `lint`；Word 版式默认按指定排版 Skill（如 `cn-econ-docx-typeset`）的 A4 参数执行，**默认正文为五号字（10.5 pt），各级标题、图表及其注释、脚注与参考文献随正文五号字自适应缩放**（原生单行公式/行内斜线分式、独立公式居中且编号右对齐、三线表、图题置于图下、英文摘要独立成页、脚注一一对应），定稿前按 `references/integration.md` §2a 的验收清单在修订模式下通读核对。改稿相对基准稿再跑 `diff 基准稿 新稿`，核对表格、数字与参考文献；稿子已在 Word 里修改（含批注、修订）而只需修排版（脚注号上标、脚注对齐、三线表列宽与分页）时，用该 Skill 的修复脚本处理原件，不从 `.md` 重新导出。之后 `officecli validate`，再对 docx 跑 `format check`（查表注星号被吞）。目标文件被 Word 占用时换文件名并告知。匿名投稿稿首页（标题、摘要页）单倍行距，其余正文行距不变；pandoc 不改行距，导出后在 reference-doc 或用 officecli 只改首页段落，再 `officecli validate`。没有 Word 版时内容修改在 `.md` 里做再导出；参考文献保持作者—年份、不编号，期刊另有要求除外。
- **投稿前分三步，先事实后文字**：① 文献审计（`citation-auditor`）→ ② 审稿（`academic-reviewer`）→ ③ 语言（`/paper-polish`）。每步只管自己的事，上一步的问题处理完或列明后再进下一步；③ 若改动了事实、数字或引文，回到对应步骤复核。文献审计时：“接口没查成”先重查，不据此改引文；“查过没有”由研究者打开原文核对，不自动补全；工作论文再查一次是否已正式发表，查到只列候选，已写对的出处不换。
- **终检前**：`cite retraction`、`cite check --strict`、`results check`、`claim check --strict`、`questions`；起草 `paper/ai-disclosure.md`。

## 5. 提醒
核心协议的 3 条保护照常；待做的分析不写成已做；接受或拒绝审稿意见由研究者定。
