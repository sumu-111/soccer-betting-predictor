---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_9651cbde7d9a11f1baf4525400bff409
    ReservedCode1: KfTutGSCiXU3OrZM3gewqFP9n1NkPO7QNLVYUdlpS1mY4uVyKkBm/MxyuJcACHydQ0sJCn5T2ESFGy9k5Pw/i9z2g7zrYGMVngr1uh1g09hYQTdjyg49ydtFYe4JKHSsDmgUzpQdEXdggxo860ocjkOnxJkY2p+UAmvRopupdB1fNDPDAfjgF2dwXzM=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_9651cbde7d9a11f1baf4525400bff409
    ReservedCode2: KfTutGSCiXU3OrZM3gewqFP9n1NkPO7QNLVYUdlpS1mY4uVyKkBm/MxyuJcACHydQ0sJCn5T2ESFGy9k5Pw/i9z2g7zrYGMVngr1uh1g09hYQTdjyg49ydtFYe4JKHSsDmgUzpQdEXdggxo860ocjkOnxJkY2p+UAmvRopupdB1fNDPDAfjgF2dwXzM=
---

# predict route — 球队晋级路线预测

## 能力
针对指定一支球队，蒙特卡洛模拟其淘汰赛路径，输出各轮潜在对手概率和最终成绩分布（夺冠/决赛/四强/八强/十六强/三十二强概率）。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 晋级路线、晋级路径、淘汰赛路径、赛程 | "法国晋级路线"、"阿根廷淘汰赛路径" |
| 高 | 某队 + 对手/会遇到/碰谁/打谁 | "法国下一轮打谁"、"巴西半决赛可能碰谁" |
| 高 | 赛程预测、淘汰赛对手、潜在对手 | "西班牙淘汰赛对手预测" |
| 中 | 某队 + 能走多远/能进几强 | "德国能走多远"、"英格兰能进决赛吗" |
| 中 | 某队 + 最终成绩 | "阿根廷最终成绩预测" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | route, path, bracket path, who will X face |
| 高 | knockout path, next opponent, potential opponent |
| 中 | how far can X go, X's journey |

### 意图判定规则
- 用户指定一支球队 + "路线/路径/赛程" → route 预测
- 用户问"X队下一轮打谁" → route 预测
- 用户问"X队能走多远" → route 预测
- **重要区分**：用户只问"X能夺冠吗"不加"路线" → 优先 predict match 或 champion；若加了"路径"则命中 route
- 与 champion 的区别：champion 是全局排行，route 是单队多轮路径

## 前置检查
执行前必须确认：
1. 目标球队代码或名称是否有效
2. 该队是否已晋级淘汰赛（从 results.json 判断）
3. 是否有赛前情报需要更新 intelligence.json

## 执行命令
```
python scripts/predict.py route <TEAM> [--json] [--sims N]
```

## 输出结构（JSON模式）
```json
{
  "team": "FRA",
  "stages": {
    "R32": {"opponents": [{"team": "PER", "prob": 0.42}, ...]},
    "R16": {"opponents": [...]},
    "QF": {"opponents": [...]},
    "SF": {"opponents": [...]},
    "F": {"opponents": [...]}
  },
  "finish_distribution": {
    "champion": 0.18, "final": 0.12, "semifinal": 0.18,
    "quarterfinal": 0.22, "r16": 0.18, "r32": 0.12
  },
  "model_version": "2026.6"
}
```

## 命中强化说明
- 用户说"XX路线"、"XX路径"、"XX赛程" → 直接命中
- 用户说"XX下一轮打谁"、"XX半决赛碰谁" → 命中
- 用户说"XX能走多远" → 命中
- 与 match 的区分：route 关注多轮路径，match 关注单场
- 与 champion 的区分：route 单队路径，champion 全局排行
*（内容由AI生成，仅供参考）*
