# Python 面板与现代计量配方（按需参考）

> Python 在 ERC 中优先用于数据清洗、变量构造、样本瀑布与大规模数据预处理；安装依赖默认使用 **`uv`**（`uv pip install` / `uv add`），不使用 `pip`。若在 Python 中直接跑计量回归，优先 `pyfixest`（对齐 R `fixest`），其次 `linearmodels` 与 `statsmodels`。**生态诚实原则**：Python 对部分前沿交错 DID（如 Callaway-Sant'Anna、BJS、de Chaisemartin-D'Haultfoeuille）与弱工具 AR 置信集的成熟包弱于 Stata/R，遇到这类需求应显式提示切换 Stata 或 R，不在 Python 中勉强退回普通 TWFE。

## 1. 库选型速查
| 场景 | 推荐库 | 说明 |
|---|---|---|
| 高维 FE、TWFE、Sun-Abraham 事件研究、面板 IV | `pyfixest` | 速度最快，语法对齐 R `fixest`（`feols`、`fepois`、`sunab`、`etable`、`iplot`；90% 置信区间用 `iplot(..., alpha=0.10)`） |
| 经典面板（PanelOLS、RE、FD、Between）与截面 IV2SLS/GMM | `linearmodels` | 需先 `df.set_index(["unit", "year"])` |
| 截面 OLS / Logit / Probit / GLM | `statsmodels` | 标准通用模型 |
| 少量聚类（`G < 30`） | `wildboottest`（配合 `pyfixest`）或切 Stata `boottest` / R `fwildclusterboot` | 不在 `G < 30` 时裸用 CRV1 |
| 表格导出 | `pyfixest.etable` / `stargazer` | 同一张表不混用不同框架的吸收 FE 结果 |

## 2. 估计量决策树

### 2.1 双重差分（DID）
- **单一统一时点冲击**：
  ```python
  import pyfixest as pf
  m = pf.feols("y ~ treat_post | firm_id + year", data=df, vcov={"CRV1": "firm_id"})
  ```
- **分批交错处理**：
  - Sun & Abraham (2021)：
    ```python
    m_sa = pf.feols("y ~ sunab(first_treat, year) | firm_id + year", data=df, vcov={"CRV1": "firm_id"})
    ```
  - **Callaway-Sant'Anna / BJS / 非吸收连续处理**：直接建议切换到 Stata（`csdid`/`did_imputation`/`did_multiplegt_dyn`）或 R（`did`/`didimputation`/`DIDmultiplegtDYN`），并记录在 `DECISIONS LOG` 中。

### 2.2 工具变量（IV）
```python
# 高维 FE 面板 IV
m_iv = pf.feols("y ~ x1 | firm_id + year | endog ~ z", data=df, vcov={"CRV1": "firm_id"})

# 截面 2SLS（报告 Kleibergen-Paap rk Wald F）
from linearmodels.iv import IV2SLS
res = IV2SLS.from_formula("y ~ 1 + x1 + [endog ~ z]", data=df).fit(
    cov_type="clustered", clusters=df["firm_id"]
)
```
- 若有效 `F < 100`，切 Stata `weakivtest` + `condivreg` 或 R `ivDiag` 报告 Olea-Pflueger 有效 F 与 Anderson-Rubin 置信集。

### 2.3 聚类推断分级（按聚类数 G）
- `G >= 50`：`vcov={"CRV1": "firm_id"}`（双向聚类 `{"CRV1": ["firm_id", "year"]}` 仅在两维均相关时使用）；
- `30 <= G < 50`：注意小样本偏误，建议与 R `CR2` 或野靴法对照；
- `G < 30`：使用 `wildboottest` 或切 Stata `boottest` / R `fwildclusterboot`。

## 3. 标准化脚本骨架（适配 ERC）
```python
"""
DECISIONS LOG (review and edit before publication)
==================================================
Estimand : ATT of <policy> on <outcome>
Unit     : firm-year (asserted unique)
Cluster  : firm_id (G = ...)
Seed     : 20240101
ASSUMPTIONS [HUMAN: please confirm]:
- <key assumption>
"""
from pathlib import Path
import numpy as np
import pandas as pd
import pyfixest as pf

rng = np.random.default_rng(20240101)
PROJ = Path(__file__).resolve().parents[2]
DATA = PROJ / "data"
TABS = PROJ / "output" / "tables"
TABS.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(DATA / "analysis.parquet")
assert df.duplicated(["firm_id", "year"]).sum() == 0
assert df[["firm_id", "year"]].notna().all().all()

m1 = pf.feols("y ~ treat_post | firm_id + year", data=df, vcov={"CRV1": "firm_id"})
m2 = pf.feols("y ~ treat_post + x1 + x2 | firm_id + year", data=df, vcov={"CRV1": "firm_id"})

# 导出规整 CSV（第 0 列为唯一 ASCII row_id，供 paper_tools.py results import）
rows = []
for name, mod in [("m1", m1), ("m2", m2)]:
    t = mod.tidy()
    for var, r in t.iterrows():
        rows.append({"row_id": f"{name}_{var}", "coef": r["Estimate"], "se": r["Std. Error"], "p": r["Pr(>|t|)"], "N": mod._N})
pd.DataFrame(rows).to_csv(TABS / "tab_main.csv", index=False, encoding="utf-8")
```

## 4. 常见坑
- 链式切片后原地赋值引发 `SettingWithCopyWarning` 或静默丢修改：优先 `df.assign(...)` 或显式 `.copy()`。
- `linearmodels.PanelOLS` 忘记先 `set_index(["unit", "year"])`。
- 同一张结果表混用 `pyfixest` 与 `linearmodels`（两者对 singleton 与自由度调整口径不同）。
- 硬编码本机绝对路径，未用 `pathlib.Path(__file__).resolve()`。
