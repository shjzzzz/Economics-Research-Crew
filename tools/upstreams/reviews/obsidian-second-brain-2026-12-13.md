# obsidian-second-brain 审计 2026-12-13

- 范围：v0.21.0 (5df352de) → v0.22.0 (34277225)，44 个 commit（2026-12-07 至 2026-12-11），多为合并、多语言触发词与文档。按 changelog 开头与 commit 标题判断，未逐文件读 diff。
- 只借设计模式，原生重写。

| 设计 | 结论 | 理由 | ERC 落点 |
|---|---|---|---|
| 通过 shell 写笔记（heredoc、重定向、tee、cp、mv、sed -i）时也提醒走校验，只提醒不拦截，每会话有上限 | INSPIRE（暂缓） | ERC 的 `validate_frontmatter` 只看文件工具；可复用 `protect_raw` 的命令解析，但要新增 hook 匹配项，等出现 frontmatter 漂移问题再做 | — |
| 写笔记时合并开头重复的 frontmatter，校验器报告第二个 frontmatter 块 | INSPIRE | 可作为 `wiki_lint` 的廉价规则，未确认 ERC 是否已有 | 待查 |
| 状态值枚举校验（默认关闭） | REJECT | ERC 状态值已由模板与 `wiki_lint` 约束 | — |
| 日志拆分时保留标题行上的条目 | REJECT | ERC 的 `Meta/log.md` 不按日拆分 | — |
| Windows 后台进程用 CREATE_NO_WINDOW | REJECT（记下） | ERC 当前没有后台 Popen；将来写后台进程时照此 | — |
| 其他宿主的 hook 安装器、俄语触发词、Undo 命令 | REJECT | 超出范围 | — |
