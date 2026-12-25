# 知网检索与下载（有头 Edge）

用法：要查知网时默认用本页做法。命令为设计写法，未实跑知网页面；页面元素以当次 `snapshot` 为准。

## 1. 打开浏览器
默认 `playwright-cli`、Edge、有头、专用的持久化配置目录（登录状态保留，不动日常浏览器配置）：

```
playwright-cli -s=cnki open --browser=msedge --headed --persistent --profile="<用户目录>/.erc-browser/edge" https://www.cnki.net
playwright-cli -s=cnki snapshot
```

- 配置目录含登录 Cookie：放在研究库和仓库之外，不提交、不复制、不读取内容。
- 登录、机构认证、验证码由研究者在窗口里亲自完成；我停下来等，不输入账号密码，不绕过。
- 未装 `playwright-cli` 时说明并请研究者安装，或改用已连接的 Playwright MCP（指定 msedge、有头）。

## 2. 检索
默认用知网“高级检索”（从首页入口进入），不用首页单框检索：
- 检索项按问题组合：主题或篇关摘为主，核心变量与识别方法用 AND，同义词用 OR；结果太杂再收窄到篇名、关键词。
- 文献类型选“学术期刊”，来源类别与时间范围按下面两条设定。
- 零结果或过少时依次放宽同义词、来源类别、年份，并记下每次改了什么。

1. 先查本地库与 Zotero（自动调用 `zotero-cli`，只读），已有的不重复下载；下载后要不要入 Zotero，先问研究者。
2. 只在“学术期刊”范围检索，不勾选学位论文；来源类别优先 CSSCI、北大核心、AMI，重要期刊排在前面；发表时间默认近五年，经典高被引文献单独按被引排序补查、不限年份。记录检索式、数据库范围、年份、来源类别、命中数和日期。
3. 硕士、博士学位论文一律不列入候选、不下载。中文工作论文按作者单位的工作论文页另查。
4. 先看题录与摘要做筛选，列出候选清单；只对要精读或要引用的条目下载全文。

## 3. 下载
- 逐条下载，优先 PDF（CAJ 不便提取正文）。不批量抓取，不绕过下载限制。
- 会产生费用或占用个人账户额度的下载，先问研究者。
- 保存写法：
```
playwright-cli -s=cnki run-code "async page => { const d = page.waitForEvent('download'); await page.getByRole('link', { name: 'PDF下载' }).click(); const f = await d; await f.saveAs('<研究库>/00-Inbox/_downloads/' + f.suggestedFilename()); return f.suggestedFilename(); }"
```
- 下载后先确认：文件能打开、确为该篇全文、不是报错页面。

## 4. 归位（同一轮完成）
| 文件 | 去处 |
|---|---|
| 论文、法规与政策原文 PDF | `02-Literature/_sources/`，文献卡写在 `02-Literature/` |
| 原始数据、统计年鉴表格 | `03-Data/raw/<来源>_<YYYYMMDD>/`，只新增不覆盖 |
| 多个项目共用的加工底库 | `03-Data/processed/_shared/` |
| 某一项目专用的派生数据 | 该项目的 `data/` |
| 复现代码与附录 | 该项目下；脚本先审查再运行 |
| 归属不明 | 留在 `00-Inbox/` 问研究者 |

- 当前项目从 `PROJECT.md` 或任务上下文判断；有多个可能就问，不猜。
- 命名：`第一作者_年份_短题名.pdf`。记录来源网址、下载日期、SHA256，然后运行 `python .claude/scripts/orchestrator.py intake`（可先加 `--dry-run`）。
- 同一哈希已在库中就不再存一份。

## 5. 引用
知网条目入库状态为 `manual`，研究者核对原文后 `cite confirm`。没拿到全文的标“仅摘要”，引文依据记 `no_fulltext`。
