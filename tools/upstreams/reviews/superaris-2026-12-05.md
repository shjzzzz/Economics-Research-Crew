# superaris 审计 2026-12-05

- 范围：首次审计，基线 bbfecd31（wanshuiyin/SuperARIS main，2026-12-03；研究者 fork shjzzzz/SuperARIS 同一提交）。看了 README、NOTICE、LICENSE、pyproject.toml、src 下 cli/hosts/runtime/state/tasks/dependencies/board、docs 的 coordination/launch/receipts，tests 的 workbench_tasks 与 board（均只读，未运行任何代码）；没看 receiver.py、delivery.py 内部和 Orca/Rex 适配细节，也没有审计 ARIS 本体的技能。
- 许可：MIT（NOTICE：衍生自 ARIS，MIT；ARIS 技能运行时另行拉取，保留各自许可）；只借设计模式，原生重写

五层对照（Harness / Agent / Skills / Memory / Evidence）：

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| Harness：Herdr/Orca/Rex 工作台托管、receiver/bridge 进程、launch.json 持久会话绑定 | src cli.py、hosts.py、runtime.py、state.py | REJECT | 不引入：会话托管属于 ERC 之外的工具层；ERC 装进库、对宿主无关 | 无 | 不采用（explicitly_excluded: workbench_runtime） |
| Agent：main/engineer/writer 三角色与多模型预设（codex、cc-codex、cc-codex-agy） | cli.py 预设、runtime.py | REJECT | 已有等价物：Director + 7 个 Agent（model frontmatter）、build_platform.py 生成 agy/Codex；多模型并跑增加额度消耗，且不自动带来独立性 | payload/.claude/agents、tools/build_platform.py | 不采用（explicitly_excluded: multi_model_presets） |
| Skills：只内置 project-agent，其余 ARIS 技能运行时从固定提交拉取 | dependencies.py、NOTICE | REJECT | 不引入：运行时联网拉技能与 ERC 离线、可审计的 payload 冲突；ARIS 本体若要借鉴须单独立清单审计 | 无 | 不采用（explicitly_excluded: runtime_aris_fetch） |
| Memory：remember 追加带类型的事件（correction/decision/delivery/failure/handoff，Scope/Source 行，expected-mtime 防覆盖） | tasks.py remember | INSPIRE | 与 Meta/log.md、Meta/memory 写权限部分重叠；只有经验/决定开始漂移时才值得做 | 候选：payload/Meta/memory/MEMORY.md、payload/Meta/log.md | 无，尚未实现（candidate_patterns: typed-memory-events） |
| Evidence：完成不等于验收（report 的 acceptance 恒为 not_evaluated，由属主验收） | tasks.py report、tests/test_board.py | REJECT | 已有等价物：阶段通过只能由研究者 gate（orchestrator.py gate --decision 加研究者备注），产物登记不算通过 | payload/.claude/scripts/orchestrator.py | 已有测试：gate pass blocked while S1 has no artifact |
| Evidence：acknowledge 必须指向已存在的证据文件、路径不得越出项目 | tasks.py acknowledge | REJECT | 已有等价物且更严：orchestrator artifact 拒绝库外、缺失或空文件；本次补测试锁定 | payload/.claude/scripts/orchestrator.py | artifact missing or empty refused (evidence file must exist)；artifact outside vault refused |
| Evidence：同家族模型互审记 review_independence: same-family、acceptance_status: provisional | docs/coordination.md（仅文字，代码未实现） | INSPIRE | 思路对 ERC 的 academic-reviewer 有价值（同一模型写与审属弱独立），但上游无实现，需在 ERC 审稿记录加字段并机检 | 候选：payload/.claude/agents/academic-reviewer.md、payload/.claude/scripts/paper_tools.py | 无，尚未实现（candidate_patterns: review-independence-label） |
| 进度面板 board（终端/JSON/本地网页，只读） | board.py、resources/board.html | REJECT | 已有等价物：orchestrator.py status/trace 与 run-ledger | payload/.claude/scripts/orchestrator.py | 不采用（explicitly_excluded: board） |

- 结论：本次无 ADOPT/ADAPT，不改 payload 行为；README 介绍里所说的 Evidence Handoff 在代码里没有对应的记录格式。上游 NOTICE 写的 ARIS 默认提交 2901234a 与 dependencies.py 的 8f493923 不一致（上游自身问题，记录备查）。
- 未决：是否立项 review-independence-label（需研究者决定：同一模型家族的审稿是否只能算"暂定"，不能作为 S6/S11 通过依据）。
