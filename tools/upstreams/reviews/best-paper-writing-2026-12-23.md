# best-paper-writing 审计 2026-12-23

- 范围：首次审计，基线 f10ba78e（main）。读了 SKILL.md、NOTICE.md 与 references 下的 abstract、claim-calibration、corpus-profile、introduction、routing、experiments、style-rules；没细读 figures、method、latex-output、intake-form、例句库、评测输出和脚本，没有运行其任何脚本。
- 许可：CC-BY-4.0（部分改编自 MIT 项目，例句版权归原作者）；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 引言先定一种主张力 | routing.md §2 | ADAPT | ERC 有“现实谜题”与文献张力表，但没有要求全文只选一种主张力；六类按经管社改写 | intro.md §2 | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 先回应显而易见的做法 | introduction.md §4 cost 路线 | ADAPT | 原“识别困难”没要求先说明简单做法为何不够 | intro.md §3 第4步 | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 缺口与贡献对应、主张索引 | SKILL.md Step 4、introduction.md §7 | ADAPT | 已有首句骨架防重复，缺少逐条对应 | intro.md §3 第7步、§4 | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 想法直说，经验结论按证据定强度 | claim-calibration.md §1—2 | ADAPT | 已有防夸大，缺防写弱；补上未检验机制须标明 | intro.md §4 | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 旧摘要先拆表、附改动表 | SKILL.md Mode B | ADAPT | 原只写“缺的列为问题”，没有拆解步骤 | abstract.md | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 数字分三档 | claim-calibration.md §4 | ADAPT | 补一条：不利的主结果不降档 | abstract.md | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 文风规则有两面 | style-rules.md §1 | ADAPT | 防止润色矫枉过正 | paper-polish/SKILL.md §3 | paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance |
| 摘要和引言不设局限段、不写防御性声明 | SKILL.md Hard rules | ADAPT | 与 ERC“正面推进”一致；按内容规定写在哪里 | top-journal-writing.md §4 | 无：写作判断，不能机检 |
| 摘要和引言略去失利结果 | claim-calibration.md §6 | REJECT | 不利的主结果和改变主结论的结果必须保留，否则误导读者 | — | 不适用 |
| 按语料分位数检查句长、数字、连接词 | corpus-profile.md、check_draft.py | REJECT | 样本是 55 篇英文计算机视觉与机器学习获奖论文，不能外推到中文经管社稿件 | — | 不适用 |
| 例句库与短语库 | references/exemplars | REJECT | 例句版权归原作者；ERC 用研究者自备的 Templates/exemplars.md | — | 不适用 |
| 破折号禁令、CVPR 模板、TikZ 图 | latex-output.md、figures.md | REJECT | 作者个人偏好或领域专用（按 SKILL.md 描述判断） | — | 不适用 |
| 主张—证据—表图对应、先结论后数字、首句骨架 | experiments.md §3 | REJECT | ERC 大纲主张表与 results-tables-figures.md 已有 | — | 已有 |

- 未决：无。测试只证明这些写法已随安装包装入，不证明成稿质量提高。
