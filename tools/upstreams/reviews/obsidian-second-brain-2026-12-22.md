# obsidian-second-brain 审计 2026-12-22

- 范围：部分审阅，只看与自适应安装有关的 6 个 commit 的说明（均在 v0.23.0 发布之后），没读 diff；ae54a920 之后的其余 commit 与 v0.23.0 发布说明没看，**基线不前移**。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 设置了 CLAUDE_CONFIG_DIR 时以它为配置目录 | 6c224053 | ADAPT | 不处理就会查错目录、误报或漏报已装工具；改动只有几行。ERC 只装进研究库，安装器本身不涉及 | `payload/.claude/hooks/routing_hint.py` | routing_hint reads MCP and plugin names from CLAUDE_CONFIG_DIR when it is set |
| 按脚本名匹配已注册的 hook | 768d6f97 | REJECT | `merge_hooks.py` 已按脚本名去重 | — | 已有 |
| hook 命令路径加引号；只在已安装处更新；不注册不存在的 hook 文件 | 4d14d810、3a1973ab、0de20135 | REJECT | 已有同等做法：命令含引号，`update-all` 只处理含 `.erc-installed.json` 的目录，`erc_cli.py test` 检查 hook 文件是否存在 | — | 已有 |
| 拒绝相对路径的 CLAUDE_CONFIG_DIR | 1719fed0 | REJECT | ERC 不向该目录安装，读不到时只是不提示 | — | 不采用 |

- 未决：无
