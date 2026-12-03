# research-superpowers 审计 2026-12-03

- 范围：v0.49.0（66e8e896）→ v0.50.1（c3cd55e8）（2 个 release、4 条提交）。看了 6631e987、e66c3a60 的完整提交说明与改动文件清单（scripts/check-quotes.py、skills/ingest-source、wiki-lint、drafting-manuscript、agents/source-ingester、drafter、tests/test_check_quotes.py）；没有读 check-quotes.py 的代码（只借思路）。
- 许可：MIT；只借设计模式，原生重写

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 来源页上的逐字引文与 PDF 原文逐字比对（ok / altered / gap / not-found，页码错位另报；连字符、连字、分栏等排版差异不算，丢否定词、改数字一律算），只有核对过的引文才进入正文 | 6631e987、e66c3a60 scripts/check-quotes.py、skills/ingest-source | INSPIRE | 功能价值高，与 ERC 的 polish check（数字、否定词不变）和三层定位锚同一思路；但需要 PDF 文本层提取（ERC 只有可选 pypdf），并要改 ingest-source 与终检流程，属于单独的设计任务 | 候选：payload/.claude/skills/ingest-source/SKILL.md、payload/.claude/scripts/paper_tools.py | 无，尚未实现（写入清单 candidate_patterns: verbatim-quote-check） |
| release 版本号、CHANGELOG、CI 同步脚本 | dfd155a0、c3cd55e8 | REJECT | 上游自身的发布流程，与 ERC 无关 | 无 | 不采用，无 |

- 未决：是否立项实现 verbatim-quote-check（需研究者决定：引文核对要不要作为终检必过项）。
