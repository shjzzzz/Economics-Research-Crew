# academic-writing-skills 审计 2026-12-22

- 范围：b2252a85 → v2.5.0 (c9ea3309)（新基线 c9ea3309），1 个 commit；读了 CHANGELOG、适配器文档、manuscript_check.py 的接入部分和 audit_analysis_report.py 的开头；没有逐行看该脚本余下部分、三份语言镜像与测试。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 空的或全部跳过的分析审计不算通过 | c9ea3309 ANALYSIS 检查 | ADAPT | 复现：规格账本有估计、稿件有手写统计量、结果登记簿为空时，S10–S12 的 results_linked 关卡零错误通过（警告不进关卡）。只在规格账本有估计时报错，理论与政策类项目不受影响 | paper_tools.stage_check | results_linked fails when estimates were run, the draft has numbers and the results ledger is empty; projects without estimates still pass |
| 读取 research-hub 的 analysis_audit.json、逐项接受警告、豁免参数 | c9ea3309 | REJECT | 依赖外部工具的产物；ERC 已有规格账本、结果登记簿与 results_reproduced | — | 不采用 |

- 未决：无
