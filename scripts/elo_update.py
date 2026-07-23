#!/usr/bin/env python3
"""
Elo 反馈修正脚本（校准版）
基于校准后的最优参数，使用实际比赛结果更新各队 Elo 评分。

用法:
  python scripts/elo_update.py              # 修正全部未处理的比赛
  python scripts/elo_update.py --reset      # 重置修正记录（重新修正）
  python scripts/elo_update.py --dry-run    # 仅预览，不实际写入
"""

import json
import os
import sys
from datetime import datetime
from copy import deepcopy

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS_PATH = os.path.join(SKILL_DIR, "data", "live", "teams.json")
RESULTS_PATH = os.path.join(SKILL_DIR, "data", "live", "results.json")
TRACKER_PATH = os.path.join(SKILL_DIR, "data", "live", "elo_updated.json")


def load_data():
    with open(TEAMS_PATH, "r", encoding="utf-8") as f:
        teams_data = json.load(f)
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        results_data = json.load(f)
    return teams_data, results_data


def load_tracker():
    if os.path.exists(TRACKER_PATH):
        with open(TRACKER_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"updated_match_ids": [], "updates": []}


def save_tracker(tracker):
    os.makedirs(os.path.dirname(TRACKER_PATH), exist_ok=True)
    with open(TRACKER_PATH, "w", encoding="utf-8") as f:
        json.dump(tracker, f, indent=2, ensure_ascii=False)


def get_k_factor(stage):
    if stage in ("R16", "QF", "SF", "FINAL", "3RD"):
        return 40
    return 32


def expected_score(elo_a, elo_b, host_a=False, host_b=False, home_adv=75, elo_scale=300):
    ra = elo_a + (home_adv if host_a else 0)
    rb = elo_b + (home_adv if host_b else 0)
    return 1.0 / (1.0 + 10 ** ((rb - ra) / elo_scale))


def actual_outcome(hg, ag):
    if hg > ag:
        return 1.0
    elif hg < ag:
        return 0.0
    return 0.5


def generate_match_id(m):
    return f"{m['stage']}_{m['home']}_{m['away']}_{m['hg']}_{m['ag']}"


def main():
    reset = "--reset" in sys.argv
    dry_run = "--dry-run" in sys.argv

    teams_data, results_data = load_data()
    teams = teams_data["teams"]
    tracker = load_tracker()

    # 读取校准参数（如果存在）
    home_adv = teams_data.get("_meta", {}).get("calibrated_home_adv", 75)
    elo_scale = teams_data.get("_meta", {}).get("calibrated_elo_scale", 300)

    if reset:
        tracker = {"updated_match_ids": [], "updates": []}
        save_tracker(tracker)
        print("  修正记录已重置。")
        return

    matches = results_data["matches"]
    updated_ids = set(tracker["updated_match_ids"])

    new_updates = []
    total_delta = {}

    for i, m in enumerate(matches):
        mid = generate_match_id(m)
        if mid in updated_ids:
            continue

        home = m["home"]
        away = m["away"]
        stage = m.get("stage", "GROUP")

        if home not in teams or away not in teams:
            print(f"  跳过 {home} vs {away}: 球队数据缺失")
            continue

        elo_home = teams[home]["elo"]
        elo_away = teams[away]["elo"]
        host_home = teams[home].get("host", False)
        host_away = teams[away].get("host", False)

        exp = expected_score(elo_home, elo_away, host_home, host_away, home_adv, elo_scale)
        actual = actual_outcome(m["hg"], m["ag"])
        k = get_k_factor(stage)

        delta = k * (actual - exp)
        new_elo_home = round(elo_home + delta)
        new_elo_away = round(elo_away - delta)

        if not dry_run:
            teams[home]["elo"] = new_elo_home
            teams[away]["elo"] = new_elo_away

        update = {
            "match_id": mid,
            "stage": stage,
            "home": home,
            "away": away,
            "score": f"{m['hg']}-{m['ag']}",
            "home_elo_before": elo_home,
            "away_elo_before": elo_away,
            "home_expected": round(exp, 4),
            "home_actual": actual,
            "delta": round(delta, 2),
            "home_elo_after": new_elo_home,
            "away_elo_after": new_elo_away,
        }
        new_updates.append(update)

        total_delta[home] = total_delta.get(home, 0) + delta
        total_delta[away] = total_delta.get(away, 0) - delta

    if dry_run:
        print(f"\n  [DRY RUN] 将处理 {len(new_updates)} 场比赛，不写入数据")
        for u in new_updates[:10]:
            print(f"  {u['home']} {u['score']} {u['away']}  "
                  f"Elo: {u['home_elo_before']} -> {u['home_elo_after']} | "
                  f"{u['away_elo_before']} -> {u['away_elo_after']}  "
                  f"(Δ={u['delta']:+.1f})")
        if len(new_updates) > 10:
            print(f"  ... 还有 {len(new_updates)-10} 场")
        return

    # 写入
    if new_updates:
        tracker["updated_match_ids"] = list(updated_ids) + [u["match_id"] for u in new_updates]
        tracker["updates"].extend(new_updates)
        tracker["last_updated"] = datetime.now().isoformat()

        save_tracker(tracker)

        with open(TEAMS_PATH, "w", encoding="utf-8") as f:
            json.dump(teams_data, f, indent=2, ensure_ascii=False)

    # 汇总报告
    print(f"\n  Elo 修正完成（校准参数: home_adv={home_adv}, elo_scale={elo_scale}）")
    print(f"  {'='*65}")
    print(f"  处理比赛: {len(new_updates)} 场")
    print(f"  累计处理: {len(tracker['updated_match_ids'])} 场")
    print()

    # 按 Elo 变化绝对值排序 Top15
    sorted_delta = sorted(total_delta.items(), key=lambda x: abs(x[1]), reverse=True)
    print(f"  Elo 变动最大球队 (Top 15):")
    print(f"  {'排名':<4} {'球队':<6} {'变动':>8} {'修正后 Elo':>10}")
    print(f"  {'-'*32}")
    for rank, (code, delta_sum) in enumerate(sorted_delta[:15], 1):
        print(f"  {rank:<4} {code:<6} {delta_sum:>+8.1f} {teams[code]['elo']:>10}")

    # 赢家/输家
    winners = [(c, d) for c, d in sorted_delta if d > 0]
    losers = [(c, d) for c, d in sorted_delta if d < 0]
    print(f"\n  累计: {len(winners)} 队 Elo 上升, {len(losers)} 队 Elo 下降")

    # Top 5 修正案例展示
    print(f"\n  修正案例 (按 |Δ| 排序前5):")
    interesting = sorted(new_updates, key=lambda u: abs(u["delta"]), reverse=True)[:5]
    for u in interesting:
        upset = "爆冷" if abs(u["delta"]) > 20 else ""
        print(f"  {u['home']} {u['score']} {u['away']}  |  "
              f"预期胜率: {u['home_expected']:.1%} → 实际: {u['home_actual']:.0f}  |  "
              f"{u['home']} {u['home_elo_before']}→{u['home_elo_after']} "
              f"({u['delta']:+.1f})  {upset}")

    print(f"\n  teams.json 已更新")


if __name__ == "__main__":
    main()
