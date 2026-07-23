#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2026 World Cup — 赔率采集与大小球推导模块 (v2026.8)
竞彩官网实时赔率 + 泊松比分分布推导 P(>2.5)

用法:
  python scripts/odds.py                    # 全量爬取 → data/live/odds.json
  python scripts/odds.py --match FRA ESP    # 单场查询
  python scripts/odds.py --source mock      # 离线模拟数据
  python scripts/odds.py --json             # JSON 输出
"""

import json, math, os, sys, argparse, ssl, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

# ── 路径与常量 ──────────────────────────────────────────────────────────────
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ODDS_PATH = os.path.join(BASE, "data", "live", "odds.json")
TEAMS_PATH = os.path.join(BASE, "data", "live", "teams.json")
LOTTERY_VIG = 0.29
AVG_GOALS = 3.4
HOME_ADV = 0.5
SUP_SCALE = 85.0
GOAL_SUPREMACY_CAP = 2.2
MIN_EXPECTED_GOALS = 0.25
MAX_GOALS = 8

SHOCK_POINTS = [
    (-2.0, 0.0545), (-1.0, 0.2442), (0.0, 0.4026),
    (1.0, 0.2442),  (2.0, 0.0545),
]

LOTTERY_API_URL = (
    "https://webapi.sporttery.cn/gateway/jc/football/"
    "getMatchCalculatorV1.qry?poolCode=hhad,had&channel=c"
)
API_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": "https://www.sporttery.cn",
    "Referer": "https://www.sporttery.cn/",
}

# ── 中文队名 → FIFA代码 映射 ────────────────────────────────────────────────
CN_NAME_MAP = {
    "英格兰": "ENG", "法国": "FRA", "西班牙": "ESP", "阿根廷": "ARG",
    "巴西": "BRA", "德国": "GER", "葡萄牙": "POR", "荷兰": "NED",
    "比利时": "BEL", "克罗地亚": "CRO", "乌拉圭": "URU",
    "摩洛哥": "MAR", "塞内加尔": "SEN", "日本": "JPN", "韩国": "KOR",
    "墨西哥": "MEX", "美国": "USA", "加拿大": "CAN",
    "瑞典": "SWE", "挪威": "NOR", "瑞士": "SUI",
    "奥地利": "AUT", "土耳其": "TUR", "捷克": "CZE",
    "苏格兰": "SCO", "埃及": "EGY", "加纳": "GHA",
    "科特迪瓦": "CIV", "突尼斯": "TUN", "阿尔及利亚": "ALG",
    "南非": "RSA", "刚果民主共和国": "COD", "佛得角": "CPV",
    "澳大利亚": "AUS", "伊朗": "IRN", "沙特阿拉伯": "KSA",
    "卡塔尔": "QAT", "伊拉克": "IRQ", "约旦": "JOR",
    "乌兹别克斯坦": "UZB", "新西兰": "NZL",
    "哥伦比亚": "COL", "厄瓜多尔": "ECU", "巴拉圭": "PAR",
    "巴拿马": "PAN", "海地": "HAI", "库拉索": "CUW",
    "波黑": "BIH", "中国": "CHN",
}

def clamp(v, lo, hi): return max(lo, min(hi, v))
def _pmf(k, lam): return math.exp(-lam) * lam**k / math.factorial(k)

def load_teams():
    with open(TEAMS_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    return raw["teams"]

# ── 泊松比分分布 → 大小球 ───────────────────────────────────────────────────
def compute_score_distribution(elo_home, elo_away, host_home=False, host_away=False):
    sup = clamp((elo_home - elo_away) / SUP_SCALE, -GOAL_SUPREMACY_CAP, GOAL_SUPREMACY_CAP)
    la = AVG_GOALS / 2 + sup / 2 + (HOME_ADV if host_home else 0)
    lb = AVG_GOALS / 2 - sup / 2 + (HOME_ADV if host_away else 0)
    la = max(MIN_EXPECTED_GOALS, la)
    lb = max(MIN_EXPECTED_GOALS, lb)

    score_probs = {}
    for z, weight in SHOCK_POINTS:
        sla = max(MIN_EXPECTED_GOALS, la + z * 0.35 / 2)
        slb = max(MIN_EXPECTED_GOALS, lb - z * 0.35 / 2)
        for i in range(MAX_GOALS + 1):
            for j in range(MAX_GOALS + 1):
                p = weight * _pmf(i, sla) * _pmf(j, slb)
                score_probs[(i, j)] = score_probs.get((i, j), 0.0) + p

    total = sum(score_probs.values())
    if total > 0:
        score_probs = {k: v / total for k, v in score_probs.items()}
    return score_probs, la, lb

def over_under_probs(score_probs):
    over = sum(p for (i, j), p in score_probs.items() if i + j > 2.5)
    under = sum(p for (i, j), p in score_probs.items() if i + j < 2.5)
    exact = sum(p for (i, j), p in score_probs.items() if i + j == 2.5)
    if over + under > 0:
        over += exact * over / (over + under)
        under += exact * under / (over + under)
    return over, under

def derive_ou_odds(over_prob, vig=LOTTERY_VIG):
    fair_o = 1.0 / over_prob if over_prob > 0 else 99.0
    fair_u = 1.0 / (1 - over_prob) if (1 - over_prob) > 0 else 99.0
    return round(fair_o * (1 - vig), 2), round(fair_u * (1 - vig), 2)

# ── 竞彩 API 调用 ───────────────────────────────────────────────────────────
def _resolve_team(name, teams):
    """中文名/英文名 → FIFA 代码，非世界杯队返回 None"""
    if not name:
        return None
    if name in CN_NAME_MAP and CN_NAME_MAP[name] in teams:
        return CN_NAME_MAP[name]
    upper = name.upper()
    if upper in teams:
        return upper
    for code, t in teams.items():
        if t.get("name_cn", "") == name:
            return code
        if t.get("name", "").lower() == name.lower():
            return code
    return None

def fetch_lottery_odds(teams):
    """从竞彩官网实时爬取赔率。

    Returns: list[dict]
    """
    entries = []
    bj_now = datetime.now(timezone(timedelta(hours=8)))

    try:
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request(LOTTERY_API_URL, headers=API_HEADERS)
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        print(f"[odds] 网络错误: {e}", file=sys.stderr)
        return entries
    except json.JSONDecodeError as e:
        print(f"[odds] 数据解析失败: {e}", file=sys.stderr)
        return entries

    if not raw.get("success"):
        err = raw.get("errorMessage", raw.get("errorCode", "未知"))
        print(f"[odds] API 失败: {err}", file=sys.stderr)
        return entries

    for league in raw.get("value", {}).get("matchInfoList", []):
        for m in league.get("subMatchList", []):
            home_name = m.get("homeTeamAbbName", "")
            away_name = m.get("awayTeamAbbName", "")
            home_code = _resolve_team(home_name, teams)
            away_code = _resolve_team(away_name, teams)

            if home_code is None and away_code is None:
                continue  # 非世界杯参赛队（如俱乐部比赛）

            had = m.get("had", {})
            sp_win = float(had.get("h", 0) or 0)
            sp_draw = float(had.get("d", 0) or 0)
            sp_loss = float(had.get("a", 0) or 0)
            if sp_win <= 0 or sp_draw <= 0 or sp_loss <= 0:
                continue

            entry = {
                "source": "lottery_gov_cn",
                "match_id": str(m.get("matchId", "")),
                "match_num": m.get("matchNumStr", ""),
                "home": home_code if home_code else home_name,
                "away": away_code if away_code else away_name,
                "home_name_raw": home_name,
                "away_name_raw": away_name,
                "match_date": m.get("matchDate", ""),
                "league": league.get("leagueAbbName", ""),
                "market": "1X2",
                "odds": {"home_win": sp_win, "draw": sp_draw, "away_win": sp_loss},
                "fetched_at": bj_now.isoformat(),
            }

            hhad = m.get("hhad", {})
            hl_h = float(hhad.get("h", 0) or 0)
            hl_d = float(hhad.get("d", 0) or 0)
            hl_a = float(hhad.get("a", 0) or 0)
            if hl_h > 0 and hl_d > 0 and hl_a > 0:
                entry["hhad"] = {
                    "goal_line": hhad.get("goalLine", ""),
                    "home_win": hl_h, "draw": hl_d, "away_win": hl_a,
                }

            entries.append(entry)

    wc_count = sum(1 for e in entries if e["home"] in teams and e["away"] in teams)
    print(f"[odds] 采集成功: {len(entries)} 场, 世界杯 {wc_count} 场", file=sys.stderr)
    return entries

def mock_odds(teams):
    """生成全量模拟赔率（基于 Elo）。"""
    codes = list(teams.keys())
    entries = []
    bj_now = datetime.now(timezone(timedelta(hours=8)))
    for i in range(len(codes)):
        for j in range(i + 1, len(codes)):
            a, b = codes[i], codes[j]
            ea, eb = teams[a]["elo"], teams[b]["elo"]
            ph = 1.0 / (1.0 + 10 ** ((eb - ea) / 400.0))
            pa = 1.0 / (1.0 + 10 ** ((ea - eb) / 400.0))
            pd = max(0.01, min(1.0 - ph - pa, 0.40))
            t = ph + pd + pa
            ph, pd, pa = ph / t, pd / t, pa / t
            entries.append({
                "source": "mock", "match_id": f"mock_{a}_{b}",
                "home": a, "away": b,
                "home_name_raw": "", "away_name_raw": "",
                "match_date": "", "league": "World Cup", "market": "1X2",
                "odds": {
                    "home_win": max(1.10, round(1.0 / ph * (1 - LOTTERY_VIG), 2)),
                    "draw":     max(1.10, round(1.0 / pd * (1 - LOTTERY_VIG), 2)),
                    "away_win": max(1.10, round(1.0 / pa * (1 - LOTTERY_VIG), 2)),
                },
                "fetched_at": bj_now.isoformat(),
            })
    return entries

# ── 后处理 ───────────────────────────────────────────────────────────────────
def enrich_over_under(teams, entries):
    for e in entries:
        h, a = e["home"], e["away"]
        if h not in teams or a not in teams:
            e["over_under"] = None; continue
        host_h = teams[h].get("host", False)
        host_a = teams[a].get("host", False)
        sp, la, lb = compute_score_distribution(teams[h]["elo"], teams[a]["elo"], host_h, host_a)
        op, up = over_under_probs(sp)
        oo, uo = derive_ou_odds(op)
        e["over_under"] = {
            "line": 2.5, "over_probability": round(op, 4),
            "under_probability": round(up, 4),
            "derived_over_odds": oo, "derived_under_odds": uo,
            "expected_goals_home": round(la, 3),
            "expected_goals_away": round(lb, 3),
        }
    return entries

def enrich_fair_probs(entries):
    for e in entries:
        o = e["odds"]
        i_h, i_d, i_a = 1.0/o["home_win"], 1.0/o["draw"], 1.0/o["away_win"]
        total = i_h + i_d + i_a
        if total <= 0: i_h, i_d, i_a = 0.33, 0.34, 0.33; total = 1
        e["fair_probabilities"] = {
            "home_win": round(i_h/total, 4),
            "draw": round(i_d/total, 4),
            "away_win": round(i_a/total, 4),
        }
    return entries

def save_odds(entries):
    src = entries[0]["source"] if entries else "empty"
    output = {
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
        "source": src, "total_matches": len(entries),
        "note": "赔率来源于竞彩官网 sporttery.cn，大小球由泊松比分分布推导。",
        "matches": entries,
    }
    os.makedirs(os.path.dirname(ODDS_PATH), exist_ok=True)
    with open(ODDS_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    return ODDS_PATH

# ── 单场查询 ────────────────────────────────────────────────────────────────
def query_match(teams, home_code, away_code, source="lottery"):
    if source == "mock":
        entries = mock_odds(teams)
    else:
        entries = fetch_lottery_odds(teams)

    for e in entries:
        if e["home"] == home_code and e["away"] == away_code:
            return enrich_over_under(teams, [e])[0]

    # fallback: Elo 推导
    ea, eb = teams[home_code]["elo"], teams[away_code]["elo"]
    ph = 1.0 / (1.0 + 10**((eb-ea)/400.0))
    pa = 1.0 / (1.0 + 10**((ea-eb)/400.0))
    pd = max(0.01, 1.0-ph-pa)
    t = ph+pd+pa; ph/=t; pd/=t; pa/=t
    v = 1 - LOTTERY_VIG
    entry = {
        "source": "elo_derived",
        "match_id": f"derived_{home_code}_{away_code}",
        "home": home_code, "away": away_code,
        "home_name_raw": "", "away_name_raw": "",
        "match_date": "", "league": "", "market": "1X2",
        "odds": {
            "home_win": max(1.10, round(1.0/ph * v, 2)),
            "draw":     max(1.10, round(1.0/pd * v, 2)),
            "away_win": max(1.10, round(1.0/pa * v, 2)),
        },
    }
    return enrich_over_under(teams, [entry])[0]

# ── 主入口 ──────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="世界杯赔率采集与大小球推导")
    p.add_argument("--match", nargs=2, metavar=("HOME", "AWAY"))
    p.add_argument("--source", choices=["lottery","mock"], default="lottery")
    p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true",
                   help="包含全部比赛（默认仅世界杯参赛队）")
    args = p.parse_args()
    teams = load_teams()

    if args.match:
        h, a = args.match
        # 名称解析
        for code, t in teams.items():
            if t["name"].lower() == h.lower() or t.get("name_cn","") == h or code.lower() == h.lower():
                h = code; break
            if t["name"].lower() == a.lower() or t.get("name_cn","") == a or code.lower() == a.lower():
                a = code
        if h not in teams: raise SystemExit(f"未找到: {args.match[0]}")
        if a not in teams: raise SystemExit(f"未找到: {args.match[1]}")

        e = query_match(teams, h, a, args.source)
        if args.json:
            print(json.dumps(e, ensure_ascii=False, indent=2)); return
        print(f"\n{teams[h].get('name_cn',h)} vs {teams[a].get('name_cn',a)}")
        print(f"  来源: {e['source']}")
        o = e["odds"]
        print(f"  胜平负: {o['home_win']}/{o['draw']}/{o['away_win']}")
        if "fair_probabilities" in e:
            fp = e["fair_probabilities"]
            print(f"  公允概率: 主{fp['home_win']:.1%} 平{fp['draw']:.1%} 客{fp['away_win']:.1%}")
        if "hhad" in e:
            hh = e["hhad"]
            print(f"  让球({hh['goal_line']}): {hh['home_win']}/{hh['draw']}/{hh['away_win']}")
        if e.get("over_under"):
            ou = e["over_under"]
            print(f"  大小球2.5: 大{ou['over_probability']:.1%} 小{ou['under_probability']:.1%}")
            print(f"  推导赔率: 大{ou['derived_over_odds']} 小{ou['derived_under_odds']}")
        print()
        return

    entries = mock_odds(teams) if args.source == "mock" else fetch_lottery_odds(teams)
    if not args.all:
        entries = [e for e in entries if e["home"] in teams and e["away"] in teams]
    entries = enrich_over_under(teams, entries)
    entries = enrich_fair_probs(entries)
    path = save_odds(entries) if entries else None

    if args.json:
        print(json.dumps({
            "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
            "total_matches": len(entries),
            "matches": entries,
        }, ensure_ascii=False, indent=2))
        return

    print(f"\n赔率采集完成")
    print(f"  来源: {args.source}")
    print(f"  场次: {len(entries)}")
    if path: print(f"  路径: {path}")
    if entries:
        e0 = entries[0]
        print(f"  首场: {e0['home']} vs {e0['away']} "
              f"{e0['odds']['home_win']}/{e0['odds']['draw']}/{e0['odds']['away_win']}")
    print()

if __name__ == "__main__":
    main()
