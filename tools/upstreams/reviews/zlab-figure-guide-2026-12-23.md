# zlab-figure-guide 审计 2026-12-23

- 范围：首次审计，基线 fe165c7f（main）。通读 README_CN.md 与 README.md 的后半部分；没看示例图与生成脚本，没有运行其脚本。
- 许可：CC-BY-4.0；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 图内字号、整齐刻度、横向略宽、避免红绿、矢量导出 | 字体、Plot、工具与导出 | ADAPT | 原只要求标签清晰、黑白可辨 | results-tables-figures.md §4 | paper-draft references carry the pre-submission consistency check and figure readability and placement guidance |
| 关键图占整行、一行一件事、靠近首次提及、示意图只画核心 | 布局、示意图 | ADAPT | 原没有版面位置要求 | results-tables-figures.md §4 | paper-draft references carry the pre-submission consistency check and figure readability and placement guidance |
| 表格去竖线、标题说清内容 | 表格、Caption | REJECT | ERC 已有三线表与自足标题 | — | 已有 |
| 统一 Arial、表题放下方、加粗最好结果 | 字体、Caption、表格 | REJECT | 与中文期刊字体、表题在上及回归表惯例冲突 | — | 不适用 |

- 未决：无。
