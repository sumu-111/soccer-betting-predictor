---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_983951397d9a11f1baf4525400bff409
    ReservedCode1: RHuiSehy1PqfHpZW+0GBDoolrZfCBJk+CgZeS2ACEezE2twfqWCxWctlTAioyUPqRJi0f0vXBPw+m4McPmPw+r+S0DPvfW5qW4lXeaEAIYmvWesdNLZFaFwgndNrDs4hxi/6/p7vNaSjbivnvpmuZFOwddG4K+yz9//z3CAAh9xALh0jNTsGuy7QxPI=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_983951397d9a11f1baf4525400bff409
    ReservedCode2: RHuiSehy1PqfHpZW+0GBDoolrZfCBJk+CgZeS2ACEezE2twfqWCxWctlTAioyUPqRJi0f0vXBPw+m4McPmPw+r+S0DPvfW5qW4lXeaEAIYmvWesdNLZFaFwgndNrDs4hxi/6/p7vNaSjbivnvpmuZFOwddG4K+yz9//z3CAAh9xALh0jNTsGuy7QxPI=
---

# calibrate — 模型参数校准

## 能力
基于已有真实赛果反向校准模型参数（avg_goals / sup_scale / home_adv / shrink），通过网格搜索找到最优参数组合，提升预测精度。支持自动写入 predict.py。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 校准、参数校准、调参 | "校准一下模型"、"模型参数校准" |
| 高 | 优化参数、调优 | "优化预测参数"、"参数调优" |
| 高 | 网格搜索、grid search | "跑一次网格搜索" |
| 中 | 模型不准了、预测不准、需要校准 | "最近预测不准，校准一下" |
| 中 | 提升准确率、降低误差 | "怎么提升Brier score" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | calibrate, calibration, parameter tuning, grid search |
| 中 | improve accuracy, reduce error, parameter optimization |

### 意图判定规则
- 用户说"校准/调参/优化" + "模型/参数" → calibrate
- 用户说"预测不准" → 建议校准
- 用户说"网格搜索" → calibrate
- **重要前置**：校准前需确认 results.json 已有足够数据（至少20+场比赛）

## 前置检查
执行前必须确认：
1. results.json 中比赛数量是否 ≥ 20场
2. teams.json (live) 是否包含最新 Elo 分值
3. 赛后应先用 elo_update 更新 Elo，再校准

## 执行命令
```
python scripts/calibrate.py              # 全量校准，输出最优参数
python scripts/calibrate.py --quick      # 快速粗粒度搜索
python scripts/calibrate.py --apply      # 校准后写入 predict.py 常量
python scripts/calibrate.py --report     # 仅输出详细报告
```

## 输出
网格搜索结果，包含各参数组合的 Brier Score / 方向准确率 / 平均误差，推荐最优参数组。

## 命中强化说明
- 用户说"校准模型" → 直接命中
- 用户说"参数不准" → 命中
- 用户说"模型需要优化" → 命中
- 校准后应提醒用户使用 --apply 写入参数
*（内容由AI生成，仅供参考）*
