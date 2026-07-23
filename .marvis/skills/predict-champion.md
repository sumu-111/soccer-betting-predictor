---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_95b443da7d9a11f1938f5254006c9bbf
    ReservedCode1: 6r3DROdfgX1MpO5TJMocxU3vYmFAqRMUiNv96fPxnltC44phh4o0TqRRSZQycQOjevtcQacQerbcItdtZTrGliWkmUENmUqylvGr422q9mEzPF30RhMv4r1REY2DbY18SgdgH212k5EomlAq47CRtMK2NEJim9E/r9yBfno9RHzLc7tTpzRRKmm6buM=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_95b443da7d9a11f1938f5254006c9bbf
    ReservedCode2: 6r3DROdfgX1MpO5TJMocxU3vYmFAqRMUiNv96fPxnltC44phh4o0TqRRSZQycQOjevtcQacQerbcItdtZTrGliWkmUENmUqylvGr422q9mEzPF30RhMv4r1REY2DbY18SgdgH212k5EomlAq47CRtMK2NEJim9E/r9yBfno9RHzLc7tTpzRRKmm6buM=
---

# predict champion — 冠军/决赛/四强预测

## 能力
蒙特卡洛模拟整个世界杯淘汰赛，输出所有球队的夺冠概率、进决赛概率、进四强概率排行。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 冠军、夺冠、谁能夺冠、谁会夺冠 | "谁最可能夺冠"、"冠军预测"、"哪队能拿冠军" |
| 高 | 决赛、进决赛 | "谁会进决赛"、"决赛对阵预测" |
| 高 | 四强、半决赛 | "四强预测"、"谁能进四强" |
| 高 | 夺冠概率、冠军赔率 | "夺冠概率排行"、"冠军赔率是多少" |
| 高 | 夺冠热门、冠军热门 | "夺冠热门有哪些" |
| 中 | 全部球队、各队、所有队 + 概率/预测 | "所有队的夺冠概率" |
| 中 | 世界杯冠军 | "2026世界杯冠军预测" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | champion, who wins the World Cup, champion odds, championship |
| 高 | final, who reaches the final, final prediction |
| 高 | semifinals, final four, top 4 |

### 意图判定规则
- 用户问"冠军是谁" → champion 预测
- 用户问"夺冠"且未指定球队 → champion 预测
- 用户问"决赛"且未指定球队 → champion 预测
- 用户问"四强/半决赛"且未指定球队 → champion 预测
- 用户问"排名" + "夺冠概率" → champion 预测
- **重要区分**：用户问"X队能夺冠吗" → 这是单队查询，优先 route 预测（检查该队晋级路径）；如果用户想要全量冠军排行，应提醒可执行 champion 命令

## 前置检查
执行前必须确认：
1. teams.json (live) 已包含最新 Elo 分值
2. results.json 已有足够真实赛果锁定（小组赛完成后效果最佳）

## 执行命令
```
python scripts/predict.py champion [--json] [--sims N]
```

## 输出结构（JSON模式）
```json
{
  "champion_odds": [
    {"team": "FRA", "code": "FRA", "champion": 0.18, "final": 0.30, "semifinal": 0.48, "elo": 2065.2},
    ...
  ],
  "top_contenders": 10,
  "model_version": "2026.6",
  "simulations": 10000
}
```

## 命中强化说明
- 用户说"冠军"、"夺冠"、"决赛"、"四强" → 高优先级命中
- 用户说"夺冠热门"、"冠军赔率"、"冠军预测" → 直接命中
- 与 route 的区别：champion 是全局排行，route 是单队路径
*（内容由AI生成，仅供参考）*
