# research-paper-skills 审计 2026-12-23

- 范围：首次审计，基线 8d6a287a。读了两份 README、三个 SKILL.md 与 iclr-paper-review 的五份 references；没读脚本源码和测试，没有安装或运行其任何代码。
- 许可：MIT；只借设计模式，原生重写。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 区分“接口没查成”与“查过没有” | bibguard 铁律三 | ADAPT | ERC 核验时已区分，但 cite check 只显示 unverified，看不出该重跑还是该核原文 | paper_tools.py cite check | cite check says why an entry is unverified: source unavailable versus checked and not matched |
| 逐张审表图、关键结果须有表图承载 | main-text-audit.md | ADAPT | 原只要求表文一致，没有要求核对 Panel、列和只写在文字里的结果 | academic-reviewer.md | academic-reviewer, paper-refine and paper-polish carry the exhibit audit, staged pre-submission check and worked examples |
| 审计员、审稿人、编辑分步检查 | 三个 Skill 的分工 | ADAPT | 三个角色 ERC 都有，缺投稿前的先后顺序 | paper-refine/SKILL.md §4 | academic-reviewer, paper-refine and paper-polish carry the exhibit audit, staged pre-submission check and worked examples |
| 投稿前重查工作论文是否发表，已写对的出处不换 | bibguard 铁律二 | ADAPT | 查到只列候选，由研究者定 | paper-refine/SKILL.md §4 | academic-reviewer, paper-refine and paper-polish carry the exhibit audit, staged pre-submission check and worked examples |
| 查不到就拒绝写入 | bibguard --add | REJECT | ERC 登记为 unverified，写稿前拦截，并支持中文与法规的人工核对 | — | 已有 |
| 自动改写 .bib | bibguard --fix | REJECT | 引文改动由研究者确认 | — | 不适用 |
| 主张—证据台账、公式与符号核查 | review-rubric.md、method-equation-audit.md | REJECT | claim check、theory-verifier-agent 已覆盖 | — | 已有 |
| ICLR 1–10 分、附录页数门槛 | review-rubric.md | REJECT | 会议专用 | — | 不适用 |
| 正文不写数字、局限只放结论、附录删去削弱正文的内容 | paper-writing/SKILL.md | REJECT | 与如实报告不利结果相悖 | — | 不适用 |
| paperlint | paper-writing | REJECT | 面向 LaTeX 会议稿 | — | 不适用 |

- 未决：无。测试只证明写法已随安装包装入、cite check 会说明原因，不证明审稿质量提高。
