# obsidian-second-brain 审计 2026-12-09

- 范围：v0.20.0 (8c74eaeb) → v0.21.0 (5df352de)，37 个 commit。看了 release 说明、简报列出的高相关 commit 的说明与改动文件清单；只为理解设计读了必要的 patch 片段，没有读全部代码。
- 许可：MIT；只借设计模式，原生重写，没有拷代码或提示词。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 可选本地检索日志 + 日志转草拟评测用例 | 072e177b | ADAPT | 把真实提问变成评测候选，成本低；只记路径与命中数，默认关闭；草稿一律 needs_review | kb_search.py log_search、eval-draft | search log is off by default and records query, hit count and top paths when ERC_SEARCH_LOG=1；eval-draft turns the search log into needs_review cases, zero-hit queries as traps |
| 检索评测加 NDCG 与按题型分组 | f0d8e22c | ADAPT | 只取指标设计（NDCG、分类汇总）；不引入 LongMemEval 数据集与脚本 | kb_search.py evaluate | eval reports ndcg and per-category recall |
| 来源比页面新则提醒复核 | b5c2a39f | ADAPT | 只取过期报告思路：页面 updated 早于其来源页，则出 source-drift 警告，只报告不改文件；不做代码导览 | wiki_lint.py lint | source page updated after the citing page gets one source-drift warning |
| 钩子读取放不下时说明漏掉了什么 | 4255f8e0 | ADAPT | ERC 没有教训 ID 与游标；取其中"截断要说清漏掉什么"：记忆块改按整行截断并点名文件 | hooks/session_context.py | session_context truncation cuts on a line boundary and names the omitted memory file |
| 会话开始联网查新版本 | 5726d2ba | REJECT | 违反 session_context 零网络、零子进程约定；升级由安装器管 | — | — |
| 空闲自动保存、聊天原文归档 | v0.21.0 | REJECT | autonomous_and_scheduled；原文归档有隐私风险，与 handoff 和 run-ledger 重复 | — | — |
| 已决教训归档与稳定 ID | 02ae99c5 | INSPIRE | ERC 的 lessons.md 无 ID、由 AI 追加、人工压缩，ID 复用问题不存在 | — | — |
| 按 frontmatter 过滤、最短链接路径、git 快照回滚、vault-first 搜索钩子 | dedbf917 | INSPIRE | kb_search 已有 type/year/cite-key 过滤与 expand-links；ERC 已有 _erc-backups 与 paper/versions；钩子需会话状态且无证据表明 agent 误 grep | — | — |
| 笔记写入前清洗禁用替代标点 | e6b49b54、a52b0a04 | REJECT | 上游英文 ASCII 规则；ERC 是中文排版，且自动改写与只报告原则冲突 | — | — |
| 非研究检索源与集成（Parallel、Perplexity、Tapline、NotebookLM） | 268cca5d、42cbb64d、e96e9d32、5c98d1bf | REJECT | 需要 key 或非研究集成 | — | — |

- 未决：vault-first 搜索钩子、git 回滚快照留待有证据再评。
