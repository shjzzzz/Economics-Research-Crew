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

# 知识库维护路径规则（编辑 Tier 1 / Meta 笔记时生效）

- `Meta/purpose.md` 为空时提醒研究者，不得自定研究方向。
- Tier 1 笔记须含 YAML frontmatter：`type`（`literature|theory|method|synthesis|query|research-project|dataset|analysis-plan|analysis-log`）、`sources`、`updated`、`verification`（`verified|unverified`）；文献卡加 `cite_key`。
- 每次摄入或整理后更新 `Meta/index.md`（>200 行时改用 `kb_search.py orient/search`）、追加 `Meta/log.md`，矛盾记入 `Meta/review-queue.md`。
- 完成后运行 `python .claude/scripts/wiki_lint.py lint --vault .` 与 `map`。
