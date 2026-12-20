---
paths:
  - "01-Research-Projects/*/paper/*.md"
---

# 论文写作路径提示（编辑稿件时生效）

- **引文与数字**：登记模式使用 `Meta/citation-map.json` 中已登记的 `[@key]` 与结果登记簿中的 `{{res:id}}`；不编造、不删减作者—年份引文。
- **排版**：中文正文用弯引号“”（直引号转 Word 会变成两个右引号）；“减少-100元”式双重负号与星号显著性通常也要避开。
- **引言与表图参考**：引言可参考 QJE 八段落设计；结果先说结论再展开；图可用模板风格（`Templates/plot-style/`）；回归表常按纵向因变量排布（因变量/模型按列，解释变量与控制项按行）。
- **逐段修改**：按段落明确论点与起承转合；改前会自动备份到 `paper/versions/`。
- **防上下文膨胀**：长稿不必整篇灌入主会话；局部改稿可用 `paper_tools.py envelope --section <节>`，长节可派 `paper-writer-agent` 隔离写作；写完一节可运行 `paper_tools.py handoff <稿件> --section <本节> --next <下节> --write` 并带焦点执行 `/compact`（或新开会话只读 `paper/HANDOFF.md`）。
