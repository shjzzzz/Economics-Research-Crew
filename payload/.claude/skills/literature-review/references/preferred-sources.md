# 文献优先检索源与 arXiv / 顶刊分层检索协议（按需参考）

> 适用于 S2/S9 文献调研、前沿追踪与引文核查。始终坚持**先本地、后外部**，严格区分**预印本（arXiv 等，未经同行评审）**与**正式同行评审发表成果（ScienceDirect、CNKI 等）**。

## 来源取舍（默认）
- **优先**：经济学重要期刊（中文如《经济研究》《管理世界》《经济学（季刊）》《中国工业经济》《数量经济技术经济研究》《金融研究》《财政研究》，英文为综合顶刊与相应领域顶刊），其次是有影响的工作论文（NBER、CEPR、IZA、SSRN、arXiv 等，标明未同行评审，有正式发表版就用正式版）。
- **时间**：默认近五年（按检索当年往前推）。经典和高被引文献不受此限，列出时说明纳入理由（开创性方法、高被引或直接前身）。研究者指定时间范围时以指定为准。
- **不要**：硕士、博士学位论文不进检索结果、候选清单和引文。研究者点名要某篇时例外。

## Zotero 自动调用
查找、精读、下载或登记文献时自动用 `zotero-cli`，不必研究者点名（命令见 `zotero-local-rag.md`）：
1. 检索前先在库里查重；库里已有全文的直接读，不重复下载。
2. 读题录、笔记和全文是只读操作，直接做。
3. 新下载的重要文献列出清单，问过研究者后才写入 Zotero（如 `zotero-cli add doi <DOI>`）；本机写入还需先做一次授权。
4. Zotero 没开或命令不可用时说明一句，改用本地库继续。

## 1. 检索优先级（默认顺序）
1. **本地知识库与文献库（Tier 0）**：先查 ERC 本地 Wiki（`python .claude/scripts/kb_search.py search/orient`）与本机 Zotero 只读 API（见 `zotero-local-rag.md`），避免重复检索与重复建卡。
2. **arXiv（前沿预印本与开放获取首选入口）**：`https://arxiv.org/`，免费全文与官方程序化 Atom API（`https://export.arxiv.org/api/query`），适合第一时间追踪 AI for Economics、计算经济学、机器学习因果推断、行为经济学与多智能体机制设计前沿。
3. **Google Scholar（谷歌学术）**：全学科广度发现、高引经典溯源与向前/向后引文追踪（Cited by）。
4. **ScienceDirect（国际顶刊正式版）**：`https://www.sciencedirect.com/`，覆盖 Elsevier 经济学/公共财政/计量核心期刊（如 *Journal of Public Economics*、*Journal of Econometrics*、*Journal of Financial Economics*、*Journal of Development Economics*、*Finance Research Letters* 等）。
5. **CNKI（中国知网，中文顶刊正式版）**：覆盖《经济研究》《管理世界》《经济学（季刊）》《数量经济技术经济研究》《金融研究》《中国工业经济》《财政研究》等中文核心期刊。

## 2. arXiv 经济学与 AI 交叉重点分类
| 分类代码 | 领域 | 典型研究主题 |
|---|---|---|
| `econ.GN` | 通用经济学（General Economics） | 公共财政、税收政策、行为与实验经济学、政策评估 |
| `econ.EM` | 计量经济学（Econometrics） | 因果推断、DID/IV/RDD、机器学习因果估计（DML/因果森林） |
| `econ.TH` | 理论经济学（Theoretical Economics） | 机制设计、博弈论、信息与注意力约束 |
| `q-fin.EC` | 金融经济学（Economics of Finance） | 宏观金融、地方债、资产定价、公司金融 |
| `cs.AI` / `cs.LG` / `stat.ML` | 人工智能 / 机器学习 / 统计学习 | AI for Economics、大模型多智能体经济仿真、因果表征学习 |
| `math.OC` | 最优化与控制（Optimization & Control） | 动态规划、最优税制与机制计算 |

### arXiv 官方 API 只读查询（纯 Python 标准库，礼貌节流 ≥ 3 秒）
```python
import urllib.parse, urllib.request, xml.etree.ElementTree as ET

q = "(cat:econ.GN OR cat:econ.EM OR cat:cs.AI) AND all:tax compliance"
url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({
    "search_query": q, "start": 0, "max_results": 10,
    "sortBy": "submittedDate", "sortOrder": "descending",
})
req = urllib.request.Request(url, headers={"User-Agent": "ERC-Research-Client/1.0"})
root = ET.fromstring(urllib.request.urlopen(req, timeout=15).read())
ns = {"a": "http://www.w3.org/2005/Atom"}
for e in root.findall("a:entry", ns):
    print(e.findtext("a:published", "", ns)[:10], "|", e.findtext("a:id", "", ns), "|", e.findtext("a:title", "", ns).strip())
```

### arXiv 使用底线
- **非同行评审提醒**：arXiv 经平台审核与分类，但**不等于经过同行评审**，不得直接当作正式发表期刊论文引用；入库时在文献卡与 `citation-map.json` 显式标明预印本/未同行评审，并在写稿前通过 ScienceDirect / Google Scholar / Crossref 核查是否已有正式期刊发表版本。
- **PDF 落地与分段读**：下载的 PDF 同一轮走 `orchestrator.py intake` 归入 `02-Literature/_sources/`，再用 `wiki_lint.py inspect <PDF> --extract --out _erc-tmp/<名>.md` 分段阅读。

## 3. Google Scholar / ScienceDirect / CNKI 访问与合规回退
- **知网默认用有头 Edge**：打开、检索、下载与文件归位见 `cnki-playwright.md`。
- **元数据优先**：英文正式发表文献的 DOI 与书目信息优先经 Crossref / OpenAlex 核验；中文文献以 CNKI 原始页面与下载原文核对为准（入库状态为 `manual`，由研究者核对后 `cite confirm`）。
- **反爬与登录墙边界**：遇到 JS 动态渲染或访问受限时，可改用有头浏览器 `playwright-cli open --headed --browser=msedge <URL>`；**遇到登录墙、机构认证或验证码（CAPTCHA）一律交由研究者亲自处理，绝不绕过**。
