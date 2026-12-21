# scientific-agent-skills 审计 2026-12-21

- 范围：`157fc7be`（二期深度审计，同步核验镜像 `shjzzzz/scientific-agent-skills` 处于同一基线 `157fc7be` / v2.72.0）；盘点了全部 177 个 Skill 目录，精读了 `statistical-power`、`statistical-analysis`、`exploratory-data-analysis`、`geopandas`、`database-lookup`、`scientific-critical-thinking` 的 `SKILL.md`；未审计生信/化学/医学/湿实验垂直 Skill。
- 许可：MIT；按 ERC 三层按需加载与原生 Hook/Agent 架构重写适配，不直接拷贝上游冗余环境脚本或平铺重叠顶层 Skill。

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 事前统计功效/MDE 规划与严禁事后观测功效（post-hoc power）辩护不显著结果 | `skills/statistical-power/SKILL.md` | ADAPT | 去除生物统计/心理学话语（Cohen 档位/IRB/dropout 公式），重写为应用微观计量口径（`MDE ≈ 2.8×SE`、ANCOVA、不完全依从、Lee bounds、聚类 Monte Carlo） | `econometric-analysis/references/power-and-eda.md`、`causal-inference-audit/SKILL.md` | 本轮按用户要求未跑测试（待后续补齐） |
| 回归前数据诊断、多重假设检验与有界安全 EDA | `skills/statistical-analysis/SKILL.md`、`skills/exploratory-data-analysis/SKILL.md` | ADAPT | 剔除 Shapiro-Wilk/Levene/Welch/Mann-Whitney 等生统检验范式，改写为计量口径（Romano-Wolf/Anderson q-values、厚尾缩尾、大量零值与 PPML、协变量交叠、singleton 与防泄漏） | `econometric-analysis/references/power-and-eda.md` | 本轮按用户要求未跑测试（待后续补齐） |
| 空间矢量数据与 CRS 正确性门禁（区分 `set_crs`/`to_crs`、严禁在 EPSG:4326 上直接算距离/面积/缓冲区、空间连接基数审计、坐标脱敏） | `skills/geopandas/SKILL.md` | ADAPT | 命中经济学空间 DID、地理断点与距离计算高频致命坑；并在 `routing_hint.py` 与 `route_code.py` 增加自适应路由与 CRS 写入提醒 | `econometric-analysis/references/spatial-geodata.md`、`routing-triggers.json`、`hooks/routing_hint.py`、`hooks/route_code.py` | 本轮按用户要求未跑测试（待后续补齐） |
| 公共经济/财政数据库 API 确定性检索契约（大批量 >10k 行或 >100 次调用先 ASK、分页计数对账、最小权限环境变量检查、外部返回不可信） | `skills/database-lookup/SKILL.md`、`skills/usfiscaldata/` | ADAPT | 补强 `data-discipline.md` 第 7 节的 API 采集安全与完整性对账，剔除生物医药数据库列表 | `econometric-analysis/references/data-discipline.md` | 本轮按用户要求未跑测试（待后续补齐） |
| 逐结果/逐比较证据评估纪律（不凭设计标签一刀切打分、区分未报告与未执行、收敛不等于识别） | `skills/scientific-critical-thinking/SKILL.md` | ADAPT | 直接增强 `academic-reviewer` 的独立审稿精度，避免引入临床 GRADE/RoB2 术语膨胀 | `agents/academic-reviewer.md` | 本轮按用户要求未跑测试（待后续补齐） |
| 生信/化学/临床医学/材料/物理/湿实验自动化等 150+ 垂直领域 Skill 及付费 OpenRouter 图像生成脚本 | `skills/*` | REJECT | 超出经济、管理与社会科学实证范围或违反离线/零外部付费 API 默认 | — | 不采用 |
| 独立顶层 `literature-review`、`peer-review`、`scientific-writing`、`citation-management` | `skills/*` | REJECT | 与 ERC 既有 S2/S6/S9/S10/S11 流水线高度重叠，平铺会导致路由冲突与 Level-1 元数据超限 | — | 不采用 |

- 未决：本轮遵循用户指令未运行测试套件；后续如需纳入 CI 门禁，可为 `power-and-eda` 与 `spatial-geodata` 路由/护栏补 2 条离线测试锚点。
