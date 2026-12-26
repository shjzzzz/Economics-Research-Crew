---
paths:
  - "01-Research-Projects/*/paper/*.md"
---

# 论文写作路径提示（编辑稿件时生效）

- **全文最高规则：正面辩护主线逻辑**。每段先问它为主线添了什么。不利结果和防御式写作不进正文，证伪检验除外；移出的结果放附录、不改数，在回复里逐条列给研究者，正文留一句中性指引，不写与它们相反的话。细则见 `.claude/skills/paper-draft/references/top-journal-writing.md` §0。
- **全文最高规则：实证结果与文献对话**。写结果前先排对话表（回应的争论、对话文献、可比的估计、差异从哪来、读者该改变什么看法），从疑问或矛盾写起，不逐列念表；只对话读过的文献，见 `.claude/skills/paper-draft/references/results-dialogue.md`。
- **全文最高规则：论断优先于回归**。每张图表、每个附录都要支持论断、带来新信息或推进解释，否则删去；不为假想的审稿质疑加分析，加之前先答 `.claude/skills/econometric-analysis/references/evidence-necessity.md` 的五问并告诉研究者。
- **学科思维与语言**：起草、改写或润色前按主学科读 `.claude/skills/paper-draft/references/expert-voice.md` §0 与对应一节（经济学、管理学、社会学、法学），不让每段套同一模板。
- **引文与数字**：登记模式使用 `Meta/citation-map.json` 中已登记的 `[@key]` 与结果登记簿中的 `{{res:id}}`；不编造；作者—年份引文默认不删减，研究者批准后可改。**文内格式只用两种**：作者在句中写 Name（year），如“Deaton和Paxson（1998）发现”；句末标注写（Name，year），如“……（陈卫等，2026）。”；细则见 `.claude/skills/paper-draft/references/top-journal-writing.md` §0。
- **排版**：中文正文用弯引号“”（直引号转 Word 会变成两个右引号）；“减少-100元”式双重负号与星号显著性通常也要避开。
- **引言与表图参考**：引言可参考 QJE 八段落设计；结果先说结论再展开；图可用模板风格（`Templates/plot-style/`）；回归表常按纵向因变量排布（因变量/模型按列，解释变量与控制项按行）。
- **数据与变量处理写详尽**：来源、观测单位、匹配、逐步筛选数、变量公式与编码、缺失值、异常值、平减、对数零值、跨轮口径、权重都写到同行能重做；核心变量的定义与测量注明文献依据及与原文的差别（读过原文再引，自创指标说明理由），正文写要点、附录列全表（`.claude/skills/paper-draft/references/data-description.md`）。细节取自程序和输出，不凭记忆；查不到的写 `⟦问：…⟧` 并列给研究者。
- **公式编号与图表注释对应**：研究设计的估计方程全文连续编号，每张估计表、估计图的注释写明“按公式（n）估计”，各列不同时逐列写，不用“下同”省略（`.claude/skills/paper-draft/references/empirics.md` §1a）。
- **图表合并**：同一问题的表或图优先横向合并或纵向合并，按共用的轴或共用的列选方向（`.claude/skills/paper-draft/references/results-tables-figures.md` §4），合并后同步正文里的编号。
- **图表更新同步正文**：表图一变，数字、解释措辞、脚注、表注图注、摘要和结论在同一轮一起核对改写（`.claude/skills/paper-draft/references/figure-table-sync.md`）；结论翻转先问研究者。
- **逐段修改**：按段落明确论点与起承转合；改前会自动备份到 `paper/versions/`；旧稿与旧程序的归档按 `Meta/retention-policy.md`（默认归档，删除须确认，合作者方案永久保留）。
- **分节自适应调用子智能体（免显式声明）**：写或改各节时，已有充分已核验产物直接执笔；遇到专业缺口时由 AI 主动自适应调用最匹配的已安装子智能体（不限数量，含按功能新增的扩展 Agent；无需用户显式指定 `/skill` 或 Agent 名；如文献 → `literature-agent`，引文归因核对 → `citation-auditor`，法源/政策 → `policy-analysis-agent`，理论推导 → `theory-agent`，理论边界反例与假设消融 → `theory-verifier-agent`，识别/措辞强度 → `causal-inference-agent`，实证口径/补跑规格/稳健性 → `econometrics-agent`，核心节独立对抗审稿 → `academic-reviewer`），按 `Templates/handoff.md` 传路径、回摘要。
- **防上下文膨胀**：长稿不必整篇灌入主会话；局部改稿可用 `paper_tools.py envelope --section <节>`，长节可派 `paper-writer-agent` 隔离写作；写完一节可运行 `paper_tools.py handoff <稿件> --section <本节> --next <下节> --write` 并带焦点执行 `/compact`（或新开会话只读 `paper/HANDOFF.md`）。
