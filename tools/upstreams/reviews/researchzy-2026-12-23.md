# researchzy 审计 2026-12-23

- 范围：首次审计 2.5.0（基线 120eacd9）。读了 README 与 causal-inference、stats-review、reference-check、translate、citation-finder、paper-review、polish、rebuttal、survey、psychometrics、text-as-data、qualitative、find-journal 的 SKILL.md（多数为主要部分）及 did.md；没细读脚本与其他参考文件，没有运行其任何脚本。
- 许可：Apache-2.0；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 文本标注：手册、盲标、冻结、误标校正 | text-as-data | ADAPT | ERC 没有对应流程；补上保密、额度与预测信息泄漏 | text-as-data/SKILL.md | routing: text labelling, translation and quote checking reach their skills without a slash command |
| 中英译稿的不变量核对 | translate | ADAPT | 原只核对润色前后；不做分段占位符替换，改为整篇比对并换算万、亿 | paper_tools.translation_findings | translate check folds scale words and reports a changed number, a lost negation and a lost citation |
| 引文附逐字摘录并由脚本查找 | reference-check、citation-finder | ADAPT | 原引文核查只有人工判断；不接它的检索服务 | paper_tools.evidence_findings | cite evidence finds a real quote across line breaks and reports a missing quote and an uncovered sentence |
| 诊断不过则改主结论 | causal-inference | ADAPT | 弱工具与少聚类已有，补成一张表；允许研究者说明理由后例外 | causal-inference-audit/SKILL.md §3 | 无：写作判断，不能机检 |
| 问卷、量表、访谈 | survey、psychometrics、qualitative | INSPIRE | 自有问卷或访谈时再做 | — | 暂不实现 |
| 审稿、返修、润色、结果登记、选题 | paper-review、rebuttal、polish、statistics、ideas | REJECT | ERC 已有 | — | 已有 |
| 依赖账号的检索与选刊；6 个医学 Skill | researchzy、clinical | REJECT | 需外部账号；领域不符 | — | 不适用 |

- 未决：是否需要问卷、量表与访谈流程。
