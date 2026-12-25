# Python：合成 DID / 合成控制 / 增广合成控制（StatsPAI）。模拟数据，真实效应 = 4。
# 依赖：uv pip install statspai
import numpy as np, pandas as pd, statspai as sp

rng = np.random.default_rng(6)
N, TT, T0 = 30, 30, 20
f = np.cumsum(rng.normal(0.3, 0.5, TT))
lam = np.r_[0.8, rng.uniform(0.2, 1.4, N - 1)]
df = pd.DataFrame({"id": np.repeat(np.arange(1, N + 1), TT), "t": np.tile(np.arange(1, TT + 1), N)})
df["y"] = 10 + lam[df.id - 1] * f[df.t - 1] + 4 * ((df.id == 1) & (df.t > T0)) + rng.normal(0, 0.3, len(df))

kw = dict(outcome="y", unit="id", time="t", treated_unit=1, treatment_time=T0 + 1)
res = {"sdid": sp.sdid(df, seed=6, **kw), "sc": sp.synth(df, **kw), "ascm": sp.augsynth(df, **kw)}
for k, r in res.items():
    print(k, r.estimate)
assert all(abs(r.estimate - 4) < 1.5 for r in res.values())
print("OK synth")
