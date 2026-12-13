---
type: domain-index
---

# 领域文件

每个领域一个文件，不超过一页，只写原本要反复向 AI 解释的内容：该信任哪些来源、来源冲突时以谁为准、“上个月”“最新”一类说法指什么、该避免哪些错误。智能体每项相关任务开工前先读。

**放在它描述的内容旁边**：描述某个数据集或项目的，写成该目录下的 `DOMAIN.md`（如共用数据 `06-Data/processed/_shared/<数据>/DOMAIN.md`、项目 `01-Research-Projects/<项目>/DOMAIN.md`），不写 `covers` 时默认覆盖所在目录（不含 `paper/` 和 `versions/`，改稿不触发漂移提醒）；跨数据、跨项目的放在本目录。新增时复制 `tax-enterprise-data.md`（数据）或 `manuscript.md`（论文写作）改名。

frontmatter：`owner`（负责人）、`checked`（最近核对日期 YYYY-MM-DD）、`covers`（本文件描述的数据和脚本，相对库根的路径）。
`wiki_lint.py lint` 发现 `covers` 里的文件比 `checked` 新或不存在时给出警告；核对并改好文件后更新 `checked`。
