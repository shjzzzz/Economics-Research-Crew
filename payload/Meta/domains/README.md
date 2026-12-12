---
type: domain-index
---

# 领域文件

每个数据领域一个文件，不超过一页，只写原本要反复向 AI 解释的内容。新增时复制 `tax-enterprise-data.md` 改名。

frontmatter：`owner`（负责人）、`checked`（最近核对日期 YYYY-MM-DD）、`covers`（本文件描述的数据和脚本，相对库根的路径）。
`wiki_lint.py lint` 发现 `covers` 里的文件比 `checked` 新或不存在时给出警告；核对并改好文件后更新 `checked`。
