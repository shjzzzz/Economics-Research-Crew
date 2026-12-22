# zlab-writing-guide 审计 2026-12-23

- 范围：首次审计，基线 a5977531（main）。通读 README.md 与 README_CN.md（内容一致）。
- 许可：CC-BY-4.0；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 少造新词、缩写首次写全称 | G.1、L.9 | ADAPT | 原只要求术语统一 | top-journal-writing.md §1 | paper-draft references carry the pre-submission consistency check and figure readability and placement guidance |
| 附录引用与数字同步、投稿系统摘要与终稿一致、清批注 | AP.4、SUB.2、SUB.3 | ADAPT | 原没有集中的投稿前核对条目 | top-journal-writing.md §6 之后 | paper-draft references carry the pre-submission consistency check and figure readability and placement guidance |
| 有冲突的故事、不夸大、一段一个要点、结论超越摘要、无引文不说“普遍认为” | G.3、G.5、S.1、S.10、L.5 | REJECT | ERC 已有（引言张力、措辞强度、首句骨架、结论写法、ai-tells） | — | 已有 |
| 文献综述放到结论前、2—4 段 | S.8、S.9 | REJECT | 与中文经管社期刊常用结构不符 | — | 不适用 |
| 不让模型直接改文字 | LLM.1 | REJECT | 研究者要求直接改；润色已有只诊断模式且不覆盖原稿 | — | 不适用 |
| 占满页数、LaTeX 排版、bib 只留会议缩写、传播渠道 | LA、C.6、SUB.1、D | REJECT | 机器学习会议专用；删卷期页码与 ERC 引文准确要求冲突 | — | 不适用 |

- 未决：无。
