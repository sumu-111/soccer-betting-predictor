#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2026 世界杯预测模型 — 完整回测与评估脚本（含投资回测）

功能：
  1. 回测77场小组赛（+ 可选淘汰赛）的预测准确率与 Brier Score
  2. 对比多版本参数的效果
  3. 输出典型预测案例（成功 & 失误）
  4. 生成详细的 JSON 评估报告
  5. [NEW v2026.7] 投资策略回测 — ROI / 夏普比率 / 最大回撤

用法:
  python scripts/benchmark.py                   # 完整评估当前模型
  python scripts/benchmark.py --stage GROUP     # 仅评估小组赛
  python scripts/benchmark.py --compare         # 与原始 v2026.2 参数对比
  python scripts/benchmark.py --invest          # 投资策略回测（新增）
  python scripts/benchmark.py --json            # 机器可读 JSON 输出
"""

import json
import math
import os
import sys
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAMS_PATH = os.path.join(BASE, "data", "live", "teams.json")
RESULTS_PATH = os.path.join(BASE, "data", "live", "results.json")
REPORT_PATH = os.path.join(BASE, "data", "live", "benchmark_report.json")

MIN_GOALS = 0.25
GOAL_CAP = 2.2
MAX_GOALS = 8
SHOCK_POINTS = [(-2.0, 0.0545), (-1.0, 0.2442), (0.0, 0.4026), (1.0, 0.2442), (2.0, 0.0545)]
NEUTRAL_OUTCOME = (0.36, 0.28, 0.36)
DRAW_THRESHOLD = 0.03  # predict draw when pd is within 3% of max(pw, pl)

# ── 参数版本定义 ───────────────────────────────────────────────────────────
PARAM_VERSIONS = {
    "v2026.2 (原始)": {
        "avg_goals": 2.6, "sup_scale": 180.0, "home_adv": 0.22,
        "shrink": 0.14, "shock_sd": 0.35,
    },
    "v2026.3-a (中间版)": {
        "avg_goals": 3.0, "sup_scale": 90.0, "home_adv": 0.40,
        "shrink": 0.04, "shock_sd": 0.35,
    },
    "v2026.3 (最终校准)": {
        "avg_goals": 3.2, "sup_scale": 70.0, "home_adv": 0.50,
        "shrink": 0.0, "shock_sd": 0.35,
    },
}


def pmf(k, lam):
    return math.exp(-lam) * lam ** k / math.factorial(k)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def compute_probs(elo_home, elo_away, host_home, host_away, params):
    avg = params["avg_goals"]
    sup_scale = params["sup_scale"]
    home_adv = params["home_adv"]
    shrink = params["shrink"]
    shock_sd = params["shock_sd"]

    sup = clamp((elo_home - elo_away) / sup_scale, -GOAL_CAP, GOAL_CAP)
    la = avg / 2 + sup / 2 + (home_adv if host_home else 0)
    lb = avg / 2 - sup / 2 + (home_adv if host_away else 0)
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
    return pw, pd, pl, la, lb


def evaluate_all(teams, matches, params, stage_filter=None):
    records = []
    for m in matches:
        stage = m.get("stage", "GROUP").upper()
        if stage_filter and stage not in stage_filter:
            continue
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue

        pw, pd, pl, la, lb = compute_probs(
            teams[home]["elo"], teams[away]["elo"],
            teams[home].get("host", False),
            teams[away].get("host", False),
            params,
        )

        hg, ag = m["hg"], m["ag"]
        if hg > ag:
            actual = "home"
            oval = 1.0
        elif hg < ag:
            actual = "away"
            oval = 0.0
        else:
            actual = "draw"
            oval = 0.5

        pred = "draw" if pd >= max(pw, pl) - DRAW_THRESHOLD else ("home" if pw > pl else "away")
        brier = (pw - oval) ** 2
        log_loss = -math.log(max(1e-10, pw if actual == "home" else (pl if actual == "away" else pd)))
        elo_gap = teams[home]["elo"] - teams[away]["elo"]

        records.append({
            "stage": stage,
            "home": home,
            "away": away,
            "hg": hg,
            "ag": ag,
            "elo_gap": round(elo_gap, 0),
            "la": round(la, 3),
            "lb": round(lb, 3),
            "pw": round(pw, 4),
            "pd": round(pd, 4),
            "pl": round(pl, 4),
            "pred": pred,
            "actual": actual,
            "correct": pred == actual,
            "brier": round(brier, 6),
            "log_loss": round(log_loss, 6),
            "upset": abs(elo_gap) > 100 and actual != ("home" if elo_gap > 0 else "away"),
        })
    return records


def evaluate_knockout_matches(teams, matches, pred_mod):
    """Evaluate knockout matches using the full split-half + NB + psychology engine.
    
    For each knockout match, evaluates advancement accuracy.
    Returns list of knockout evaluation records.
    """
    knockout_matches = [m for m in matches if m.get("stage") not in (None, "GROUP")]
    if not knockout_matches:
        return []
    
    records = []
    for m in knockout_matches:
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue
        
        stage = m.get("stage", "R32").upper()
        hg, ag = m["hg"], m["ag"]
        
        # Use full knockout engine
        try:
            ha = teams[home].get("host", False)
            hb = teams[away].get("host", False)
            la1, lb1, la2, lb2, variance_mult = pred_mod.expected_goals_knockout(
                teams, home, away, ha, hb, 0.0, 0.0, intelligence=None
            )
            pw, pd, pl, all_scores = pred_mod.outcome_probs_knockout(
                la1, lb1, la2, lb2, variance_mult
            )
            pw, pd, pl = pred_mod.apply_probability_shrink(pw, pd, pl)
            adv_a, adv_b, _ = pred_mod.knockout_advancement_probabilities(
                teams, home, away, pw, pd, pl
            )
        except Exception:
            # Fallback to basic Poisson
            la, lb = pred_mod.expected_goals(teams, home, away, ha, hb, 0.0, 0.0)
            la, lb = pred_mod.scale_goal_total(la, lb, pred_mod.KNOCKOUT_GOAL_MULTIPLIER)
            pw, pd, pl, all_scores = pred_mod.outcome_probs(la, lb)
            pw, pd, pl = pred_mod.apply_probability_shrink(pw, pd, pl)
            adv_a, adv_b, _ = pred_mod.knockout_advancement_probabilities(
                teams, home, away, pw, pd, pl
            )
        
        # Determine actual advancer
        if hg > ag:
            actual_advancer = home
        elif ag > hg:
            actual_advancer = away
        else:
            # Draw → went to penalties; in our data, the "home" team in knockout
            # results is the advancing team when it's a draw
            actual_advancer = home  # by convention in results.json
        
        predicted_advancer = home if adv_a >= adv_b else away
        correct = (predicted_advancer == actual_advancer)
        
        # Brier-like score for advancement (binary outcome)
        brier_adv = (adv_a - (1.0 if actual_advancer == home else 0.0)) ** 2
        
        records.append({
            "stage": stage,
            "home": home,
            "away": away,
            "hg": hg,
            "ag": ag,
            "adv_a": round(adv_a, 4),
            "adv_b": round(adv_b, 4),
            "predicted_advancer": predicted_advancer,
            "actual_advancer": actual_advancer,
            "correct": correct,
            "brier_adv": round(brier_adv, 6),
            "elo_gap": round(teams[home]["elo"] - teams[away]["elo"], 0),
            "regular_time_draw": hg == ag,
        })
    
    return records


def summarize(records):
    n = len(records)
    if n == 0:
        return {}
    correct = sum(1 for r in records if r["correct"])
    brier = sum(r["brier"] for r in records) / n
    log_loss = sum(r["log_loss"] for r in records) / n
    upsets = [r for r in records if r["upset"]]
    draws = [r for r in records if r["actual"] == "draw"]
    draw_correct = sum(1 for r in draws if r["correct"])
    return {
        "n_matches": n,
        "accuracy": round(correct / n, 4),
        "brier_score": round(brier, 6),
        "log_loss": round(log_loss, 6),
        "n_draws": len(draws),
        "draw_accuracy": round(draw_correct / len(draws), 4) if draws else 0.0,
        "n_upsets": len(upsets),
        "upset_rate": round(len(upsets) / n, 4),
    }


def print_header(text):
    print(f"\n  {text}")
    print(f"  {'─'*len(text)}")


def bar(p, width=20):
    return "█" * round(p * width) + "·" * (width - round(p * width))


def main():
    json_mode = "--json" in sys.argv
    compare_mode = "--compare" in sys.argv
    invest_mode = "--invest" in sys.argv
    stage_arg = None
    for arg in sys.argv:
        if arg.startswith("--stage="):
            stage_arg = [arg.split("=")[1].upper()]

    with open(TEAMS_PATH, encoding="utf-8") as f:
        teams_data = json.load(f)
    teams = teams_data["teams"]
    with open(RESULTS_PATH, encoding="utf-8") as f:
        results_data = json.load(f)
    matches = results_data["matches"]

    group_matches = [m for m in matches if m.get("stage") == "GROUP"]
    total_goals = sum(m["hg"] + m["ag"] for m in group_matches)
    wins = sum(1 for m in group_matches if m["hg"] > m["ag"])
    draws = sum(1 for m in group_matches if m["hg"] == m["ag"])
    losses = len(group_matches) - wins - draws

    # 当前模型参数（从 predict.py 导入或使用校准版本）
    current_params = PARAM_VERSIONS["v2026.3 (最终校准)"]
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("predict", os.path.join(BASE, "scripts", "predict.py"))
        pred_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pred_mod)
        current_params = {
            "avg_goals": pred_mod.AVG_GOALS,
            "sup_scale": pred_mod.SUP_SCALE,
            "home_adv": pred_mod.HOME_ADV,
            "shrink": pred_mod.PROBABILITY_SHRINK,
            "shock_sd": pred_mod.MATCH_SHOCK_SD,
        }
        model_version = pred_mod.MODEL_VERSION
    except Exception:
        model_version = "unknown"

    records = evaluate_all(teams, matches, current_params, stage_filter=stage_arg)
    stats = summarize(records)

    # ── 淘汰赛评估（使用完整 knockout 引擎）──
    ko_records = evaluate_knockout_matches(teams, matches, pred_mod)
    ko_correct = sum(1 for r in ko_records if r["correct"]) if ko_records else 0
    ko_brier = sum(r["brier_adv"] for r in ko_records) / len(ko_records) if ko_records else 0.0

    # ── 投资回测模式 ──
    if invest_mode:
        invest_result = investment_backtest(teams, matches, current_params)
        if json_mode:
            output = {
                "model_version": model_version,
                "params": current_params,
                "prediction_stats": stats,
                "invest_backtest": invest_result,
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))
            return
        # Regular invest output: also show prediction accuracy context
        print(f"\n  ⚽ 2026 世界杯预测模型 — 预测精度快照  (模型版本: {model_version})")
        print(f"  {'='*65}")
        print(f"  评估场次: {stats['n_matches']}  准确率: {stats['accuracy']:.2%}  Brier: {stats['brier_score']:.6f}")
        print_invest_summary(invest_result)
        print(f"\n  提醒：预测结果仅供参考，请理性投资。\n")
        return

    if json_mode:
        output = {
            "model_version": model_version,
            "params": current_params,
            "stats": stats,
            "tournament_stats": {
                "total_matches": len(group_matches),
                "total_goals": total_goals,
                "avg_goals": round(total_goals / len(group_matches), 3),
                "result_dist": {
                    "home_win": round(wins / len(group_matches), 4),
                    "draw": round(draws / len(group_matches), 4),
                    "away_win": round(losses / len(group_matches), 4),
                },
            },
            "worst_10": sorted(records, key=lambda r: -r["brier"])[:10],
            "best_10": sorted(records, key=lambda r: r["brier"])[:10],
        }
        if compare_mode:
            compare_results = {}
            for name, params in PARAM_VERSIONS.items():
                recs = evaluate_all(teams, matches, params, stage_filter=stage_arg)
                compare_results[name] = summarize(recs)
            output["comparison"] = compare_results
        print(json.dumps(output, ensure_ascii=False, indent=2))
        return

    print(f"\n  ⚽ 2026 世界杯预测模型 — 回测评估报告  (模型版本: {model_version})")
    print(f"  {'='*65}")

    print_header("赛事统计")
    print(f"  已锁定比赛: {len(group_matches)} 场（小组赛）+ {len(matches)-len(group_matches)} 场（淘汰赛）")
    print(f"  实际平均进球: {total_goals/len(group_matches):.3f}  (模型设定: {current_params['avg_goals']})")
    print(f"  实际结果分布: 主胜 {wins/len(group_matches):.1%}  平 {draws/len(group_matches):.1%}  客胜 {losses/len(group_matches):.1%}")

    print_header("当前模型参数")
    print(f"  sup_scale  = {current_params['sup_scale']}")
    print(f"  avg_goals  = {current_params['avg_goals']}")
    print(f"  home_adv   = {current_params['home_adv']}")
    print(f"  shrink     = {current_params['shrink']}")
    print(f"  shock_sd   = {current_params['shock_sd']}")

    print_header("回测指标（当前模型）")
    print(f"  评估比赛数: {stats['n_matches']}")
    print(f"  方向准确率: {stats['accuracy']:.4f} ({stats['accuracy']:.2%})")
    print(f"  Brier Score: {stats['brier_score']:.6f}  (越低越好，随机=0.25，完美=0)")
    print(f"  Log Loss:    {stats['log_loss']:.6f}")
    print(f"  平局准确率: {stats['draw_accuracy']:.2%} (共{stats['n_draws']}场平局)")
    print(f"  冷门率:     {stats['upset_rate']:.2%} (共{stats['n_upsets']}场，Elo差>100的弱队获胜)")

    # ── 淘汰赛评估结果 ──
    if ko_records:
        print_header("淘汰赛晋级预测（完整引擎：split-half + NB + 心理学）")
        print(f"  评估比赛数: {len(ko_records)}")
        print(f"  晋级准确率: {ko_correct}/{len(ko_records)} ({ko_correct/len(ko_records):.2%})")
        print(f"  晋级 Brier: {ko_brier:.6f}")
        for r in ko_records:
            flag = "✅" if r["correct"] else "❌"
            draw_tag = " (点球)" if r["regular_time_draw"] else ""
            print(f"  {flag} {r['home']:3s} {r['hg']}-{r['ag']} {r['away']:3s}{draw_tag}  "
                  f"预测{r['home']}晋级 {r['adv_a']:.0%} / {r['away']}晋级 {r['adv_b']:.0%}  "
                  f"实际: {r['actual_advancer']}晋级  Elo差:{r['elo_gap']:+.0f}")

    if compare_mode:
        print_header("版本对比")
        print(f"  {'版本':<20} {'准确率':>8} {'Brier':>12} {'LogLoss':>10} {'平局准确':>10}")
        print(f"  {'─'*64}")
        for name, params in PARAM_VERSIONS.items():
            recs = evaluate_all(teams, matches, params)
            s = summarize(recs)
            marker = " ← 当前" if name == "v2026.3 (校准)" else ""
            print(f"  {name:<20} {s['accuracy']:>8.2%} {s['brier_score']:>12.6f} "
                  f"{s['log_loss']:>10.6f} {s['draw_accuracy']:>10.2%}{marker}")

    print_header("预测失误案例 Top 10（Brier 贡献最高）")
    worst = sorted(records, key=lambda r: -r["brier"])[:10]
    for r in worst:
        flag = "❌"
        print(f"  {flag} {r['home']:3s} {r['hg']}-{r['ag']} {r['away']:3s}  "
              f"预测:{r['pred']}  主胜/平/客胜={r['pw']:.0%}/{r['pd']:.0%}/{r['pl']:.0%}  "
              f"Elo差:{r['elo_gap']:+.0f}  Brier:{r['brier']:.4f}")

    print_header("预测正确案例 Top 10（最有把握的准确预测）")
    best_hits = sorted([r for r in records if r["correct"]], key=lambda r: r["brier"])[:10]
    for r in best_hits:
        print(f"  ✅ {r['home']:3s} {r['hg']}-{r['ag']} {r['away']:3s}  "
              f"预测:{r['pred']}  主胜/平/客胜={r['pw']:.0%}/{r['pd']:.0%}/{r['pl']:.0%}  "
              f"Elo差:{r['elo_gap']:+.0f}  Brier:{r['brier']:.4f}")

    # 保存 JSON 报告
    report = {
        "generated_at": __import__("datetime").datetime.now().isoformat(),
        "model_version": model_version,
        "params": current_params,
        "stats": stats,
        "tournament_stats": {
            "total_matches": len(group_matches),
            "avg_goals": round(total_goals / len(group_matches), 3),
            "result_dist": {
                "home_win": round(wins / len(group_matches), 4),
                "draw": round(draws / len(group_matches), 4),
                "away_win": round(losses / len(group_matches), 4),
            },
        },
        "all_records": records,
        "knockout_records": ko_records,
        "knockout_stats": {
            "n_matches": len(ko_records),
            "accuracy": ko_correct / len(ko_records) if ko_records else 0,
            "brier": ko_brier if ko_records else 0,
        } if ko_records else None,
    }
    if compare_mode:
        compare_out = {}
        for name, params in PARAM_VERSIONS.items():
            recs = evaluate_all(teams, matches, params)
            compare_out[name] = summarize(recs)
        report["comparison"] = compare_out

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"\n  📄 完整报告已保存: {REPORT_PATH}")
    print(f"  提醒：预测结果仅供参考，请理性观赛。\n")


# ── 投资策略回测模块 (v2026.7) ──────────────────────────────────────────────
# 基于半凯利 k=0.5 + 单注5%上限 + 顺序凯利 + 单日30%上限
# 对已完赛比赛进行资金曲线模拟

HALF_KELLY_K = 0.5
MAX_SINGLE_BET_PCT = 0.05
MAX_DAILY_EXPOSURE_PCT = 0.30
MIN_BET = 2.0
MIN_EDGE = 0.02
LOTTERY_VIG = 0.29
DEFAULT_BANKROLL = 10000.0


def kelly_fraction_invest(prob_win, decimal_odds):
    """标准凯利比例 f* = (b*p - q) / b"""
    if decimal_odds <= 1.0 or prob_win <= 0:
        return 0.0
    b = decimal_odds - 1.0
    q = 1.0 - prob_win
    return max(0.0, (b * prob_win - q) / b)


def derive_market_odds(p_home, p_draw, p_away, vig=LOTTERY_VIG):
    """从公允概率推导含抽水的市场赔率"""
    return {
        "home_win": max(1.10, round(1.0 / p_home * (1 - vig), 2)),
        "draw": max(1.10, round(1.0 / p_draw * (1 - vig), 2)),
        "away_win": max(1.10, round(1.0 / p_away * (1 - vig), 2)),
    }


def investment_backtest(teams, matches, params, bankroll=DEFAULT_BANKROLL):
    """对历史赛果执行投资策略回测。

    策略：半凯利 k=0.5 + 单注5%上限 + 顺序凯利 + 单日30%上限。
    赔率：基于 Elo 推导的模拟赔率（竞彩29%抽水）。

    Returns:
        dict: {trades, metrics, equity_curve}
    """
    current = bankroll
    peak = bankroll
    max_dd = 0.0
    equity_curve = [current]
    trades = []
    daily_exposure = 0.0
    prev_date = None

    for m in matches:
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue

        # Daily reset
        match_date = m.get("date", "")
        if match_date and match_date != prev_date:
            daily_exposure = 0.0
            prev_date = match_date

        hg, ag = m["hg"], m["ag"]
        stage = m.get("stage", "GROUP").upper()

        # Model probabilities (from predict.py-compatible params)
        pw, pd, pl, la, lb = compute_probs(
            teams[home]["elo"], teams[away]["elo"],
            teams[home].get("host", False),
            teams[away].get("host", False),
            params,
        )

        # Derive market odds
        market_odds = derive_market_odds(pw, pd, pl)

        # Evaluate all three directions
        directions = [
            ("home_win", pw, market_odds["home_win"]),
            ("draw", pd, market_odds["draw"]),
            ("away_win", pl, market_odds["away_win"]),
        ]

        bets_this_match = []
        for direction, prob, sp in directions:
            ev = prob * (sp - 1.0) - (1.0 - prob)
            f_star = kelly_fraction_invest(prob, sp)
            half_f = f_star * HALF_KELLY_K

            if half_f <= 0 or ev < MIN_EDGE:
                continue

            stake_pct = min(half_f, MAX_SINGLE_BET_PCT)
            desired_stake = current * stake_pct

            # Daily cap
            daily_limit = bankroll * MAX_DAILY_EXPOSURE_PCT
            remaining_daily = daily_limit - daily_exposure
            actual_stake = min(desired_stake, remaining_daily, current)

            if actual_stake < MIN_BET:
                continue

            bets_this_match.append({
                "direction": direction,
                "prob": prob,
                "odds": sp,
                "ev": ev,
                "stake": round(actual_stake, 2),
            })

        # Sequential Kelly: take highest EV bet per match
        bets_this_match.sort(key=lambda b: -b["ev"])

        for bet in bets_this_match:
            actual_stake = bet["stake"]

            # Determine outcome
            if hg > ag:
                actual_dir = "home_win"
            elif hg < ag:
                actual_dir = "away_win"
            else:
                actual_dir = "draw"

            won = (bet["direction"] == actual_dir)
            pnl = (actual_stake * (bet["odds"] - 1)) if won else (-actual_stake)

            current += pnl
            daily_exposure += actual_stake
            peak = max(peak, current)
            dd = (peak - current) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)

            trades.append({
                "match": f"{home} vs {away}",
                "stage": stage,
                "bet_on": bet["direction"],
                "odds": bet["odds"],
                "stake": round(actual_stake, 2),
                "pnl": round(pnl, 2),
                "result": "WIN" if won else "LOSS",
                "bankroll": round(current, 2),
                "drawdown": round(dd, 4),
            })

            # Only one bet per match
            break

        equity_curve.append(current)

    # Metrics
    n = len(trades)
    if n == 0:
        return {
            "trades": [],
            "metrics": {
                "initial_bankroll": bankroll,
                "final_bankroll": current,
                "total_pnl": 0.0,
                "total_roi": 0.0,
                "total_trades": 0,
                "error": "无符合条件的交易",
            },
            "equity_curve": equity_curve,
        }

    wins = sum(1 for t in trades if t["result"] == "WIN")
    win_rate = wins / n
    total_pnl = sum(t["pnl"] for t in trades)
    total_roi = total_pnl / bankroll

    # Sharpe ratio
    roi_list = [t["pnl"] / t["stake"] if t["stake"] > 0 else 0 for t in trades]
    mean_roi = sum(roi_list) / n
    if n > 1:
        variance = sum((r - mean_roi) ** 2 for r in roi_list) / (n - 1)
        std_roi = math.sqrt(variance)
        sharpe = mean_roi / std_roi if std_roi > 0 else 0.0
    else:
        sharpe = 0.0

    # Profit factor
    gross_profit = sum(t["pnl"] for t in trades if t["pnl"] > 0)
    gross_loss = abs(sum(t["pnl"] for t in trades if t["pnl"] < 0))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

    metrics = {
        "initial_bankroll": bankroll,
        "final_bankroll": round(current, 2),
        "total_pnl": round(total_pnl, 2),
        "total_roi": round(total_roi, 4),
        "total_trades": n,
        "wins": wins,
        "losses": n - wins,
        "win_rate": round(win_rate, 4),
        "avg_roi_per_trade": round(mean_roi, 4),
        "sharpe_ratio": round(sharpe, 4),
        "max_drawdown": round(max_dd, 4),
        "max_drawdown_pct": f"{max_dd:.2%}",
        "profit_factor": round(profit_factor, 4) if profit_factor != float("inf") else "inf",
    }

    return {"trades": trades, "metrics": metrics, "equity_curve": equity_curve}


def print_invest_summary(result):
    """打印投资回测摘要。"""
    m = result["metrics"]
    if m.get("error"):
        print(f"\n  ⚠️ {m['error']}")
        return

    print(f"\n  💰 投资策略回测报告")
    print(f"  {'='*65}")
    print(f"  策略: 半凯利 k={HALF_KELLY_K} + 单注上限 {MAX_SINGLE_BET_PCT:.0%} "
          f"+ 单日上限 {MAX_DAILY_EXPOSURE_PCT:.0%}")
    print(f"  {'─'*65}")
    print(f"  初始资金:       {m['initial_bankroll']:>12,.2f} 元")
    print(f"  最终资金:       {m['final_bankroll']:>12,.2f} 元")
    print(f"  总盈亏:         {m['total_pnl']:>+12,.2f} 元")
    print(f"  总收益率:       {m['total_roi']:>+12.2%}")
    print(f"  {'─'*65}")
    print(f"  交易次数:       {m['total_trades']:>12}")
    print(f"  胜率:           {m['win_rate']:>12.2%}  ({m['wins']}W / {m['losses']}L)")
    print(f"  平均单笔ROI:    {m['avg_roi_per_trade']:>+12.2%}")
    print(f"  夏普比率:       {m['sharpe_ratio']:>12.4f}")
    print(f"  最大回撤:       {m['max_drawdown_pct']:>12}")
    print(f"  盈亏比:         {str(m['profit_factor']):>12}")

    if result.get("trades"):
        # Top 5 best and worst trades
        sorted_trades = sorted(result["trades"], key=lambda t: -t["pnl"])
        print(f"\n  🏆 最佳 5 笔交易:")
        print(f"  {'比赛':<24} {'方向':<10} {'赔率':>6} {'投注':>8} {'盈亏':>+10}")
        print(f"  {'─'*62}")
        for t in sorted_trades[:5]:
            print(f"  {t['match']:<24} {t['bet_on']:<10} {t['odds']:>6.2f} "
                  f"{t['stake']:>8.2f} {t['pnl']:>+10.2f} 元")

        print(f"\n  📉 最差 5 笔交易:")
        print(f"  {'比赛':<24} {'方向':<10} {'赔率':>6} {'投注':>8} {'盈亏':>+10}")
        print(f"  {'─'*62}")
        for t in sorted_trades[-5:]:
            print(f"  {t['match']:<24} {t['bet_on']:<10} {t['odds']:>6.2f} "
                  f"{t['stake']:>8.2f} {t['pnl']:>+10.2f} 元")


if __name__ == "__main__":
    main()
