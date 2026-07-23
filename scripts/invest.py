#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2026 World Cup — 投资引擎 (v2026.7)

基于凯利准则（Kelly Criterion）的世界杯博彩投资决策引擎。

核心算法:
  1. 半凯利 (Half-Kelly, k=0.5)：降低凯利准则的激进性
  2. 单注上限 5%：单场比赛最大仓位不超过总资金的 5%
  3. 顺序凯利 (Sequential Kelly)：多场并行时按凯利比例顺序分配
  4. 单日总仓位上限 30%：日累计投注不超过总资金的 30%

数据流:
  predict.py --json match ARG BRA > prediction.json
  odds.py --json > odds.json
  invest.py --prediction prediction.json --odds odds.json → 投资建议

用法:
  python scripts/invest.py --prediction <JSON> --odds <JSON>
  python scripts/invest.py --batch --bankroll 10000
  python scripts/invest.py --backtest --bankroll 10000
"""

import json
import math
import os
import sys
import argparse
from datetime import datetime, timezone, timedelta

# ── 路径配置 ────────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ODDS_PATH = os.path.join(BASE, "data", "live", "odds.json")
RESULTS_PATH = os.path.join(BASE, "data", "live", "results.json")
TEAMS_PATH = os.path.join(BASE, "data", "live", "teams.json")
INVEST_REPORT_PATH = os.path.join(BASE, "data", "live", "invest_report.json")


def load_teams():
    with open(TEAMS_PATH, encoding="utf-8") as f:
        return json.load(f)["teams"]

# ── 投资参数 ────────────────────────────────────────────────────────────────
HALF_KELLY_K = 0.5        # 半凯利系数
MAX_SINGLE_BET_PCT = 0.05  # 单注比例上限 5%
MAX_SINGLE_BET_AMOUNT = 200.0  # 单注金额上限（元）
MAX_DAILY_EXPOSURE_PCT = 0.30  # 单日总仓位上限 30%
DEFAULT_BANKROLL = 241.45  # 默认初始资金（元）
MIN_BET = 2.0              # 最低投注额
MIN_EDGE = 0.02            # 最小正期望阈值（低于此值不下注）


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


# ── 凯利准则核心 ────────────────────────────────────────────────────────────
def kelly_fraction(prob_win, decimal_odds):
    """计算标准凯利下注比例。

    Kelly formula: f* = (b * p - q) / b
    where b = decimal_odds - 1（净赔率）
          p = 模型预测胜率
          q = 1 - p

    Returns:
        float: 凯利比例（可为负值，负值表示不应下注）
    """
    if decimal_odds <= 1.0 or prob_win <= 0:
        return 0.0

    b = decimal_odds - 1.0  # 净赔率
    q = 1.0 - prob_win
    f_star = (b * prob_win - q) / b

    return f_star


def half_kelly_fraction(prob_win, decimal_odds):
    """半凯利：f = k * f*  with k=0.5"""
    f_star = kelly_fraction(prob_win, decimal_odds)
    return f_star * HALF_KELLY_K


def expected_value(prob_win, decimal_odds):
    """计算期望值 EV = p * (odds - 1) - (1 - p)"""
    return prob_win * (decimal_odds - 1.0) - (1.0 - prob_win)


# ── 1X2 市场投注决策 ───────────────────────────────────────────────────────
def evaluate_1x2_market(model_probs, odds, bankroll):
    """评估胜平负三个方向的投注价值。

    Args:
        model_probs: {"home_win": pw, "draw": pd, "away_win": pl}
        odds: {"home_win": sp_win, "draw": sp_draw, "away_win": sp_loss}
        bankroll: 当前资金

    Returns:
        list[dict]: 按期望值降序排列的投注建议
    """
    directions = [
        ("home_win", "主胜", model_probs["home_win"], odds["home_win"]),
        ("draw", "平局", model_probs["draw"], odds["draw"]),
        ("away_win", "客胜", model_probs["away_win"], odds["away_win"]),
    ]

    suggestions = []
    for key, label, prob, sp in directions:
        ev = expected_value(prob, sp)
        f_star = kelly_fraction(prob, sp)
        half_f = half_kelly_fraction(prob, sp)

        # 凯利比例必须为正且 EV > 最小阈值才建议下注
        if half_f <= 0 or ev < MIN_EDGE:
            suggestions.append({
                "direction": key,
                "label": label,
                "odds": sp,
                "model_probability": round(prob, 4),
                "expected_value": round(ev, 4),
                "kelly_fraction": round(f_star, 4),
                "half_kelly_fraction": round(half_f, 4),
                "recommended_stake": 0.0,
                "recommended_stake_pct": 0.0,
                "bet_recommended": False,
            })
            continue

        # 应用半凯利 + 单注上限（比例上限 + 金额上限，取较小值）
        stake_pct = min(half_f, MAX_SINGLE_BET_PCT)
        stake = round(bankroll * stake_pct, 2)
        stake = min(stake, MAX_SINGLE_BET_AMOUNT)

        # 最低投注额检查
        if stake < MIN_BET:
            stake = 0.0
            stake_pct = 0.0

        suggestions.append({
            "direction": key,
            "label": label,
            "odds": sp,
            "model_probability": round(prob, 4),
            "expected_value": round(ev, 4),
            "kelly_fraction": round(f_star, 4),
            "half_kelly_fraction": round(half_f, 4),
            "recommended_stake": stake,
            "recommended_stake_pct": round(stake_pct, 4),
            "bet_recommended": stake > 0,
        })

    # 按 EV 降序
    suggestions.sort(key=lambda s: -s["expected_value"])
    return suggestions


# ── 顺序凯利多场分配 ────────────────────────────────────────────────────────
def sequential_kelly_allocation(all_suggestions, bankroll):
    """Sequential Kelly: 多场比赛按凯利边际收益顺序分配资金。

    每下一注后，从剩余资金中扣除，后续下注基于更新后的资金计算。

    Args:
        all_suggestions: list of per-match evaluation results
        bankroll: 初始总资金

    Returns:
        (updated_suggestions, total_staked, remaining_bankroll)
    """
    # 收集所有推荐下注的选项
    all_bets = []
    for match_eval in all_suggestions:
        for s in match_eval.get("suggestions", []):
            if s["bet_recommended"]:
                all_bets.append({
                    **s,
                    "match_id": match_eval.get("match_id", ""),
                    "home": match_eval.get("home", ""),
                    "away": match_eval.get("away", ""),
                })

    # 按 EV 降序排列
    all_bets.sort(key=lambda b: -b["expected_value"])

    remaining = bankroll
    daily_used = 0.0
    daily_limit = bankroll * MAX_DAILY_EXPOSURE_PCT
    allocated_bets = []

    for bet in all_bets:
        if daily_used >= daily_limit:
            # 达到单日上限，剩余全部清零
            break

        # 重新计算半凯利（基于剩余资金）
        half_f = bet["half_kelly_fraction"]
        stake_pct = min(half_f, MAX_SINGLE_BET_PCT)
        desired_stake = remaining * stake_pct

        # 不能超过单日剩余额度
        remaining_daily = daily_limit - daily_used
        actual_stake = min(desired_stake, remaining_daily, remaining)

        if actual_stake < MIN_BET:
            continue

        actual_stake = round(actual_stake, 2)
        daily_used += actual_stake
        remaining -= actual_stake

        bet_copy = dict(bet)
        bet_copy["recommended_stake"] = actual_stake
        bet_copy["recommended_stake_pct"] = round(actual_stake / bankroll, 4)
        bet_copy["remaining_bankroll_after"] = round(remaining, 2)
        allocated_bets.append(bet_copy)

    return allocated_bets, round(daily_used, 2), round(remaining, 2)


# ── 单场分析 ────────────────────────────────────────────────────────────────
def analyze_single_match(prediction_json, odds_entry, bankroll):
    """分析单场比赛的投资价值。

    Args:
        prediction_json: predict.py --json match 输出
        odds_entry: odds.json 中对应比赛条目（含 fair_probabilities）

    Returns:
        dict: 完整的投资分析
    """
    model_probs = prediction_json["probabilities"]  # {"home_win": pw, "draw": pd, "away_win": pl}
    teams = prediction_json["teams"]

    # 使用去水后的公允概率计算 EV
    if odds_entry.get("fair_probabilities"):
        fp = odds_entry["fair_probabilities"]
        # 模型概率 vs 市场隐含概率 → 寻找定价错误
        fair_odds = {
            "home_win": round(1.0 / fp["home_win"], 2) if fp["home_win"] > 0 else 99.0,
            "draw": round(1.0 / fp["draw"], 2) if fp["draw"] > 0 else 99.0,
            "away_win": round(1.0 / fp["away_win"], 2) if fp["away_win"] > 0 else 99.0,
        }
    else:
        fair_odds = odds_entry["odds"]

    # 使用原始赔率（未去水）做凯利计算（实际买到的赔率）
    suggestions = evaluate_1x2_market(model_probs, odds_entry["odds"], bankroll)

    # 识别定价错误
    mispricing = []
    for s in suggestions:
        if s["bet_recommended"]:
            mispricing.append(f"{s['label']}: 模型概率 {s['model_probability']:.1%} > "
                              f"市场隐含概率 {1.0/s['odds']:.1%}，正期望 +{s['expected_value']:.2%}")

    return {
        "match_id": f"{teams['home']['code']}_{teams['away']['code']}",
        "home": teams["home"]["code"],
        "away": teams["away"]["code"],
        "home_name": teams["home"]["name_cn"],
        "away_name": teams["away"]["name_cn"],
        "model_probs": model_probs,
        "market_odds": odds_entry["odds"],
        "fair_odds": fair_odds,
        "over_under": odds_entry.get("over_under"),
        "suggestions": suggestions,
        "mispricing_detected": mispricing,
        "bankroll": bankroll,
    }


# ── 批量分析 ─────────────────────────────────────────────────────────────────
def batch_analyze(bankroll, prediction_dir=None):
    """批量分析：遍历 odds.json 中所有比赛并给出投资建议。

    对每场比赛自动调用 predict.py --json match 获取模型预测。
    """
    if not os.path.exists(ODDS_PATH):
        raise SystemExit(f"❌ 赔率文件不存在: {ODDS_PATH}\n   请先运行: python scripts/odds.py")

    odds_data = load_json(ODDS_PATH)
    teams = load_teams()
    odds_entries = odds_data.get("matches", [])

    all_analyses = []
    for entry in odds_entries:
        home = entry["home"]
        away = entry["away"]

        # Resolve codes
        name_to_code = {}
        for code, t in teams.items():
            name_to_code[t["name"].lower()] = code
            name_to_code[t.get("name_cn", "").lower()] = code

        home_code = home.upper() if home.upper() in teams else name_to_code.get(home.lower(), home.upper())
        away_code = away.upper() if away.upper() in teams else name_to_code.get(away.lower(), away.upper())

        if home_code not in teams or away_code not in teams:
            continue

        # Call predict.py --json match
        import subprocess
        predict_script = os.path.join(BASE, "scripts", "predict.py")
        try:
            result = subprocess.run(
                [sys.executable, predict_script, "match", home_code, away_code, "--json"],
                capture_output=True, text=True, timeout=30, cwd=BASE,
                encoding="utf-8",
            )
            if result.returncode != 0:
                print(f"[invest] predict.py match {home_code} {away_code} 失败: {result.stderr}", file=sys.stderr)
                continue
            pred = json.loads(result.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            print(f"[invest] {home_code} vs {away_code} 预测调用异常: {e}", file=sys.stderr)
            continue

        analysis = analyze_single_match(pred, entry, bankroll)
        all_analyses.append(analysis)

    # 顺序凯利多场分配
    allocated_bets, total_staked, remaining = sequential_kelly_allocation(all_analyses, bankroll)

    return all_analyses, allocated_bets, total_staked, remaining


# ── 回测 ────────────────────────────────────────────────────────────────────
def backtest(bankroll, results_path=None):
    """对已完赛的比赛进行投资策略回测。

    使用历史赔率（或 Elo 推导的模拟赔率）+ 实际赛果，
    计算 ROI、夏普比率、最大回撤等指标。
    """
    if results_path is None:
        results_path = RESULTS_PATH

    if not os.path.exists(results_path):
        raise SystemExit(f"❌ 赛果文件不存在: {results_path}")

    results_data = load_json(results_path)
    matches = results_data.get("matches", [])
    teams = load_teams()

    # Generate mock odds for all matches
    mock_odds_map = {}
    for m in matches:
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue
        elo_home = teams[home]["elo"]
        elo_away = teams[away]["elo"]
        p_home = 1.0 / (1.0 + 10 ** ((elo_away - elo_home) / 400.0))
        p_away = 1.0 / (1.0 + 10 ** ((elo_home - elo_away) / 400.0))
        p_draw = max(0.01, 1.0 - p_home - p_away)
        total = p_home + p_draw + p_away
        p_home, p_draw, p_away = p_home / total, p_draw / total, p_away / total
        vig = 0.29
        mock_odds_map[(home, away)] = {
            "home_win": max(1.10, round(1.0 / p_home * (1 - vig), 2)),
            "draw": max(1.10, round(1.0 / p_draw * (1 - vig), 2)),
            "away_win": max(1.10, round(1.0 / p_away * (1 - vig), 2)),
        }

    # Import predict functions for model probabilities
    import importlib.util
    spec = importlib.util.spec_from_file_location("predict", os.path.join(BASE, "scripts", "predict.py"))
    pred_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pred_mod)

    # Run backtest
    trades = []
    equity_curve = [bankroll]
    current = bankroll
    peak = bankroll
    max_dd = 0.0

    for m in matches:
        home, away = m["home"], m["away"]
        if home not in teams or away not in teams:
            continue
        key = (home, away)
        if key not in mock_odds_map:
            continue

        odds_entry = mock_odds_map[key]
        hg, ag = m["hg"], m["ag"]

        # Model probabilities
        ha = teams[home].get("host", False)
        hb = teams[away].get("host", False)
        la, lb = pred_mod.expected_goals(teams, home, away, ha, hb, 0.0, 0.0)
        # Scale for knockout
        stage = m.get("stage", "GROUP").upper()
        if stage != "GROUP":
            la, lb = pred_mod.scale_goal_total(la, lb, pred_mod.KNOCKOUT_GOAL_MULTIPLIER)
        pw, pd, pl, _ = pred_mod.outcome_probs(la, lb)
        pw, pd, pl = pred_mod.apply_probability_shrink(pw, pd, pl)

        model_probs = {"home_win": pw, "draw": pd, "away_win": pl}
        suggestions = evaluate_1x2_market(model_probs, odds_entry, current)

        # Take highest EV bet
        best = suggestions[0]
        if best["bet_recommended"] and best["recommended_stake"] > 0:
            stake = best["recommended_stake"]

            # Determine outcome
            if hg > ag:
                actual_dir = "home_win"
            elif hg < ag:
                actual_dir = "away_win"
            else:
                actual_dir = "draw"

            won = (best["direction"] == actual_dir)
            pnl = (stake * (best["odds"] - 1)) if won else (-stake)
            roi = pnl / stake

            current += pnl
            equity_curve.append(current)
            peak = max(peak, current)
            dd = (peak - current) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)

            trades.append({
                "match": f"{home} vs {away}",
                "stage": stage,
                "bet_on": best["label"],
                "odds": best["odds"],
                "stake": round(stake, 2),
                "result": "WIN" if won else "LOSS",
                "pnl": round(pnl, 2),
                "roi": round(roi, 4),
                "bankroll_after": round(current, 2),
                "drawdown": round(dd, 4),
            })
        else:
            equity_curve.append(current)

    # Calculate metrics
    total_trades = len(trades)
    if total_trades == 0:
        return {"error": "无符合条件的交易", "trades": [], "metrics": {}}

    wins = sum(1 for t in trades if t["result"] == "WIN")
    win_rate = wins / total_trades
    total_pnl = sum(t["pnl"] for t in trades)
    total_roi = total_pnl / bankroll
    avg_roi_per_trade = sum(t["roi"] for t in trades) / total_trades

    # Sharpe ratio
    roi_list = [t["roi"] for t in trades]
    mean_roi = sum(roi_list) / len(roi_list)
    if len(roi_list) > 1:
        variance = sum((r - mean_roi) ** 2 for r in roi_list) / (len(roi_list) - 1)
        std_roi = math.sqrt(variance)
        sharpe = mean_roi / std_roi if std_roi > 0 else 0.0
    else:
        sharpe = 0.0

    metrics = {
        "initial_bankroll": bankroll,
        "final_bankroll": round(current, 2),
        "total_pnl": round(total_pnl, 2),
        "total_roi": round(total_roi, 4),
        "total_trades": total_trades,
        "wins": wins,
        "losses": total_trades - wins,
        "win_rate": round(win_rate, 4),
        "avg_roi_per_trade": round(avg_roi_per_trade, 4),
        "sharpe_ratio": round(sharpe, 4),
        "max_drawdown": round(max_dd, 4),
        "max_drawdown_pct": f"{max_dd:.2%}",
        "profit_factor": round(
            sum(t["pnl"] for t in trades if t["pnl"] > 0) /
            abs(sum(t["pnl"] for t in trades if t["pnl"] < 0)), 4
        ) if sum(t["pnl"] for t in trades if t["pnl"] < 0) != 0 else float("inf"),
    }

    return {
        "trades": trades,
        "metrics": metrics,
        "equity_curve": equity_curve,
    }


# ── 输出格式化 ──────────────────────────────────────────────────────────────
def print_analysis(analysis):
    """Pretty-print single match analysis."""
    print(f"\n{'='*70}")
    print(f"⚽ {analysis['home_name']} vs {analysis['away_name']} "
          f"({analysis['home']} vs {analysis['away']})")
    print(f"{'='*70}")
    print(f"   模型概率: 主胜 {analysis['model_probs']['home_win']:.1%}  "
          f"平 {analysis['model_probs']['draw']:.1%}  "
          f"客胜 {analysis['model_probs']['away_win']:.1%}")
    print(f"   市场赔率: {analysis['market_odds']['home_win']} / "
          f"{analysis['market_odds']['draw']} / {analysis['market_odds']['away_win']}")
    print(f"   公允赔率: {analysis['fair_odds']['home_win']} / "
          f"{analysis['fair_odds']['draw']} / {analysis['fair_odds']['away_win']}")

    if analysis.get("over_under"):
        ou = analysis["over_under"]
        print(f"   大小球 2.5: P(>2.5)={ou['over_probability']:.1%}  "
              f"推导赔率 大 {ou['derived_over_odds']} / 小 {ou['derived_under_odds']}")

    print(f"\n   {'方向':<8} {'赔率':>6} {'模型概率':>10} {'期望值':>8} {'凯利':>8} {'半凯利':>8} {'建议投注':>10} {'仓位':>8}")
    print(f"   {'─'*70}")
    for s in analysis["suggestions"]:
        flag = "★ 买" if s["bet_recommended"] else "  ×"
        print(f"   {flag:<4} {s['label']:<4} {s['odds']:>6.2f} {s['model_probability']:>10.1%} "
              f"{s['expected_value']:>+8.2%} {s['kelly_fraction']:>8.2%} {s['half_kelly_fraction']:>8.2%} "
              f"{s['recommended_stake']:>8.2f} 元 {s['recommended_stake_pct']:>7.2%}")

    if analysis["mispricing_detected"]:
        print(f"\n   🔍 检测到定价错误:")
        for mp in analysis["mispricing_detected"]:
            print(f"      · {mp}")
    else:
        print(f"\n   📊 未检测到显著定价错误（所有方向期望值均低于阈值 {MIN_EDGE:.0%}）")


def print_batch_summary(analyses, allocated_bets, total_staked, remaining, bankroll):
    """Print batch analysis summary."""
    print(f"\n{'='*70}")
    print(f"📊 批量投资分析汇总")
    print(f"{'='*70}")
    print(f"   分析比赛: {len(analyses)} 场")
    print(f"   初始资金: {bankroll:,.2f} 元")
    print(f"   总投注额: {total_staked:,.2f} 元 ({total_staked/bankroll:.1%})")
    print(f"   剩余资金: {remaining:,.2f} 元")

    if allocated_bets:
        print(f"\n   ⭐ 推荐投注（按期望值排序，已应用顺序凯利 + 单日上限）:")
        print(f"   {'#':<3} {'比赛':<24} {'方向':<6} {'赔率':>6} {'EV':>8} "
              f"{'投注额':>10} {'仓位':>8}")
        print(f"   {'─'*70}")
        for i, bet in enumerate(allocated_bets, 1):
            match_label = f"{bet['home']} vs {bet['away']}"
            print(f"   {i:<3} {match_label:<24} {bet['label']:<6} {bet['odds']:>6.2f} "
                  f"{bet['expected_value']:>+8.2%} {bet['recommended_stake']:>8.2f} 元 "
                  f"{bet['recommended_stake_pct']:>7.2%}")
    else:
        print(f"\n   ⚠️ 当前无满足条件的投注机会（期望值均低于阈值 {MIN_EDGE:.0%}）")


def print_backtest_summary(result):
    """Print backtest summary."""
    m = result["metrics"]
    print(f"\n{'='*70}")
    print(f"📈 投资策略回测报告")
    print(f"{'='*70}")
    print(f"   初始资金:     {m['initial_bankroll']:>12,.2f} 元")
    print(f"   最终资金:     {m['final_bankroll']:>12,.2f} 元")
    print(f"   总盈亏:       {m['total_pnl']:>+12,.2f} 元")
    print(f"   总收益率:     {m['total_roi']:>+12.2%}")
    print(f"   {'─'*40}")
    print(f"   交易次数:     {m['total_trades']:>12}")
    print(f"   胜率:         {m['win_rate']:>12.2%}  ({m['wins']}W / {m['losses']}L)")
    print(f"   平均单笔ROI:  {m['avg_roi_per_trade']:>+12.2%}")
    print(f"   夏普比率:     {m['sharpe_ratio']:>12.4f}")
    print(f"   最大回撤:     {m['max_drawdown_pct']:>12}")
    print(f"   盈亏比:       {m['profit_factor']:>12.2f}")

    if result.get("trades"):
        print(f"\n   最近 5 笔交易:")
        print(f"   {'比赛':<24} {'方向':<6} {'赔率':>6} {'结果':>6} {'盈亏':>10}")
        print(f"   {'─'*56}")
        for t in result["trades"][-5:]:
            print(f"   {t['match']:<24} {t['bet_on']:<6} {t['odds']:>6.2f} "
                  f"{t['result']:>6} {t['pnl']:>+10.2f} 元")


# ── main ────────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="2026 世界杯投资引擎（凯利准则）")
    p.add_argument("--prediction", help="predict.py --json match 输出文件路径")
    p.add_argument("--odds", help="odds.py 输出的 odds.json 路径")
    p.add_argument("--bankroll", type=float, default=DEFAULT_BANKROLL,
                   help=f"初始资金（默认 {DEFAULT_BANKROLL} 元）")
    p.add_argument("--batch", action="store_true",
                   help="批量分析：遍历 odds.json 中所有比赛")
    p.add_argument("--backtest", action="store_true",
                   help="回测模式：使用历史赛果评估策略表现")
    p.add_argument("--results", help="赛果 JSON 路径（回测用，默认 data/live/results.json）")
    p.add_argument("--json", action="store_true",
                   help="机器可读 JSON 输出")
    args = p.parse_args()

    bankroll = args.bankroll

    # ── 回测模式 ──
    if args.backtest:
        result = backtest(bankroll, args.results)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print_backtest_summary(result)
        return

    # ── 批量模式 ──
    if args.batch:
        if not os.path.exists(ODDS_PATH):
            raise SystemExit(f"❌ 赔率文件不存在: {ODDS_PATH}\n   请先运行: python scripts/odds.py")

        analyses, allocated_bets, total_staked, remaining = batch_analyze(bankroll)

        if args.json:
            output = {
                "bankroll": bankroll,
                "total_matches_analyzed": len(analyses),
                "total_staked": total_staked,
                "remaining": remaining,
                "allocated_bets": allocated_bets,
                "all_analyses": analyses,
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            for analysis in analyses:
                has_bet = any(s["bet_recommended"] for s in analysis["suggestions"])
                if has_bet:
                    print_analysis(analysis)
            print_batch_summary(analyses, allocated_bets, total_staked, remaining, bankroll)
        return

    # ── 单场模式 ──
    if not args.prediction:
        raise SystemExit("❌ 请指定 --prediction 或使用 --batch / --backtest 模式")

    prediction = load_json(args.prediction)

    if args.odds:
        odds_data = load_json(args.odds)
        # Find matching entry
        teams = prediction["teams"]
        home_code = teams["home"]["code"]
        away_code = teams["away"]["code"]
        odds_entry = None
        for entry in odds_data.get("matches", []):
            h = entry.get("home", "").upper()
            a = entry.get("away", "").upper()
            if h == home_code and a == away_code:
                odds_entry = entry
                break
        if odds_entry is None:
            # Generate derived odds
            teams_data = load_teams()
            elo_home = teams_data[home_code]["elo"]
            elo_away = teams_data[away_code]["elo"]
            p_home = 1.0 / (1.0 + 10 ** ((elo_away - elo_home) / 400.0))
            p_away = 1.0 / (1.0 + 10 ** ((elo_home - elo_away) / 400.0))
            p_draw = max(0.01, 1.0 - p_home - p_away)
            total = p_home + p_draw + p_away
            vig = 0.29
            odds_entry = {
                "source": "derived",
                "odds": {
                    "home_win": max(1.10, round(1.0 / (p_home / total) * (1 - vig), 2)),
                    "draw": max(1.10, round(1.0 / (p_draw / total) * (1 - vig), 2)),
                    "away_win": max(1.10, round(1.0 / (p_away / total) * (1 - vig), 2)),
                },
            }
    else:
        # No odds file — use Elo-derived odds
        teams_data = load_teams()
        teams = prediction["teams"]
        home_code = teams["home"]["code"]
        away_code = teams["away"]["code"]
        elo_home = teams_data[home_code]["elo"]
        elo_away = teams_data[away_code]["elo"]
        p_home = 1.0 / (1.0 + 10 ** ((elo_away - elo_home) / 400.0))
        p_away = 1.0 / (1.0 + 10 ** ((elo_home - elo_away) / 400.0))
        p_draw = max(0.01, 1.0 - p_home - p_away)
        total = p_home + p_draw + p_away
        vig = 0.29
        odds_entry = {
            "source": "elo_derived",
            "odds": {
                "home_win": max(1.10, round(1.0 / (p_home / total) * (1 - vig), 2)),
                "draw": max(1.10, round(1.0 / (p_draw / total) * (1 - vig), 2)),
                "away_win": max(1.10, round(1.0 / (p_away / total) * (1 - vig), 2)),
            },
        }

    analysis = analyze_single_match(prediction, odds_entry, bankroll)

    if args.json:
        print(json.dumps(analysis, ensure_ascii=False, indent=2))
    else:
        print_analysis(analysis)
    print()


if __name__ == "__main__":
    main()
