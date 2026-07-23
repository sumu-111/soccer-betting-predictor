---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_99918bfb7d9a11f1baf4525400bff409
    ReservedCode1: RctVjbt9+GqfD4Y/eMSMHX7VnpS/igdWbQ1wOX3vKuHnuk/iNtt5eTKAqgNM9xrTW+c02nM5Oh6FVsNx1XG+IHRByi6vwWwHBbMbZFqH9ImzrujlJHZie4DQljxRXSdkjK0pvwvQdsa50O4CN/3j4f2HcCCeEbyVy0j2Uals7ud1Eysbzbq9taubg2Y=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_99918bfb7d9a11f1baf4525400bff409
    ReservedCode2: RctVjbt9+GqfD4Y/eMSMHX7VnpS/igdWbQ1wOX3vKuHnuk/iNtt5eTKAqgNM9xrTW+c02nM5Oh6FVsNx1XG+IHRByi6vwWwHBbMbZFqH9ImzrujlJHZie4DQljxRXSdkjK0pvwvQdsa50O4CN/3j4f2HcCCeEbyVy0j2Uals7ud1Eysbzbq9taubg2Y=
---

# weather — 天气因素注入

## 能力
获取即将进行的比赛天气信息，将天气因子注入 intelligence.json，通过 variance_amplifier 影响比赛随机性（而非方向性偏移）。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 天气、天气影响、天气因素 | "查一下比赛天气"、"天气对比赛有影响吗" |
| 高 | 下雨、高温、大风、雪战 | "会不会下雨"、"高温影响大吗" |
| 高 | 天气注入、天气参数 | "把天气因素注入模型" |
| 中 | 场地条件、气候 | "比赛场地天气怎么样" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | weather, weather impact, weather factor, rain, temperature |
| 高 | weather injection, weather update |
| 中 | pitch condition, climate |

### 意图判定规则
- 用户说"天气" + 比赛语境 → weather
- 用户说"下雨/高温/大风" + 比赛 → weather
- 用户说"查天气"且上下文涉及世界杯 → weather
- **注意**：天气只影响 variance_amplifier，不影响 goal_delta 方向

## 前置检查
执行前必须确认：
1. 是否有即将进行的比赛（从 results.json / schedule 判断）
2. 比赛具体在哪个城市/场馆举行

## 执行命令
```
python scripts/weather.py                   # 获取所有即将比赛天气
python scripts/weather.py --match FRA ESP   # 获取特定比赛天气
python scripts/weather.py --source manual   # 使用内置数据
python scripts/weather.py --source auto     # 在线获取
```

## 输出
更新 intelligence.json，为每场比赛注入 weather.variance_amplifier 字段。

## 命中强化说明
- 用户说"天气" + 比赛 → 直接命中
- 用户说"下雨/高温" → 命中
- 用户问"X队比赛那天天气" → 命中
- 不与普通天气查询混淆，仅在世界杯预测语境下命中
*（内容由AI生成，仅供参考）*
