# 内置规则记忆

> 供 `rule_memory.py` 按场景自动调出，一行一条，只放要点，细则以最后一列的文件为准（路径相对 `.claude/skills/`）。随 ERC 升级更新；研究者自己的规则记在 `Meta/memory/writing-rules.md`，与这里冲突时以那里为准。
> 改了某条规则的正本，这里的要点同时改。

| 编号 | 场景 | 规则 | 细则 |
|---|---|---|---|
| B1 | 写作 | 正面辩护主线逻辑：不利结果与防御式写作不进正文，证伪检验除外；移出的放附录并逐条告诉研究者 | paper-draft/references/top-journal-writing.md |
| B2 | 写作、结果、文献 | 实证结果与文献对话：不念表，写清回应哪场争论、与谁相近或相左、为什么 | paper-draft/references/results-dialogue.md |
| B3 | 写作、设计、结果 | 论断优先于回归：先定论断再定回归，主结果不按显著性选，加回归前先论证必要性 | econometric-analysis/references/evidence-necessity.md |
| B4 | 写作、引文、文献 | 文内引文：作者在句中写 Name（year），句末标注写（Name，year）；与参考文献表双向对应 | paper-draft/references/top-journal-writing.md |
| B5 | 引言 | 引言从疑问或矛盾写起，写清问题、识别困难、做法、发现与贡献 | paper-draft/references/intro.md |
| B6 | 文献 | 优先重要期刊论文与工作论文，不引硕博论文；默认近五年，经典高引文献可放宽；只对话读过原文的文献 | paper-draft/references/results-dialogue.md |
| B7 | 数据 | 数据与变量处理写到同行能重做：来源、匹配、逐步筛选数、公式、缺失、缩尾、平减、口径、权重，细节取自程序 | paper-draft/references/data-description.md |
| B8 | 数据 | 核心变量的定义与测量注明文献依据及与原文的差别，自创指标说明理由 | paper-draft/references/data-description.md |
| B9 | 设计、图表 | 估计方程连续编号；每张估计表和估计图的注释写明“按公式（n）估计”，程序标同一编号 | paper-draft/references/empirics.md |
| B10 | 设计 | 回归默认含有文献出处的控制变量和二维以上固定效应，坏控制除外；估计方法多重选择，识别有效性优先 | causal-inference-audit/references/design-playbook.md |
| B11 | 设计、图表 | DID 事件研究优先用 95% 置信区间，效果不理想可用 90%；同一张图水平一致，图注写明 | paper-draft/references/results-tables-figures.md |
| B12 | 工具变量 | 每个 IV 结果给出第一阶段 F、有效 F、识别不足、过度识别、内生性与 AR 置信集，并判断是否合格 | causal-inference-audit/references/iv-design.md |
| B13 | 工具变量 | IV 检验没通过就按顺序逐项补救，含换或造工具变量、Heckman 自选择、内生转换模型与换设计，交对照表 | causal-inference-audit/references/iv-remedies.md |
| B14 | 结果、设计 | 结果不支持想法时重新设计并跑出来评估，不止于“不支持”；p 小于 10% 即判为显著 | econometric-analysis/references/redesign-when-unsupported.md |
| B15 | 结果 | 先说结论，再分开详细阐述；写清方向、量级和经济含义 | paper-draft/references/results-tables-figures.md |
| B16 | 图表 | 能用图表示的用图，否则用表；图默认用 Python 模板风格，版面紧凑、图例不遮数据 | scientific-visualization/SKILL.md |
| B17 | 图表 | 同一问题的表或图优先横向合并或纵向合并，按共用的列或轴选方向 | paper-draft/references/results-tables-figures.md |
| B18 | 图表 | 表注写“* 0.10 ** 0.05 *** 0.01”，括号内为标准误或置信区间，全文只在首个表注写一次并加“（下同）” | paper-draft/references/results-tables-figures.md |
| B19 | 图表、结果 | 图表一变，正文数字、解释、脚注、表注、摘要和结论同一轮同步改 | paper-draft/references/figure-table-sync.md |
| B20 | 程序 | 估计命令旁注明公式编号；跑过的规格入账；研究选择归研究者，不编造、不篡改数据 | econometric-analysis/SKILL.md |
| B21 | 语言 | 中文直接用中文构句，像本学科专家那样写，不套模板；润色不改数字、公式和引文，交付修改对照表与一致性审计 | paper-polish/references/polish-delivery.md |
| B22 | 结论 | 结论收束到主线论断，政策启示由结果推出，不夸大、不自贬 | paper-draft/references/top-journal-writing.md |
