---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_9a373b957d9a11f1938f5254006c9bbf
    ReservedCode1: 9EI0wTG6XQ2I4r8ZF6wC+FL7nYNMXGyhC6dv/dlldnqugK91WzWM/50/b2Pjgwa10b+FxZpA2up8x1Cl/oydj4vfBSI0M8sCZbmEML8uCRKGTecqbETENYyFt7UEHb3Fj4LSnDc1B/PzIEL+2DWTntk5eiBixZC0T60ZoKrkEjEwsn4A3EbIn2D2/rY=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_9a373b957d9a11f1938f5254006c9bbf
    ReservedCode2: 9EI0wTG6XQ2I4r8ZF6wC+FL7nYNMXGyhC6dv/dlldnqugK91WzWM/50/b2Pjgwa10b+FxZpA2up8x1Cl/oydj4vfBSI0M8sCZbmEML8uCRKGTecqbETENYyFt7UEHb3Fj4LSnDc1B/PzIEL+2DWTntk5eiBixZC0T60ZoKrkEjEwsn4A3EbIn2D2/rY=
---

# World Cup Prediction — Skill Routing Index

## 总则

每次收到用户的预测相关请求时，必须遵循以下三步流程：

```
用户输入 → Step 1: 意图分类 → Step 2: 匹配 Skill → Step 3: 执行并展示
```

## Step 1: 意图分类决策树

```
用户输入
  │
  ├─ 提到两支具体球队？ ────→ predict/match 单场预测
  │   └─ 是淘汰赛？ → 自动加 --knockout
  │
  ├─ 提到单支球队 + "路线/路径/赛程/走多远"？ → predict/route 晋级路线
  │
  ├─ 提到小组字母(A-L) + "出线/形势/排名"？ → predict/group 小组分析
  │
  ├─ 提到"冠军/夺冠/决赛/四强"且无具体球队？ → predict/champion 冠军预测
  │
  ├─ 提到"对阵表/对阵图/模拟淘汰赛"？ → predict/bracket 对阵模拟
  │
  ├─ 提到"更新/修正 Elo/评分" 或 "赛后修正"？ → elo-update
  │
  ├─ 提到"校准/调参/优化 模型/参数"？ → calibrate
  │
  ├─ 提到"回测/评估/准确率/Brier"？ → benchmark
  │
  ├─ 提到"天气"（世界杯语境）？ → weather
  │
  └─ 模糊/复合意图？ → 按最贴近的关键词匹配
```

## Step 2: Skill 匹配表

| 用户意图关键词 | 命中 Skill | 脚本命令 |
|---------------|-----------|---------|
| 预测两队比分、谁会赢、单场胜负、半场预测、点球、晋级 | predict/match | `predict.py match A B --knockout --json` |
| 小组出线、X组形势、小组积分 | predict/group | `predict.py group X --json` |
| 冠军、夺冠、决赛、四强、夺冠概率 | predict/champion | `predict.py champion --json` |
| 晋级路线、淘汰赛路径、X队下一轮打谁 | predict/route | `predict.py route X --json` |
| 对阵表、对阵图、模拟淘汰赛 | predict/bracket | `predict.py bracket --json` |
| 更新Elo、刷新评分、赛后修正 | elo-update | `elo_update.py` |
| 参数校准、调参、网格搜索 | calibrate | `calibrate.py --quick` |
| 模型回测、准确率、Brier、版本对比 | benchmark | `benchmark.py` |
| 天气影响、下雨高温 | weather | `weather.py` |

## Step 3: 执行规则

1. **赛前情报优先**：预测任务执行前，必须检查 intelligence.json 是否有待注入的情报（伤病、阵容、战术等）。如有新情报，先 web_search 搜集 → 更新 intelligence.json → 再运行预测。

2. **淘汰赛自动检测**：match 预测时，根据 results.json 判断该对阵是否为淘汰赛阶段，自动加 --knockout。

3. **情报注入指南**：
   - 伤病/停赛 → 在 intelligence.json 中调整对应球队的 goal_delta（负值削弱进攻）
   - 战术/状态 → 在 intelligence.json 的 factors 字段中标注
   - weather.py 已自动处理天气 → 注入 variance_amplifier

4. **结果展示**：预测结果优先使用 --json 模式输出，便于 Agent 提取数据生成结构化展示（表格/卡片）。

## 模糊意图消歧参考

| 用户说的 | 可能命中的 Skill | 判定逻辑 |
|---------|----------------|---------|
| "法国能夺冠吗" | champion vs route | 若用户关注"法国 vs 其他队"→ champion；若关注"法国怎么打"→ route |
| "预测淘汰赛" | bracket vs champion | "对阵表/走势" → bracket；"冠军是谁" → champion |
| "X队怎么样" | match vs route | 有对手 → match；无对手 + "能走多远" → route |
| "比分预测" | match | 默认单场，除非明确说"所有比赛" |
| "更新数据" | elo-update vs results.json | "Elo/评分" → elo-update；"比分/赛果" → 先更新 results.json |
*（内容由AI生成，仅供参考）*
