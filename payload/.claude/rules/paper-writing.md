---
paths:
  - "01-Research-Projects/*/paper/*.md"
---

# 论文写作路径规则（编辑稿件时生效）

- **引文与数字底线**：仅使用 `Meta/citation-map.json` 中已登记的 `[@key]` 与结果登记簿中的 `{{res:id}}`，不编造、不删减作者—年份引文。
- **正面推进逻辑**：严禁出现“本文的局限/不足”“尽管本文未能”等防御性表达，严禁交代“事后补充/事后设定/预先登记/偏离分析计划”。
- **排版卫生**：中文正文使用弯引号“”，不写直引号 `"`；不写“减少-100元”式双重负号；正文不写星号显著性。
- **逐段修改**：按段落明确论点与起承转合，不整节一把重写；改前注意保留 `paper/versions/` 快照。
- **防上下文膨胀（单节推进 + 换节瘦身）**：不把整篇万字长稿灌入主会话；局部改稿用 `paper_tools.py envelope --section <节>`，长节派 `paper-writer-agent` 隔离写作；每写完 1 节运行 `paper_tools.py handoff <稿件> --section <本节> --next <下节> --write` 并带焦点执行 `/compact`（或新开会话只读 `paper/HANDOFF.md`）。
