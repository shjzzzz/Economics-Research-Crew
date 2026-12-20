---
paths:
  - "02-Areas/**"
  - "03-Literature/**"
  - "04-Theories/**"
  - "05-Methods/**"
  - "08-Research-Notes/**"
  - "MOC/**"
  - "Meta/**"
---

# 知识库维护路径提示（编辑 Tier 1 / Meta 笔记时生效）

- `Meta/purpose.md` 为空时可提醒研究者填写研究方向。
- Tier 1 笔记的 YAML frontmatter 含：`type`（`literature|theory|method|synthesis|query|research-project|dataset|analysis-plan|analysis-log`）、`sources`、`updated`、`verification`（`verified|unverified`）；文献卡加 `cite_key`（`wiki_lint.py` 据此检查）。
- 摄入或整理后通常更新 `Meta/index.md`（>200 行时改用 `kb_search.py orient/search`）、追加 `Meta/log.md`，矛盾记入 `Meta/review-queue.md`。
- 完成后可运行 `python .claude/scripts/wiki_lint.py lint --vault .` 与 `map`。
