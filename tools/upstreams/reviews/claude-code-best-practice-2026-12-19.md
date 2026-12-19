# claude-code-best-practice 审计 2026-12-19

- 范围：main (cee187ab) → main (33d3e28d)（新基线 33d3e286），24 个 commit；看了命令表与 CONCEPTS 变更记录的 diff。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 命令表、徽章、星标数更新到 Claude Code 2.1.353 | dbe97620 等 | REJECT | 只是文档核对记录，没有影响 hooks、Skill 或 Agent 配置的新做法 | — | 不采用 |
| 执行危险命令前拦截，覆盖实际使用的每个 shell 工具 | 中文介绍文（X @Jackmudr，2026-12-19）与官方 permissions 文档 | ADAPT | 禁止规则原来只写 Bash(...)，管不到 Windows 主用的 PowerShell 工具；强制推送规则也匹配不到标志在前的写法 | settings.hooks.json、protect_raw.py | git and gh deny rules cover both the Bash and the PowerShell tool, force flag first or last；protect_raw denies a force push behind git -C / -c options in PowerShell, not a plain push |
| 分层规则、按路径加载、子代理隔离与工具权限、压缩前存档、Skill 固化流程 | 同上 | REJECT | ERC 均已有 | — | 已有 |
| Auto Mode、全屏界面、Ultrareview、Channels、Devcontainer、Plugin 打包 | 同上 | REJECT | 属个人偏好或实验功能；安装器已负责跨平台分发，再加 Plugin 会有两套来源 | — | 不采用 |

- 未决：无
