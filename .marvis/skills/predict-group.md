---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_9512c7397d9a11f1938f5254006c9bbf
    ReservedCode1: TB/1uNgQatWETzNY6qN4p1dnr+86J5V0SBqFi6cEHHG6hywzTFs1eUVaN9uL1k244Kc1sMHclnEXKiNRlePv3UJNfnc19k5eOfZxogUjhYI1RdaJDrGDSw+dJUKdyWf/mGxPcQjMj4jcXcHIqB/um3CNRve+GZ1JsCIrcpHTLY8YZNNCnv4UovCmcPY=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_9512c7397d9a11f1938f5254006c9bbf
    ReservedCode2: TB/1uNgQatWETzNY6qN4p1dnr+86J5V0SBqFi6cEHHG6hywzTFs1eUVaN9uL1k244Kc1sMHclnEXKiNRlePv3UJNfnc19k5eOfZxogUjhYI1RdaJDrGDSw+dJUKdyWf/mGxPcQjMj4jcXcHIqB/um3CNRve+GZ1JsCIrcpHTLY8YZNNCnv4UovCmcPY=
---

# predict group — 小组赛分析

## 能力
对指定小组（A-L）进行小组赛出线形势分析，输出各队晋级32强/小组头名概率、模拟最终积分榜。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 小组、小组赛、小组出线、小组形势 | "C组出线形势"、"看看B组" |
| 高 | 某个小组字母（A-L）+ 分析/形势/预测 | "A组分析"、"D组谁能出线" |
| 高 | 出线、晋级32强、小组头名 | "法国那个组谁能出线"、"X组头名是谁" |
| 中 | 小组积分、小组排名 | "B组积分榜"、"看看各小组排名" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | group stage, group A-L, group standings, group table |
| 高 | who advances from group, group winner, round of 32 |

### 意图判定规则
- 用户提到单一小组字母（A-L单独出现）→ 小组分析
- 用户说"X组" → 小组分析
- 用户问"某队在的小组" → 小组分析（需先查找该队所在小组）
- 用户问"所有小组" → 逐个分析各小组（非 champion/route）

## 前置检查
执行前必须确认：
1. 目标小组字母是否有效（A-L）
2. 该小组比赛是否已完赛（从 results.json 检查）；若已完赛，输出实际结果而非预测

## 执行命令
```
python scripts/predict.py group <LETTER> [--json] [--sims N]
```

## 输出结构（JSON模式）
```json
{
  "group": "C",
  "teams": ["FRA", "DEN", "PER", "IRQ"],
  "advancement": [
    {"team": "FRA", "r32_prob": 0.95, "top_prob": 0.72},
    ...
  ],
  "simulated_table": [
    {"team": "FRA", "pts": 9, "w": 3, "d": 0, "l": 0, "gf": 8, "ga": 1},
    ...
  ],
  "model_version": "2026.6"
}
```

## 命中强化说明
- 用户问题中出现单个大写字母（A-L）+ "组"/"小组" → 直接命中
- 用户说"看看某组" → 命中
- 用户说"各组出线" → 需要逐组分析，属于本 skill 的批量调用场景
*（内容由AI生成，仅供参考）*
