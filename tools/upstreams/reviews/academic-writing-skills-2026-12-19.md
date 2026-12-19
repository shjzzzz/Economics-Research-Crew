# academic-writing-skills 审计 2026-12-19

- 范围：v2.1.2 (95f3295a) → v2.3.0 之后的 main (b2252a85)（新基线 b2252a85），7 个非合并 commit；读了 audit_reader_flow.py、independent-reader-review.md、audit_figure_style.py 的 PDF 检查和图表规范的 diff；没有逐行看三份语言镜像与示例图。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 连续单句段提示：请人判断哪些分段把主张与证据拆开 | 10ff5b84 audit_reader_flow.py FLOW001 | ADAPT | 改稿中常见的碎段，机器可定位、判断留给人；按中文句号、表注、标题边界重新实现 | payload/.claude/scripts/paper_tools.py（fragment_runs，并入 polish scan）；paper-polish §3 | polish scan reports a run of one-sentence paragraphs but not across headings or notes |
| 出版图 PDF 查 Type 3 字体 | c1118e59 FIG010 | ADAPT | 期刊常退回，肉眼难发现；样式文件已设 fonttype 42，但检查不到绕过样式导出的图。上游依赖 PyMuPDF，这里用标准库解包对象流 | payload/.claude/scripts/paper_tools.py（pdf_type3，并入 layout check） | layout check flags Type 3 fonts in PDF figures, object streams included |
| 其余 6 种英文行文线索（步骤倒序、成对叙述被打断等） | FLOW002–007 | REJECT | 靠英文句式匹配，对中文稿无效 | — | 不采用 |
| 自读、核科学主张、独立阅读分开记录，文件变了旧记录作废 | reader_review records | REJECT | refine record 按版本快照留底，academic-review 已要求声明独立性 | — | 已有 |
| 开放式 L 轴绘图模板、(a)/(b) 分图标签默认值、柱顶数字检查 | 3a6e40af、c1118e59 | REJECT | 研究者已指定 Templates/plot-style 三件套，不再引入第二套样式 | — | 不采用 |

- 未决：无
