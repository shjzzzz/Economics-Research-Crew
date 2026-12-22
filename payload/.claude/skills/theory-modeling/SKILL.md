---
name: theory-modeling
description: "Build or audit a formal economic model, competing mechanisms, comparative statics, reduced-form mapping and testable hypotheses. Use for 理论模型、建模、机制分析、均衡推导、比较静态、博弈模型、委托代理、研究假说."
argument-hint: "[mechanism or research question]"
data_access_level: verified_only
task_type: open-ended
---

# Theory Modeling（S3：形式化建模、竞争机制与简化式映射）

## 1. 目标与边界
把经济直觉与行为/制度机制转化为严谨的形式化模型，推导出**可区分竞争性机制的排他性可检验假说**，并明确理论比较静态如何映射到实证回归系数。**不写装饰性数学方程，命题默认都附推导。**

## 2. 前置读取（规划前 Pre-RAG）
- 读取 `Meta/purpose.md`、`Meta/constraints.md`（研究者的纠正）、`Meta/link-map.md`（枢纽页）、`Meta/mechanism-library.md`（公共经济学 × 行为经济学机制起点，参考文献均标“待核实”，引用前先核实）与 `06-Theories/` 既有笔记。
- 若属于项目 S3：读取 `01-Research-Projects/<项目>/PROJECT.md` 及 S2 文献缺口、S3 制度与政策事实。
- 按 `.claude/rules/economic-thinking.md` 自动选主范式与竞争范式（有 `[thinking]` 提示先用提示），推敲机制与模型。

## 3. 核心流程与苏格拉底防越位护栏
- **探索态**：研究者尚未确定核心机制时，追问行为主体、目标函数、信息结构、约束条件与制度摩擦很有帮助；AI 拟定的机制候选标注为 AI 建议。
- **写作结构**：模型一节的段落顺序与"偏离环节"清单见 `Templates/intro-model-blueprint.md`；命题后的一句话直觉、编号预测与“预测→表/列”映射的写法按 `Meta/style-guide.md` §IV.10A（QJE 范式）。每个符号写明含义、经济含义与设定来源（作者—年份）。建模必要性判断、命题五要素与理论—实证一致性核对见 `.claude/skills/paper-draft/references/theory.md`。
- **委派授权**：复杂优化与逐步推导可派出 `theory-agent`（按 `Templates/handoff.md` 交接）。
1. **界定环境与要素**：参与人（个人、家庭、企业、政府部门、监管者等）、决策变量、时序（Timing）、信息结构（对称/不对称/有限注意）、预算与制度约束。
2. **引入行为或制度摩擦**：若使用 `Meta/mechanism-library.md` 中的行为机制（如凸显性、损失厌恶、现时偏向、第三方信息、遵从成本），宜明确其数学表征与标准理性基准模型的差异。
3. **逐步推导最优解与均衡**：写出目标函数、一阶/二阶条件、角点解与边界条件；检查符号、量纲与定义域；对不确定的代数步骤显式标出，不跳步。将所有隐含前提（内部解条件、严格凹性、Inada 条件、非负与约束紧绑条件、参数正负域）集中编号入假设表（`A1, A2, …`），并标明每条属于“制度/经济依据”还是“纯技术假设”。
4. **形式化验证与反例闭环（生成与验证解耦，按三级阶梯选用）**：
   - **L1 结构化对抗审计（默认必选）**：逐条核对假设完备性、角点/边界解与参数临界阈值，并执行**假设消融（Assumption Ablation）**——逐一去掉非核心假设，明确记录结论在哪些参数或边界区域失效。
   - **L2 计算验证与边界反例搜索（正式模型主力推荐）**：在项目 `theory/` 生成可复现脚本 `verify_model.py`（按需用本机 Python 的 `sympy` / `scipy` / `z3`），完成三项确定性核验：① 符号核验 FOC/SOC、隐函数求导与比较静态偏导；② **退化检验**（偏离参数取极端值或趋近 0 时是否精确退回基准模型）；③ **边界与反例搜索**（在合法参数域及选择集边界/约束紧绑处抽样或优化，主动寻找满足 `A1–An` 但使命题结论反转的反例）。
   - **L3 形式化定理证明（纯理论按需可选）**：若属纯理论论文（`profile: theory`）的一般性存在性、唯一性或抽象机制设计定理，可按需调用外部 Lean 4 验证核心命题。
   - **反例处理纪律**：一旦发现反例，默认二选一并在文档中记录（研究者另有决定时写明理由）——**收紧并显式补强命题成立条件**，或**修订模型设定**，不得静默绕过。
5. **比较静态与经济学直觉**：推导核心外生政策参数 $\tau$ 变动对关键决策变量的偏导（如 $\partial y^* / \partial \tau$），拆解替代效应、收入效应、威慑/可见度效应等渠道，并用清晰经济语言解释直觉；符号不定时给出临界阈值与异质性条件。
6. **竞争性机制与排他性推论**：对照至少 1 个竞争机制，列出**二者在数据中会产生何种相反或可区分的观测后果**（异质性方向、中介变量反应或聚束形态），避免只能讲“与某机制一致”的不可证伪故事。
7. **简化式映射（Theory → Empirical Bridge）**：说明理论比较静态如何对应到 S4/S5 的待估系数 $\beta$，哪些不可观测结构参数会进入残差项，以及何种强假设或制度不现实假设会改变结论符号。

**关键推导在正文，求导过程放附录**：理论节只取命题或假说之一，其关键推导（目标函数、关键一阶条件、决定符号的比较静态公式）留在正文；逐步求导、二阶条件与完整证明写入附录。

## 4. 产出与知识回流
- 输出：模型设定、编号假设表、逐步推导、**命题验证状态表**（标明 `Verified-Symbolic` / `Verified-Numeric` / `Verified-Lean` / `Counterexample-Found` / `Unverified`）、`theory/verify_model.py`（L2 正式模型产出，可随 S12 进入复现包）、比较静态、竞争机制排他推论表、简化式映射与强假设/失效边界清单。
- 跨项目可复用的机制模型写入 `06-Theories/`（frontmatter 含 `type: theory`、`sources`、`updated`、`verification`、`preconditions`、`counterexamples`、`verification_script`），更新 `Meta/index.md` 与 `Meta/log.md`；项目专属假说同步写入 `PROJECT.md`：假说每条一行 `H1：…`，机制每条一行 `M1（H1）：…`（括号内写服务的假说，后接排他性可检验推论），供 S4 检验矩阵与 S8 主张清单按编号对接；交关卡前运行 `python .claude/scripts/orchestrator.py links` 查看未对上的编号。
