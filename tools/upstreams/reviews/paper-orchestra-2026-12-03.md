# paper-orchestra 审计 2026-12-03

- 范围：d9bae997 → 290527df（4 条提交，含 PR #27 合并，无 release）。看了提交说明与改动文件清单（utils/common_utils.py、gemini_utils.py、openai_utils.py）；没有逐行读代码。
- 许可：Apache-2.0；只借设计模式，原生重写

| 设计 | 上游出处 | 结论 | 理由 | ERC 落点 | 测试锚点 |
|---|---|---|---|---|---|
| 按扩展名声明发给模型的图片 MIME 类型 | e584b057、d87fd338、1e4dc2d1 utils/*_utils.py | REJECT | 只涉及外部 LLM 接口的请求构造，清单已排除（provider_and_env）；ERC 不调用模型接口 | 无 | 不采用，无 |

- 未决：无。已采纳的 autorater-checks 不受本次变更影响。
