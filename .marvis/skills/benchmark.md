---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_98e5439d7d9a11f1baf4525400bff409
    ReservedCode1: z6zl8c7CnsWqYUSS+0yOst2bPKiWAOjFDsx45i/QU61vn74wFhRcTJv9/RxjCE/HOa4j+rfxUUS78kxeZMhPn3c6sGr1U6ICdqdQMeNK4UptiWbo3ChypUQ0Fs0CfP7XkHDWyxJ6VoQb7kSk6Z/usvo0nMqEESQD1QLW0Svjq5mJupgnDIqXD0eXSG8=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_98e5439d7d9a11f1baf4525400bff409
    ReservedCode2: z6zl8c7CnsWqYUSS+0yOst2bPKiWAOjFDsx45i/QU61vn74wFhRcTJv9/RxjCE/HOa4j+rfxUUS78kxeZMhPn3c6sGr1U6ICdqdQMeNK4UptiWbo3ChypUQ0Fs0CfP7XkHDWyxJ6VoQb7kSk6Z/usvo0nMqEESQD1QLW0Svjq5mJupgnDIqXD0eXSG8=
---

# benchmark — 模型回测与评估

## 能力
对已结束的比赛进行回测，评估模型预测准确率（方向准确率、Brier Score、平均误差），支持多版本参数对比和详细案例分析。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 回测、评估、准确率、Brier | "回测一下模型"、"模型准确率多少" |
| 高 | 模型评估、效果评估 | "评估模型效果" |
| 高 | 对比版本、参数对比 | "对比一下新旧参数"、"哪个参数版本更好" |
| 中 | 案例分析、失误分析 | "看看预测失败的案例" |
| 中 | 预测准不准、模型行不行 | "这个模型到底准不准" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | benchmark, backtest, evaluation, accuracy |
| 高 | Brier score, model comparison, parameter comparison |
| 中 | case study, error analysis |

### 意图判定规则
- 用户说"回测/评估" + "模型" → benchmark
- 用户说"准确率/Brier" + 模型语境 → benchmark
- 用户说"对比参数版本" → benchmark --compare
- 用户说"预测准不准" → benchmark

## 前置检查
执行前必须确认：
1. results.json 中有足够的真实比赛数据
2. teams.json (live) 包含对应时刻的 Elo 分值

## 执行命令
```
python scripts/benchmark.py                   # 完整评估当前模型
python scripts/benchmark.py --stage GROUP     # 仅评估小组赛
python scripts/benchmark.py --compare         # 与历史参数版本对比
python scripts/benchmark.py --json            # 机器可读 JSON 输出
```

## 输出
各阶段准确率统计、Brier Score、方向准确率、成功/失败案例展示、参数版本对比表。

## 命中强化说明
- 用户说"回测模型" → 直接命中
- 用户说"准不准" + 模型语境 → 命中
- 用户说"对比版本" → 命中
- 与 calibrate 的区别：benchmark 是评估已有模型，calibrate 是搜索新参数
*（内容由AI生成，仅供参考）*
