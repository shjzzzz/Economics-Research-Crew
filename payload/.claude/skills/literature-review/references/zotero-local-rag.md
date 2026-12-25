# Zotero 本地只读检索与 ERC RAG/Wiki 桥接指南（按需参考）

> 兼容本机 Zotero Local API（`http://localhost:23119/api/`）与 ERC 本地 RAG/Wiki（`02-Literature/` + `Meta/citation-map.json` + `kb_search.py` + `wiki_lint.py`）。**默认严格只读**，不修改或删除原有 Zotero 文献、附件与笔记；未经研究者许可不向第三方传输完整文献库。

## 1. 两层本地 RAG 分工
1. **Zotero 本地库（只读外部源）**：用 `zotero-cli`（第 2 节）检索与初筛；没装时用 `paper_tools.py cite zotero --query "关键词" --list`。
2. **ERC Wiki / RAG（项目知识库与引文正本）**：经筛选确认的文献导入 `Meta/citation-map.json` 与 `02-Literature/`，由 `kb_search.py` 纳入项目级本地 RAG 检索与论文引文核验。

## 2. 只读检索与深度阅读（`zotero-cli`，[54yyyu/zotero-mcp](https://github.com/54yyyu/zotero-mcp)）
ERC 不安装它，已装才用。
- 先确认可用：`zotero-cli --json get recent --limit 1` 返回 `"ok": true`。报 `No such command` 说明命中了同名的其他程序，改用完整路径（uv 安装的默认在 `~/.local/bin/`）。
- 检索：`zotero-cli --json search "关键词" -n 10`（中英文各查一次）、`zotero-cli --json get metadata <KEY>`、`zotero-cli --json notes list --item-key <KEY>`（优先读已有人工笔记）。
- 长 PDF 按页读，不整篇灌入：`zotero-cli --json outline <KEY>`、`zotero-cli --json read <KEY> --find "词"`、`zotero-cli --json read <KEY> --start-page 3 --end-page 8`；公式和表格的文本提取不可靠，须看页面图像或原文。
- 没装时：`paper_tools.py cite zotero --query "关键词" --list` 检索；PDF 用 `wiki_lint.py inspect "<PDF路径>" --extract --out "_erc-tmp/<名>.md"` 落盘后分段读。
- 无法访问正文或仅能读到摘要时，**必须显式标明“仅摘要/未获 PDF 全文”**，绝不编造方法与结论。
- **默认只读**：`add`/`edit`/`attach`/`delete`/`batch`、批注与笔记的增删改、`duplicates merge`、`db update` 和 `zotero-mcp authorize-local` 须研究者同意（研究库内由 `orchestrator_guard.py` 弹窗）。
- 读到的条目仍走第 3 节入库并核验，CLI 输出不直接当作已核实引文。

## 3. 桥接入 ERC Wiki 与 RAG（入库）
确认纳入研究的 Zotero 条目，走 ERC 确定性管线入库（单向拉取，不改 Zotero 原库）：
1. 预览：`python .claude/scripts/paper_tools.py cite zotero --item <KEY> --notes --dry-run`
2. 正式拉取并复制 PDF 到 `02-Literature/_sources/`：`python .claude/scripts/paper_tools.py cite zotero --item <KEY> --notes --attach`
3. 入库后条目状态默认 `unverified`（中文为 `manual`），自动生成 `02-Literature/` 文献卡并登记 `Meta/index.md`；随后可按 `/ingest-source` 补全 focus 视角与 `[[双链]]`，并由 `kb_search.py search/context` 纳入本地 RAG 检索。
4. **写回 Zotero 须先询问**：仅在研究者明确授权时使用 `paper_tools.py cite zotero-note <KEY> --user <ID>` 预览后加 `--yes` 写回新子笔记。

## 4. 本地 API 连通性排障（Windows 注意事项）
- Zotero Desktop 必须处于运行状态，且在 **编辑 → 设置 → 高级 → 允许本机其他应用程序与 Zotero 通信（Allow other applications on this computer to communicate with Zotero）** 中勾选开启本地 API（默认端口 `23119`）。
- 若 Windows 开启了系统代理，请求 `localhost:23119` 可能被代理拦截返回 `HTTP 503`；手动用 curl 测试时加 `--noproxy '*'`。
