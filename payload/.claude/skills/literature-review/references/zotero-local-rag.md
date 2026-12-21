# Zotero 本地只读检索与 ERC RAG/Wiki 桥接指南（按需参考）

> 兼容本机 Zotero Local API（`http://localhost:23119/api/`）与 ERC 本地 RAG/Wiki（`02-Literature/` + `Meta/citation-map.json` + `kb_search.py` + `wiki_lint.py`）。**默认严格只读**，不修改或删除原有 Zotero 文献、附件与笔记；未经研究者许可不向第三方传输完整文献库。

## 1. 两层本地 RAG 分工
1. **Zotero 本地库（只读外部源）**：用本机 `zotero` Skill（`~/.claude/skills/zotero/scripts/zotero_api.py`）按中英双语关键词、集合、标签、摘要与相似论文快速检索与初筛。
2. **ERC Wiki / RAG（项目知识库与引文正本）**：经筛选确认的文献导入 `Meta/citation-map.json` 与 `02-Literature/`，由 `kb_search.py` 纳入项目级本地 RAG 检索与论文引文核验。

## 2. 标准只读检索与深度阅读流程
1. **检索与初筛**（零写入，优先长卡片扫读）：
   - `python ~/.claude/skills/zotero/scripts/zotero_api.py search "关键词" -n 10 --long`（默认启用中英双语扩展，含经济学/财政税收词表）
   - 仅搜摘要：`abstract-search "关键词" -n 10 --long`
   - 浏览集合/最近条目：`collections --tree`、`collection-items <KEY> -n 20 --long`、`recent -n 10 --long`
   - 相似论文：先本地 `similar <KEY> -n 5 --long`，需外网补充再 `web-similar <KEY> -n 5`（OpenAlex）
2. **按顺序建立上下文**（不盲目整篇读 PDF）：
   - `overview <KEY>` → `abstract <KEY>` → `notes <KEY>`（优先读取已有人工读书笔记）→ `attachments <KEY>` → `pdf <KEY>`
3. **长 PDF 防上下文爆炸**：
   - 拿到本地 PDF 路径后，先用 ERC 离线解析器落盘再分段读：
     `python .claude/scripts/wiki_lint.py inspect "<PDF路径>" --extract --out "_erc-tmp/<名>.md"`
   - 无法访问正文或仅能读到摘要时，**必须显式标明“仅摘要/未获 PDF 全文”**，绝不编造方法与结论。

## 3. 桥接入 ERC Wiki 与 RAG（入库）
确认纳入研究的 Zotero 条目，走 ERC 确定性管线入库（单向拉取，不改 Zotero 原库）：
1. 预览：`python .claude/scripts/paper_tools.py cite zotero --item <KEY> --notes --dry-run`
2. 正式拉取并复制 PDF 到 `02-Literature/_sources/`：`python .claude/scripts/paper_tools.py cite zotero --item <KEY> --notes --attach`
3. 入库后条目状态默认 `unverified`（中文为 `manual`），自动生成 `02-Literature/` 文献卡并登记 `Meta/index.md`；随后可按 `/ingest-source` 补全 focus 视角与 `[[双链]]`，并由 `kb_search.py search/context` 纳入本地 RAG 检索。
4. **写回 Zotero 须先询问**：仅在研究者明确授权时使用 `paper_tools.py cite zotero-note <KEY> --user <ID>` 预览后加 `--yes` 写回新子笔记。

## 4. 本地 API 连通性排障（Windows 注意事项）
- Zotero Desktop 必须处于运行状态，且在 **编辑 → 设置 → 高级 → 允许本机其他应用程序与 Zotero 通信（Allow other applications on this computer to communicate with Zotero）** 中勾选开启本地 API（默认端口 `23119`）。
- 若 Windows 开启了系统代理，请求 `localhost:23119` 可能被代理拦截返回 `HTTP 503`；脚本已对 `localhost`/`127.0.0.1` 自动绕过代理（`ProxyHandler({})`）。
