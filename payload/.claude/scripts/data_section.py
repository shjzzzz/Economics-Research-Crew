#!/usr/bin/env python3
"""Does a manuscript describe its data and variable processing in enough detail to be redone?

    python data_section.py <draft.md|draft.docx> [--json]
    python data_section.py <draft.md|draft.docx> --results     # do the results talk to the literature?

Looks in the data / variable / sample sections, the appendix, table notes and footnotes for the details a reader needs
(references/data-description.md of the paper-draft skill). Keyword matching only: an item listed as missing is a
question for the researcher, never a verdict, and the script never supplies content. Pure standard library.
"""
import argparse
import html
import json
import os
import re
import sys
import zipfile

HEAD_MD = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*$")
HEAD_CN = ((re.compile(r"^[一二三四五六七八九十]+、"), 1), (re.compile(r"^（[一二三四五六七八九十]+）"), 2),
           (re.compile(r"^\d+[.．、]\s*[^\d\s]"), 3), (re.compile(r"^\d+\.\d+\s"), 2))
DATA_HEAD = re.compile(r"数据|变量|样本|资料来源|\b(?:data|samples?|variables?|measure(?:s|ment)?)\b", re.I)
NOT_DATA = re.compile(r"数据(?:可得|可用|获取声明)|data availability", re.I)
APPENDIX = re.compile(r"^(?:在线)?附录|^(?:online )?appendix", re.I)
EMPIRICAL = re.compile(r"回归|固定效应|双重差分|工具变量|断点|聚类|标准误|regression|fixed effects?|clustered", re.I)
MONEY = re.compile(r"收入|支出|消费|价格|费用|资产|金额|万元|expenditure|income|price|wage", re.I)
SURVEY = re.compile(r"调查|问卷|CHARLS|CFPS|CHFS|CGSS|CLDS|CLHLS|survey", re.I)
WAVES = re.compile(r"轮|波次|各期|waves?\b|rounds?\b", re.I)
LOG = re.compile(r"对数|\bln\s*[(（]|\blog", re.I)
MULTI = re.compile(r"(?:另|还|并|同时)[^。]{0,20}(?:来自|取自|使用)|两套数据|多个数据|多源|linked|merged with", re.I)

# an author-year or [@key] citation on a line that defines or measures something; "（2014—2020年）" is not a citation
CITE = (r"(?:\[[^\]\n]*@[A-Za-z]|(?:[^\W\d_]|\.)(?<![轮年波期次])\s*[（(](?:19|20)\d\d[a-z]?[）)]"
        r"|[（(][^（）()\n]*(?:[^\W\d_]|\.)(?:[，,]\s*|\s+)(?:19|20)\d\d[a-z]?(?:[;；，,][^（）()\n]*)?[）)])")
MEASURE_CITED = re.compile(r"(?im)^(?=.*(?:定义|衡量|度量|测量|测度|构造|指标|代理变量|参照|借鉴|defin|measur|proxy|following)).*" + CITE)

# key, what to write, pattern that shows it is there, condition for asking (None = always)
ITEMS = (
    ("source", "数据全称、发布机构、获取方式与版本（或下载日期）",
     re.compile(r"来源|来自|取自|发布|公布|数据库|下载|申请|provided by|obtained from|released by", re.I), None),
    ("period", "年份范围（含各轮年份）", re.compile(r"(?:19|20)\d\d\s*年?\s*(?:[—–\-~～至到、]|to|and)+\s*(?:19|20)?\d\d"), None),
    ("unit", "观测单位与数据结构（谁×什么时间，平衡或非平衡面板）",
     re.compile(r"观测单位|分析单位|面板|截面|(?:户|人|企业|城市|县|省|个体|家庭)\s*[—\-×]\s*(?:年|轮|月|季)|unit of observation|panel|cross.?section", re.I), None),
    ("merge", "多源数据怎样匹配：匹配键、匹配率、没匹配上的怎么处理",
     re.compile(r"匹配|合并|对接|链接|merge|match|link", re.I), MULTI),
    ("sample", "样本筛选的每一步及剔除数量，从原始 N 到估计 N",
     re.compile(r"(?:剔除|删除|排除|去掉|保留|限定|筛选|exclud|drop|restrict|keep)[^。\n]{0,80}\d[\d,，]{2,}|\d[\d,，]{2,}[^。\n]{0,40}(?:剔除|删除|排除|保留|筛选|exclud|drop)", re.I), None),
    ("define", "因变量、核心解释变量和控制变量各自的定义与取值（含基准组）",
     re.compile(r"定义为|定义如下|等于\s*1|取\s*(?:值)?\s*1|取值|赋值|记为\s*1|衡量|度量|defined as|equals? (?:1|one)|measured (?:as|by)", re.I), None),
    ("formula", "变量怎样算出来：题项或原始字段、公式、加总口径、单位",
     re.compile(r"除以|之比|之和|加总|比值|占比|减去|乘以|计算公式|单位为|单位：|万元|公式|题项|问题“|字段|divided by|ratio of|sum of|computed as|calculated as", re.I), None),
    ("litref", "核心变量的定义与测量依据哪篇文献（作者年份），与原文做法有何不同；自创指标写明理由", MEASURE_CITED, None),
    ("missing", "缺失值、拒答和“不适用”怎样处理（剔除、记 0、插补），各有多少",
     re.compile(r"缺失|未作答|无应答|无回答|拒答|不适用|插补|记(?:为)?\s*0|missing|imput|nonresponse", re.I), None),
    ("outlier", "异常值处理：缩尾或剔除的分位、按年还是全样本；没处理也写明",
     re.compile(r"缩尾|截尾|异常值|极端值|离群|winsor|trimm|outlier", re.I), None),
    ("price", "金额是名义还是实际，用什么指数、以哪年为基期平减",
     re.compile(r"平减|不变价|可比价|名义|价格指数|CPI|GDP\s*指数|deflat|constant prices|real terms|nominal", re.I), MONEY),
    ("logzero", "取对数时零值和负值怎么处理",
     re.compile(r"加\s*1|\+\s*1|零值|为零|负值|反双曲|asinh|IHS|PPML|log\(1|plus one|zeros?\b", re.I), LOG),
    ("wave", "各轮（年）问法、编码和口径是否一致，不一致怎么对齐",
     re.compile(r"口径|问法|题项(?:变化|调整|一致)|可比|对齐|统一编码|前后一致|consistent across|harmoni[sz]", re.I), WAVES),
    ("weight", "是否使用抽样权重及理由", re.compile(r"权重|加权|weight", re.I), SURVEY),
    ("describe", "描述性统计：主要变量的观测数、均值、标准差，必要时分组",
     re.compile(r"描述性?统计|标准差|summary statistics|descriptive statistics|standard deviation", re.I), None),
)


def read(path):
    if not str(path).lower().endswith(".docx"):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return re.sub(r"<!--.*?-->|\A---\n.*?\n---\n", "", fh.read(), flags=re.S)
    out = []
    with zipfile.ZipFile(path) as z:
        for name in ("word/document.xml", "word/footnotes.xml", "word/endnotes.xml"):
            if name not in z.namelist():
                continue
            if name != "word/document.xml":
                out.append("# 附录：脚注")
            xml = re.sub(r"<w:(?:del|moveFrom)\b[^>]*[^/]>.*?</w:(?:del|moveFrom)>", "", z.read(name).decode("utf-8", "replace"), flags=re.S)
            for p in re.findall(r"<w:p\b(?:[^>]*[^/])?>(.*?)</w:p>", xml, re.S):
                out.append(html.unescape("".join(re.findall(r"<(?:w|m):t(?:\s[^>]*)?>([^<]*)</(?:w|m):t>", p))).strip())
    return "\n".join(out)


def _head(line):
    mo = HEAD_MD.match(line)
    if mo:
        return len(mo.group(1)), re.sub(r"[*_`]", "", mo.group(2))
    s = line.strip()
    if 0 < len(s) <= 40 and not re.search(r"[。；;，]$", s):
        for rx, lvl in HEAD_CN:
            if rx.match(s):
                return lvl, s
        if APPENDIX.match(s):
            return 1, s
    return None


def scope(text):
    """(has a data section, text of data sections + appendix + notes)."""
    keep, on, app, found = [], 0, False, False
    for ln in text.splitlines():
        h = _head(ln)
        if h:
            lvl, title = h
            if APPENDIX.match(re.sub(r"^[^\w附在]*", "", title)):
                app = True
            if on and lvl <= on:
                on = 0
            if not on and DATA_HEAD.search(title) and not NOT_DATA.search(title):
                on, found = lvl, True
        if on or app or re.match(r"\s*(?:注|数据来源|资料来源|Notes?|Source)\s*[:：]", ln):
            keep.append(ln)
    return found, "\n".join(keep)


def audit(path):
    """{"section": bool, "missing": [(key, what to write)]}; None when the file is not an empirical manuscript."""
    text = read(path)
    if len(text) < 1500 or len(EMPIRICAL.findall(text)) < 3:
        return None
    found, part = scope(text)
    if not found:
        return {"section": False, "missing": [(k, w) for k, w, _rx, cond in ITEMS if cond is None or cond.search(text)]}
    return {"section": True, "missing": [(k, w) for k, w, rx, cond in ITEMS
                                         if (cond is None or cond.search(part)) and not rx.search(part)]}


RESULT_HEAD = re.compile(r"结果|基准|机制|异质性|稳健性|进一步分析|拓展|效应|\b(?:results?|findings|mechanisms?|heterogene\w+|robustness)\b", re.I)
NOT_RESULT = re.compile(r"理论|假说|假设|模型|设计|策略|数据|变量|文献|背景|结论|讨论|theor|hypothes|literature|design|data|conclu", re.I)
TABLE_OPEN = re.compile(r"\s*(?:(?:由|从|如|根据)?\s*(?:附?表|图)\s*[A-Z]?\d|(?:表\s*\d+)?\s*第\s*[（(]?\d+[）)]?\s*列|(?:回归|估计|基准|实证)?结果(?:显示|表明)"
                        r"|(?:Table|Figure|Column)\s*\(?\d)", re.I)


def dialogue(path):
    """Same shape as audit(): result sections without a citation, and paragraphs that open by reading out a table."""
    text = read(path)
    if len(text) < 1500 or len(EMPIRICAL.findall(text)) < 3:
        return None
    secs, on, sub, opens = [], 0, "", 0
    for ln in text.splitlines():
        h = _head(ln)
        if h:
            lvl, title = h
            if APPENDIX.match(title):
                break
            if on and lvl <= on:
                on = 0
            if not on and RESULT_HEAD.search(title) and not NOT_RESULT.search(title):
                on = lvl
            if on:
                secs.append([title, ""])
        elif on and len(ln.strip()) >= 40 and not re.match(r"\s*(?:\||注|数据来源|资料来源|Notes?|Source)", ln):
            secs[-1][1] += ln + "\n"
            opens += bool(TABLE_OPEN.match(ln))
    secs = [s for s in secs if len(s[1]) >= 200]
    bare = [t for t, body in secs if not re.search(CITE, body)]
    out = []
    if bare:
        out.append(("nocite:" + "|".join(bare), "这些结果小节没有与文献对话：" + "、".join(bare[:6])))
    if opens >= 3:
        out.append(("tableopen", "有 %d 段以念表或“结果显示”开头，可改从疑问或发现写起" % opens))
    return {"section": True, "missing": out}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--results", action="store_true", help="check the results sections instead of the data description")
    a = ap.parse_args()
    if not os.path.isfile(a.file):
        sys.exit("找不到：%s" % a.file)
    r = dialogue(a.file) if a.results else audit(a.file)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    if a.results and r is not None:
        print("\n".join("- " + w for _k, w in r["missing"]) or "各结果小节都有引文；对话是否切题、可比仍须自己判断。")
        return
    if r is None:
        print("不像实证稿（篇幅短或没有回归内容），不检查数据说明。")
    elif not r["missing"]:
        print("数据说明各项都能找到关键词；内容是否准确仍须对照程序核对。")
    else:
        if not r["section"]:
            print("没有找到以“数据”“变量”或“样本”为标题的小节。")
        print("数据说明可能缺 %d 项（只按关键词判断）：" % len(r["missing"]))
        for _k, w in r["missing"]:
            print("  - " + w)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    main()
