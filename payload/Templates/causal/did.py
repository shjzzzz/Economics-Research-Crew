# Python：分批 DID（pyfixest；Callaway-Sant'Anna 用 StatsPAI）。模拟数据。
# 依赖：uv pip install pyfixest statspai
import numpy as np, pandas as pd, pyfixest as pf, statspai as sp

rng = np.random.default_rng(1)
n, years = 300, np.arange(2010, 2021)
g = rng.choice([0, 2014, 2016, 2018], n)
df = pd.DataFrame({"id": np.repeat(np.arange(1, n + 1), len(years)), "year": np.tile(years, n)})
df["g"] = g[df.id - 1]
df["d"] = ((df.g > 0) & (df.year >= df.g)).astype(int)
df["rel"] = np.where(df.g > 0, df.year - df.g, -1000)
df["y"] = (rng.normal(size=n)[df.id - 1] + 0.2 * (df.year - 2010)
           + np.where(df.d == 1, df.rel + 1, 0) + rng.normal(size=len(df)))
truth = (df.rel[df.d == 1] + 1).mean()

twfe = pf.feols("y ~ d | id + year", df, vcov={"CRV1": "id"})          # 异质性下有偏，仅作对照
g2s = pf.did2s(df, yname="y", first_stage="~ 0 | id + year", second_stage="~ d", treatment="d", cluster="id")
lp = pf.lpdid(df, yname="y", idname="id", tname="year", gname="g", vcov={"CRV1": "id"}, att=True)
cs = sp.callaway_santanna(df, y="y", g="g", t="year", i="id", control_group="notyettreated")
print("truth", truth, "TWFE", twfe.coef().iloc[0], "did2s", g2s.coef().iloc[0], "CS", cs.estimate)
print(lp.tidy())
assert abs(g2s.coef().iloc[0] - truth) < 0.5 and abs(cs.estimate - truth) < 0.5
print("OK did")
