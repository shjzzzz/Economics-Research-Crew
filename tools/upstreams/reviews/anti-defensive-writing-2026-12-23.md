# anti-defensive-writing 审计 2026-12-23

- 范围：首次审计，基线 f516147d（main）。通读 README.zh-CN.md、SKILL.md 与 methods-and-contributions 案例；未运行其安装脚本。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 先判断句子作用，再删、改或留 | SKILL 修改流程 | ADAPT | 原来只说少写防御性句子，没有区分方法 | top-journal-writing.md §4、paper-polish §3 | paper-draft and paper-polish sort defensive sentences by function before cutting; rebuttal template answers first |
| 利弊并写、缺检验指出受影响的主张、疑问不都写成局限 | SKILL 扩充规则 | ADAPT | 与“不利结果照写”一致 | top-journal-writing.md §4 | paper-draft and paper-polish sort defensive sentences by function before cutting; rebuttal template answers first |
| 答复审稿不承认未证实的缺陷 | README 模板 3 | ADAPT | 补上“已证实的问题不回避” | rebuttal-matrix.md | paper-draft and paper-polish sort defensive sentences by function before cutting; rebuttal template answers first |
| 自贬、免责、层叠限定的检查清单 | SKILL 检查清单 | ADAPT | 做成只提示的扫描；不恢复 ca0f671 删去的“禁止写局限”规则 | ai-tells.json | polish scan flags self-deprecation, disclaimers and stacked hedges but not a specific limitation |
| 摘要不堆局限、结论限定一次写清 | SKILL 保留必要的限定 | REJECT | §4 已有更细的分工表 | — | 已有 |
| 部分改写示例 | README 对比矩阵、SKILL 示例 | REJECT | 如把“或许可能提示”改成“产生显著影响”、补入“最相关的差异”，结论变强而无依据 | — | 不适用 |
| 实验室 SOP 与技术动词 | SKILL 技术写作 | REJECT | 与经管社论文无关 | — | 不适用 |
| 独立安装成新 Skill | README 安装 | REJECT | 与 paper-polish 重复 | — | 不适用 |

- 未决：无。
