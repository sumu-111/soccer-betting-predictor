---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 72c3809ef190e42ccac0819594be7524_979c56a77d9a11f1938f5254006c9bbf
    ReservedCode1: 44HB6GPjTeiyQ3+Oa4FmCugeoLOBDJTRLzUjzV7w+tj+3NmpjDG1NPykq1yC/t2u0DhoMWvcrJCQhCzTkRmdjFHk+lcsIr+76jqvAQZkLgeZMPShzHOAjMrgzkHA+/x01o7HIVHTGt3clX+oirhtzZ7SjAfTzqRZL4foDGgaZwJnWjg9TA06z+uYbU8=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 72c3809ef190e42ccac0819594be7524_979c56a77d9a11f1938f5254006c9bbf
    ReservedCode2: 44HB6GPjTeiyQ3+Oa4FmCugeoLOBDJTRLzUjzV7w+tj+3NmpjDG1NPykq1yC/t2u0DhoMWvcrJCQhCzTkRmdjFHk+lcsIr+76jqvAQZkLgeZMPShzHOAjMrgzkHA+/x01o7HIVHTGt3clX+oirhtzZ7SjAfTzqRZL4foDGgaZwJnWjg9TA06z+uYbU8=
---

# elo-update — 赛后Elo修正

## 能力
基于实际比赛结果（results.json）修正各队 Elo 评分，校准后续预测精度。支持增量修正、重置、预览模式。

## 触发关键词（按优先级排序）

### 中文触发词
| 优先级 | 触发词 | 示例用户说的 |
|--------|--------|------------|
| 高 | 更新Elo、修正Elo、Elo更新 | "更新一下Elo"、"修正Elo评分" |
| 高 | 赛后修正、结果回写、写入结果 | "比赛结果写进去"、"把赛果更新到模型" |
| 高 | 刷新评分、更新评分 | "刷新球队评分" |
| 中 | 录入赛果、更新赛果 | "把这场的比分录入进去" |

### 英文触发词
| 优先级 | 触发词 |
|--------|--------|
| 高 | elo update, update ratings, update elo |
| 高 | post-match update, apply results |
| 中 | refresh ratings, recalculate elo |

### 意图判定规则
- 用户说"更新/修正/刷新" + "Elo/评分/排名" → elo_update
- 用户说"把结果写进去" → elo_update（需先确保 results.json 已更新）
- 用户说"比赛结束了更新数据" → elo_update
- **重要流程**：赛后完整流程 = 先更新 results.json → 再运行 elo_update → 可选运行 calibrate

## 前置检查
执行前必须确认：
1. results.json 中是否有未处理的新比赛（通过 elo_updated.json 对比）
2. 新结果的比分和进球时间线是否完整

## 执行命令
```
python scripts/elo_update.py              # 修正所有未处理的比赛
python scripts/elo_update.py --dry-run    # 仅预览，不实际写入
python scripts/elo_update.py --reset      # 重置修正记录，重新修正全部
```

## 输出
终端输出每场修正的 Elo 变化量，并更新 teams.json (live) 和 elo_updated.json。

## 命中强化说明
- 用户说"更新Elo/评分" → 直接命中
- 用户说"赛后"、"结果出来" → 关联命中（需确认是否先更新 results.json）
- 注意：单纯"录入比分"不等于 elo_update，那是修改 results.json 的操作
*（内容由AI生成，仅供参考）*
