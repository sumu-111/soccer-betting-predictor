---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_940fd24f7d9a11f1938f5254006c9bbf
    ReservedCode1: M8eSOHJwbcjIDS1r8Q7TYrgbSLG/cMhEjcwIcbEBIX605OvDaf2IJvmuO4QOkH9+1kH+W2qYPfmMXxI7XYQxnFfWuT7oQO5V6sYoJsHUPhyxcIAFDJsI8FPAMeiy+LAybLlsq7WKWSP4d4LgKnFji4S+H2HN7Tm8f/H41jR64tbN8wAtG6wwNzl1J/I=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_940fd24f7d9a11f1938f5254006c9bbf
    ReservedCode2: M8eSOHJwbcjIDS1r8Q7TYrgbSLG/cMhEjcwIcbEBIX605OvDaf2IJvmuO4QOkH9+1kH+W2qYPfmMXxI7XYQxnFfWuT7oQO5V6sYoJsHUPhyxcIAFDJsI8FPAMeiy+LAybLlsq7WKWSP4d4LgKnFji4S+H2HN7Tm8f/H41jR64tbN8wAtG6wwNzl1J/I=
---

# predict match — 单场预测

## 能力
对指定两队的单场比赛进行预测，输出胜平负概率、最可能比分、进球数分布。
淘汰赛模式下额外输出晋级概率、点球路径；同时输出上半场预测（半场胜平负概率 + 半场比分分布）。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 预测、比分、谁会赢、谁能赢、胜负 | "预测法国对西班牙"、"比分是多少"、"阿根廷能赢吗" |
| 高 | 单场、这场、这场球、这场比赛 | "这场球怎么看"、"这场比赛谁胜算大" |
| 高 | 两队对战、对阵、vs、VS | "法国 vs 比利时"、"法国对阵西班牙" |
| 高 | 淘汰赛、晋级、谁能晋级 | "法国能晋级吗"、"谁进四强"（当上下文为单场时） |
| 高 | 半场、上半场 | "上半场谁会领先"、"半场比分怎么样" |
| 中 | 某个球队 + 对方球队（成对出现） | "阿根廷踢巴西"、"德国打意大利" |
| 中 | 点球、加时 | "会不会踢到点球" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | predict match, who wins, scoreline, score prediction, win/loss/draw |
| 高 | FRA vs ESP, Argentina vs Brazil |
| 高 | knockout, advancement, who advances, penalty shootout |
| 高 | half-time, first half, HT |

### 意图判定规则
- 用户提到两支具体球队 → 单场预测
- 用户问"X队 vs Y队" → 单场预测
- 用户问"X能赢Y吗" → 单场预测
- 用户问"这场"且上下文中有明确对阵 → 单场预测
- 用户问"比分" → 单场预测（除非明确说是多场结果汇总）

## 前置检查
执行前必须确认：
1. 两队代码或名称是否有效（检查 teams.json 的 live 版本）
2. 是否为淘汰赛阶段（从 results.json 判断）→ 自动加 --knockout
3. 是否有赛前情报需要更新 intelligence.json（伤病、阵容、战术调整等）

## 执行命令
```
python scripts/predict.py match <TEAM_A> <TEAM_B> [--knockout] [--json] [--sims N] [--neutral]
```

## 输出结构（JSON模式）
```json
{
  "match": {"home": "...", "away": "...", "stage": "..."},
  "outcome": {"home_win": 0.xx, "draw": 0.xx, "away_win": 0.xx},
  "score_distribution": [[hg, ag, prob], ...],
  "goal_expectation": {"home": x.xx, "away": x.xx, "total": x.xx},
  "most_likely": ["X-Y", prob],
  "half_time": {                          // --knockout 时出现
    "outcome": {"home": 0.xx, "draw": 0.xx, "away": 0.xx},
    "score_distribution": [[hg, ag, prob], ...],
    "most_likely": ["X-Y", prob]
  },
  "advancement": {"home": 0.xx, "away": 0.xx},  // --knockout 时出现
  "penalty_conditional": 0.xx,                  // --knockout 时出现
  "model_version": "2026.6",
  "intelligence_applied": true
}
```

## 命中强化说明
- 当用户问题中同时出现 两支球队名 + 预测/胜负/比分/谁会赢 等词 → 直接命中本 skill
- 当用户说"预测一下XX"且上下文未指定范围 → 优先判断是否出现两队，是则命中本 skill
- 当用户说"预测淘汰赛"但未指定球队 → 不命中本 skill，应路由到 predict-champion 或 predict-bracket
- 当用户提到"上半场" + "预测" → 本 skill 已内置半场预测，直接命中
*（内容由AI生成，仅供参考）*
