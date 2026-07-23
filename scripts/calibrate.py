#!/usr/bin/env python3
"""
Elo 模型参数校准脚本 (v2)
直接对 predict.py 的泊松模型进行网格搜索，校准以下参数：
  - sup_scale   : Elo 分差 → 净胜球期望的换算系数（对应 predict.py 的 SUP_SCALE）
  - avg_goals   : 赛事单场平均总进球基线（对应 predict.py 的 AVG_GOALS）
  - home_adv    : 东道主单场进球加成（对应 predict.py 的 HOME_ADV）
  - shrink      : 概率向基线收缩强度（对应 predict.py 的 PROBABILITY_SHRINK）

用法:
  python scripts/calibrate.py              # 全量校准，输出最优参数
  python scripts/calibrate.py --apply      # 校准后写入 teams.json _meta + predict.py 常量
  python scripts/calibrate.py --report     # 仅输出详细报告
  python scripts/calibrate.py --quick      # 快速粗粒度搜索

注意：v2 对 predict.py 的泊松系统进行校准，与 v1 的 logistic 校准不同。
"""

import json
import math
import os
import sys
from datetime import datetime

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS_PATH = os.path.join(SKILL_DIR, "data", "live", "teams.json")
RESULTS_PATH = os.path.join(SKILL_DIR, "data", "live", "results.json")
REPORT_PATH = os.path.join(SKILL_DIR, "data", "live", "calibration_report.json")
PREDICT_PATH = os.path.join(SKILL_DIR, "scripts", "predict.py")

MIN_GOALS = 0.25
GOAL_CAP = 2.2
MAX_GOALS = 8
SHOCK_POINTS = [(-2.0, 0.0545), (-1.0, 0.2442), (0.0, 0.4026), (1.0, 0.2442), (2.0, 0.0545)]
NEUTRAL_OUTCOME = (0.36, 0.28, 0.36)


def load_data():
    with open(TEAMS_PATH, "r", encoding="utf-8") as f:
        teams_data = json.load(f)
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        results_data = json.load(f)
    return teams_data, teams_data["teams"], results_data["matches"]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def pmf(k, lam):
    return math.exp(-lam) * lam ** k / math.factorial(k)


def compute_probs(elo_home, elo_away, host_home, host_away,
                  avg_goals, sup_scale, home_adv, shrink, shock_sd):
    """泊松模型计算胜/平/负概率，与 predict.py 的 outcome_probs 完全一致。"""
    sup = clamp((elo_home - elo_away) / sup_scale, -GOAL_CAP, GOAL_CAP)
    la = avg_goals / 2 + sup / 2 + (home_adv if host_home else 0)
    lb = avg_goals / 2 - sup / 2 + (home_adv if host_away else 0)
    la, lb = max(MIN_GOALS, la), max(MIN_GOALS, lb)

    pw = pd = pl = 0.0
    for z, w in SHOCK_POINTS:
        sla = max(MIN_GOALS, la + z * shock_sd / 2)
        slb = max(MIN_GOALS, lb - z * shock_sd / 2)
        for i in range(MAX_GOALS + 1):
            for j in range(MAX_GOALS + 1):
                p = w * pmf(i, sla) * pmf(j, slb)
                if i > j:
                    pw += p
                elif i == j:
                    pd += p
                else:
                    pl += p

    total = pw + pd + pl
    if total > 0:
        pw, pd, pl = pw / total, pd / total, pl / total

    nw, nd, nl = NEUTRAL_OUTCOME
    pw = pw * (1 - shrink) + nw * shrink
    pd = pd * (1 - shrink) + nd * shrink
    pl = pl * (1 - shrink) + nl * shrink
    return pw, pd, pl


def actual_outcome_val(hg, ag):
    if hg > ag:
        return 1.0
    elif hg < ag:
        return 0.0
    return 0.5


def evaluate(teams, matches, avg_goals, sup_scale, home_adv, shrink, shock_sd=0.35):
    """计算 Brier Score 和方向准确率。"""
    brier_total = 0.0
    correct = 0
    n = 0
    for m in matches:
        if m.get("stage") != "GROUP":
            continue
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue
        host_h = teams[home].get("host", False)
        host_a = teams[away].get("host", False)
        pw, pd, pl = compute_probs(
            teams[home]["elo"], teams[away]["elo"],
            host_h, host_a,
            avg_goals, sup_scale, home_adv, shrink, shock_sd,
        )
        oval = actual_outcome_val(m["hg"], m["ag"])
        brier_total += (pw - oval) ** 2

        pred = "home" if pw > pd and pw > pl else ("draw" if pd > pl else "away")
        actual = "home" if m["hg"] > m["ag"] else ("draw" if m["hg"] == m["ag"] else "away")
        if pred == actual:
            correct += 1
        n += 1

    if n == 0:
        return 1.0, 0.0, 0
    return brier_total / n, correct / n, n


def calibrate(teams, matches, quick=False):
    """网格搜索最优泊松模型参数。"""
    if quick:
        # 粗粒度快速搜索
        sup_values = [70, 80, 90, 100, 110, 130, 150, 180]
        avg_values = [2.6, 2.8, 3.0, 3.2]
        ha_values = [0.22, 0.30, 0.40, 0.50]
        shrink_values = [0.0, 0.04, 0.08, 0.14]
        sd_values = [0.35]
    else:
        # 精细搜索
        sup_values = [70, 75, 80, 85, 90, 95, 100, 105, 110, 120, 140, 160, 180]
        avg_values = [2.6, 2.8, 3.0, 3.2, 3.4]
        ha_values = [0.10, 0.20, 0.30, 0.35, 0.40, 0.45, 0.50]
        shrink_values = [0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.14]
        sd_values = [0.25, 0.30, 0.35, 0.40]

    best_brier = float("inf")
    best_params = None
    all_results = []

    total = len(sup_values) * len(avg_values) * len(ha_values) * len(shrink_values) * len(sd_values)
    done = 0

    for sup_scale in sup_values:
        for avg_goals in avg_values:
            for home_adv in ha_values:
                for shrink in shrink_values:
                    for shock_sd in sd_values:
                        brier, acc, n = evaluate(teams, matches, avg_goals, sup_scale, home_adv, shrink, shock_sd)
                        done += 1
                        result = {
                            "sup_scale": sup_scale,
                            "avg_goals": avg_goals,
                            "home_adv": home_adv,
                            "shrink": shrink,
                            "shock_sd": shock_sd,
                            "brier": round(brier, 6),
                            "accuracy": round(acc, 4),
                            "n_matches": n,
                        }
                        all_results.append(result)
                        if brier < best_brier:
                            best_brier = brier
                            best_params = result

    return best_params, sorted(all_results, key=lambda x: x["brier"])


def patch_predict_py(best):
    """将校准结果直接写回 predict.py 的常量（仅更新数值，保留注释结构）。"""
    import re
    with open(PREDICT_PATH, "r", encoding="utf-8") as f:
        src = f.read()

    replacements = [
        (r"(AVG_GOALS\s*=\s*)\d+\.\d+", f"\\g<1>{best['avg_goals']}"),
        (r"(HOME_ADV\s*=\s*)\d+\.\d+", f"\\g<1>{best['home_adv']}"),
        (r"(SUP_SCALE\s*=\s*)\d+\.\d+", f"\\g<1>{float(best['sup_scale'])}"),
        (r"(PROBABILITY_SHRINK\s*=\s*)\d+\.\d+", f"\\g<1>{best['shrink']}"),
    ]
    for pattern, repl in replacements:
        src = re.sub(pattern, repl, src)

    with open(PREDICT_PATH, "w", encoding="utf-8") as f:
        f.write(src)


def main():
    apply_flag = "--apply" in sys.argv
    quick_flag = "--quick" in sys.argv

    teams_data, teams, matches = load_data()
    group_matches = [m for m in matches if m.get("stage") == "GROUP"]
    total_goals = sum(m["hg"] + m["ag"] for m in group_matches)
    actual_avg = total_goals / len(group_matches) if group_matches else 0

    print(f"\n  泊松模型参数校准 (v2 — 直接校准 predict.py 参数系统)")
    print(f"  {'='*60}")
    print(f"  小组赛样本: {len(group_matches)} 场，实际平均进球: {actual_avg:.3f}")
    print(f"  球队数: {len(teams)}")
    mode = "快速" if quick_flag else "精细"
    print(f"  搜索模式: {mode}")
    print()

    # 基准（v2026.2原始参数）
    baseline_brier, baseline_acc, _ = evaluate(teams, matches, 2.6, 180.0, 0.22, 0.14)
    print(f"  基准 (v2026.2 原始参数): brier={baseline_brier:.6f}, acc={baseline_acc:.2%}")

    best, all_results = calibrate(teams, matches, quick=quick_flag)

    print(f"  搜索完成，共评估 {len(all_results)} 个参数组合")
    print()
    print(f"  {'排名':<4} {'sup_scale':>10} {'avg_goals':>10} {'home_adv':>9} "
          f"{'shrink':>7} {'shock_sd':>8} {'brier':>10} {'acc':>8}")
    print(f"  {'-'*72}")
    for i, r in enumerate(all_results[:15]):
        marker = " ★" if r == best else ""
        print(f"  {i+1:<4} {r['sup_scale']:>10} {r['avg_goals']:>10.1f} {r['home_adv']:>9.2f} "
              f"{r['shrink']:>7.2f} {r['shock_sd']:>8.2f} {r['brier']:>10.6f} {r['accuracy']:>7.2%}{marker}")

    improvement = (baseline_brier - best["brier"]) / baseline_brier * 100
    print(f"\n  最优参数:")
    print(f"    sup_scale = {best['sup_scale']}  (原: 180)")
    print(f"    avg_goals = {best['avg_goals']}  (原: 2.6, 实际均值: {actual_avg:.3f})")
    print(f"    home_adv  = {best['home_adv']}  (原: 0.22)")
    print(f"    shrink    = {best['shrink']}  (原: 0.14)")
    print(f"    shock_sd  = {best['shock_sd']}  (不变)")
    print(f"  Brier: {best['brier']:.6f} (基准 {baseline_brier:.6f}, 改善 {improvement:+.1f}%)")
    print(f"  方向准确率: {best['accuracy']:.2%} (基准 {baseline_acc:.2%})")

    if apply_flag:
        # 写入 teams.json _meta
        teams_data["_meta"]["calibrated_sup_scale"] = best["sup_scale"]
        teams_data["_meta"]["calibrated_avg_goals"] = best["avg_goals"]
        teams_data["_meta"]["calibrated_home_adv_goal"] = best["home_adv"]
        teams_data["_meta"]["calibrated_shrink"] = best["shrink"]
        teams_data["_meta"]["calibrated_brier"] = best["brier"]
        teams_data["_meta"]["calibrated_accuracy"] = best["accuracy"]
        teams_data["_meta"]["calibrated_at"] = datetime.now().isoformat()
        teams_data["_meta"]["calibrated_n_matches"] = best["n_matches"]
        with open(TEAMS_PATH, "w", encoding="utf-8") as f:
            json.dump(teams_data, f, indent=2, ensure_ascii=False)
        print(f"\n  已写入 teams.json (_meta)")

        # 写回 predict.py
        patch_predict_py(best)
        print(f"  已写回 scripts/predict.py (SUP_SCALE/AVG_GOALS/HOME_ADV/PROBABILITY_SHRINK)")

    # 保存完整报告
    report = {
        "calibrated_at": datetime.now().isoformat(),
        "calibration_system": "poisson_direct_v2",
        "baseline": {
            "sup_scale": 180, "avg_goals": 2.6, "home_adv": 0.22, "shrink": 0.14,
            "brier": round(baseline_brier, 6), "accuracy": round(baseline_acc, 4),
        },
        "best_params": best,
        "improvement_pct": round(improvement, 2),
        "top_20": all_results[:20],
        "n_matches": len(group_matches),
        "actual_avg_goals": round(actual_avg, 3),
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"  报告已保存: {REPORT_PATH}")


if __name__ == "__main__":
    main()
