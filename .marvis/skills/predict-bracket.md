---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_96ffda8e7d9a11f1baf4525400bff409
    ReservedCode1: lKWRBibRTpQtdY9/GlsyrH5MZpd52ILFEbaxDEJmPJAO0uPwgL5g5fg8510deAtE/kmzqZOErONwgaQaV9O3D9sov4LNaXoLjgarwI8jGHvCE7xTIBRduCZUZ70vHT2gl72z0sbmNPRMzxx9Wyiht3JBap7/eBcjBNFfI6sKNJbqTT2rWJi8ew3w2ME=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_96ffda8e7d9a11f1baf4525400bff409
    ReservedCode2: lKWRBibRTpQtdY9/GlsyrH5MZpd52ILFEbaxDEJmPJAO0uPwgL5g5fg8510deAtE/kmzqZOErONwgaQaV9O3D9sov4LNaXoLjgarwI8jGHvCE7xTIBRduCZUZ70vHT2gl72z0sbmNPRMzxx9Wyiht3JBap7/eBcjBNFfI6sKNJbqTT2rWJi8ew3w2ME=
---

# predict bracket — 淘汰赛对阵模拟

## 能力
对淘汰赛对阵表进行一次随机抽样模拟，输出从32强到决赛的完整对阵走势，展示每一轮的比分和晋级情况。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 对阵表、对阵图、淘汰赛对阵、淘汰赛抽签 | "看看淘汰赛对阵表"、"淘汰赛对阵图" |
| 高 | 完整对阵、全部对阵、抽签结果 | "完整对阵预测"、"模拟一下淘汰赛抽签" |
| 高 | 走势、淘汰赛走势 | "淘汰赛走势预测" |
| 中 | 模拟淘汰赛、蒙一把、模拟一次 | "模拟一次淘汰赛"、"蒙一把淘汰赛" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | bracket, knockout bracket, tournament bracket |
| 高 | full bracket simulation, bracket prediction |

### 意图判定规则
- 用户提到"对阵表/对阵图/完整对阵" → bracket
- 用户说"模拟一次淘汰赛" → bracket
- 与 champion 的区别：bracket 输出具体每轮对阵和比分，champion 输出概率排行
- 与 route 的区别：bracket 是全局单次模拟，route 是单队多轮概率

## 前置检查
执行前必须确认：
1. 小组赛已结束，淘汰赛对阵已形成
2. teams.json (live) 已包含最新 Elo 分值

## 执行命令
```
python scripts/predict.py bracket [--json] [--seed N]
```

## 输出结构（JSON模式）
```json
{
  "rounds": [
    ["R32", [["A1", "B2", 2, 0, "A1"], ...]],
    ["R16", [...]],
    ["QF", [...]],
    ["SF", [...]],
    ["F", [["ESP", "FRA", 2, 1, "ESP"]]]
  ],
  "champion": "ESP",
  "notes": ["单次模拟仅供路径展示，不代表最高概率路径。"],
  "model_version": "2026.6"
}
```

## 命中强化说明
- 用户说"对阵表"、"对阵图"、"淘汰赛对阵" → 直接命中
- 用户说"模拟一次" + 淘汰赛语境 → 命中
- 与 champion 的区分：bracket 要求展示具体对阵和比分，champion 只需要概率排行
*（内容由AI生成，仅供参考）*
