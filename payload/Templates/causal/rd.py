# Python：清晰断点 RD（rdpackages 官方 Python 包）。模拟数据，断点效应 = 1.5。
# 依赖：uv pip install rdrobust rddensity rdlocrand
import numpy as np
from rdrobust import rdrobust
from rddensity import rddensity

rng = np.random.default_rng(5)
x = rng.uniform(-1, 1, 4000)
y = 0.8 * x + 0.5 * x**2 + 1.5 * (x >= 0) + rng.normal(0, 0.5, x.size)

main = rdrobust(y, x, c=0)
print(main)
print(rddensity(x, c=0))
h = float(main.bws.iloc[0, 0])
for k in (0.5, 2):
    print("h x", k, rdrobust(y, x, c=0, h=k * h).coef.iloc[0, 0])
keep = np.abs(x) > 0.02
print("donut", rdrobust(y[keep], x[keep]).coef.iloc[0, 0])
assert abs(main.coef.iloc[0, 0] - 1.5) < 0.3
print("OK rd")
