# opendockit 审计 2026-12-20

- 范围：首次审计 → v0.4.4（`3fe79c62`）；看了 README、docs/limitations.md（部分）、cli.py（部分）、pyproject.toml，未审全部源码；另用 PyPI opendockit==0.4.4 在本机实测命令行输出。
- 许可：MIT；可选外部命令行，独立进程调用，不分发其代码。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 内容识别与多格式转换引擎（PDF/Word/PPT/HWP/ODF/RTF/EPUB/旧版 Office 转带页码文本，默认离线） | README、cli.py | ADOPT | 标准库读不了 HWP、旧版 Office，PDF 只能靠可选 pypdf；独立子进程调用，没装时行为不变 | `wiki_lint.py inspect`、`ingest-source/SKILL.md` | `wiki_lint inspect auto-calls the OpenDocKit engine for documents, passes warnings through and keeps .xlsx on the stdlib parser`、`wiki_lint inspect reports a failed OpenDocKit engine visibly and falls back to the built-in parser`、`wiki_lint inspect without the engine returns unsupported with the install command for new formats` |
| 转换告警原样透传（部分页按纯文本读等） | docs/limitations.md | ADAPT | 告警影响数字可信度，须让研究者看见；`.xls/.ods` 为显示值另在 note 中写明 | `wiki_lint.py inspect` | `wiki_lint inspect auto-calls the OpenDocKit engine for documents, passes warnings through and keeps .xlsx on the stdlib parser` |
| 分页锚点与分页文本 | cli.py（JSON 的 sections） | ADAPT | 用每页字符数拦截含空白页的扫描版 PDF；全文经 `--out` 写文件，不灌进对话 | `wiki_lint.py inspect --out` | `wiki_lint inspect judges an engine PDF with blank pages as scanned_pdf (exit 2)`、`wiki_lint inspect --out writes the full text to a file and refuses the source file and _sources` |
| 视觉模型描述与 `--refine-*` | README | REJECT | 付费且上传文件，违反离线与保密默认；ERC 从不传这些参数 | — | 不采用 |
| MCP server 与 Claude 插件 | README | REJECT | 与 inspect 入口重复，且占上下文 | — | 不采用 |
| `heic` 可选依赖 | pyproject.toml | REJECT | copyleft 许可 | — | 不采用 |
| LangChain 等框架集成 | README | REJECT | ERC 不依赖这些框架 | — | 不采用 |
| 提示词里出现文档文件名时提示走 inspect | 无（ERC 自有） | ADAPT | 让自动调用不依赖研究者记得命令；无 hook 的平台由核心协议第 3 节兜底 | `routing_hint.py`、`ECONOMICS-RESEARCH.md` | `routing_hint adds a [document] line for document file names and stays silent for a bare PDF word` |

- 未决：无
