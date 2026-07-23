"""
Weather factor injection for World Cup predictions.
Call `python scripts/weather.py` to fetch weather for all upcoming matches
and inject goal_delta adjustments into intelligence.json.

Usage:
    python scripts/weather.py [--match HOME AWAY]
    python scripts/weather.py [--source manual|auto]  # manual = use built-in data, auto = fetch online

The script updates intelligence.json in:
    - intel/ (or root)
    - data/live/
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime

# --- Weather → Variance Amplifier mapping ---
# v2026.4: Weather no longer shifts goal_delta (the directional assumption was wrong).
# Instead, bad weather amplifies match variance — more chaos, wider score distributions,
# higher probability of underdog scoring. Good weather = standard conditions.
#
# variance_amplifier: multiplier on Negative Binomial dispersion
#   1.0 = standard (Poisson-like)
#   1.2 = mild chaos (light rain)
#   1.4 = moderate chaos (showers, wind)
#   1.5+ = high chaos (heavy rain, snow)
WEATHER_RULES = {
    "heavy_rain":      (0.0, 0.0, 1.5, "大雨，场地积水→随机性大幅上升，弱队进球概率↑"),
    "light_rain":      (0.0, 0.0, 1.2, "小雨，场地略滑→轻微增加意外"),
    "showers":         (0.0, 0.0, 1.4, "阵雨，间歇湿滑→比赛节奏打断，比分更分散"),
    "high_temp":       (0.0, 0.0, 1.3, "高温→体能消耗不均，波动上升"),
    "extreme_heat":    (0.0, 0.0, 1.5, "极端高温→严重考验体能分布"),
    "strong_wind":     (0.0, 0.0, 1.35, "强风→长传轨迹随机化，远射意外增多"),
    "snow":            (0.0, 0.0, 1.6, "雪战→严重干扰，偶然性最大化"),
    "indoor":          (0.0, 0.0, 1.0, "顶棚关闭/室内→标准条件"),
    "clear":           (0.0, 0.0, 1.0, "晴朗→标准条件"),
    "overcast":        (0.0, 0.0, 1.0, "阴天→标准条件"),
}

# --- Stadium weather database (hardcoded for reliability) ---
# Format: STADIUM_NAME: {city, surface, typical_june_weather}
STADIUMS = {
    "Lumen Field":      {"city": "Seattle", "surface": "FieldTurf", "notes": "阵雨多发"},
    "Levi's Stadium":   {"city": "Santa Clara", "surface": "Natural Grass", "notes": "夏季高温"},
    "SoFi Stadium":     {"city": "Los Angeles", "surface": "Artificial", "notes": "地中海气候，温和"},
    "AT&T Stadium":     {"city": "Arlington", "surface": "Artificial", "notes": "有顶棚可关闭"},
    "Mercedes-Benz":    {"city": "Atlanta", "surface": "FieldTurf", "notes": "顶棚关闭时无天气影响"},
    "MetLife Stadium":  {"city": "New Jersey", "surface": "FieldTurf", "notes": "夏季湿热"},
    "NRG Stadium":      {"city": "Houston", "surface": "Artificial", "notes": "有顶棚，高温高湿"},
    "Arrowhead Stadium":{"city": "Kansas City", "surface": "Natural Grass", "notes": "夏季雷暴"},
    "Gillette Stadium": {"city": "Boston", "surface": "FieldTurf", "notes": "温和宜人"},
    "Lincoln Financial":{"city": "Philadelphia", "surface": "Natural Grass", "notes": "夏季湿热"},
    "Hard Rock Stadium":{"city": "Miami", "surface": "Natural Grass", "notes": "高温高湿，雷暴"},
    "BC Place":         {"city": "Vancouver", "surface": "Artificial", "notes": "有顶棚可关闭"},
    "Estadio Azteca":   {"city": "Mexico City", "surface": "Natural Grass", "notes": "高原，海拔2240m"},
    "BMO Field":        {"city": "Toronto", "surface": "Hybrid Grass", "notes": "夏季温和"},
}

# --- Default match → stadium mapping ---
MATCH_STADIUMS = {
    ("BEL", "SEN"): "Lumen Field",
    ("USA", "BIH"): "Levi's Stadium",
    ("ENG", "COD"): "Mercedes-Benz",
    ("ESP", "AUT"): "SoFi Stadium",
    ("POR", "CRO"): "BMO Field",
    ("SUI", "ALG"): "BC Place",
}


def load_intel(intel_path):
    with open(intel_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_intel(intel_path, data):
    with open(intel_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def inject_weather(intel_data, match_key, condition, stadium_info):
    """Inject weather variance amplifier into intelligence.json.
    
    v2026.4: Weather no longer applies goal_delta shift. Instead, it sets a
    variance_amplifier that predict.py reads to widen score distributions.
    
    intelligence.json structure:
      matches: list of {teams: [HOME, AWAY], goal_delta: {HOME: x, AWAY: y}, factors: [...], notes: [...], weather: {...}}
    """
    home, away = match_key
    rule = WEATHER_RULES.get(condition)
    if not rule:
        print(f"  ⚠ Unknown weather condition: {condition}")
        return intel_data, 0.0, 0.0

    home_delta, away_delta, variance_amplifier, description = rule

    # Build weather factor entry
    factor = {
        "type": "weather",
        "team": "both",
        "impact": "minor" if variance_amplifier < 1.3 else ("moderate" if variance_amplifier < 1.5 else "high"),
        "summary": f"{stadium_info.get('notes', '')} — {description}" if stadium_info else description,
        "source": f"weather.py v2026.4 @ {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "variance_amplifier": variance_amplifier,
    }

    # Find or create match entry in list
    if "matches" not in intel_data:
        intel_data["matches"] = []

    match_entry = None
    for m in intel_data["matches"]:
        teams = m.get("teams", [])
        if len(teams) == 2 and teams[0] == home and teams[1] == away:
            match_entry = m
            break

    if match_entry is None:
        match_entry = {
            "teams": [home, away],
            "goal_delta": {},
            "factors": [],
            "notes": [],
        }
        intel_data["matches"].append(match_entry)

    # Remove existing weather factors to avoid duplication
    match_entry["factors"] = [f for f in match_entry.get("factors", []) if f.get("type") != "weather"]

    # Add new weather factor
    match_entry["factors"].append(factor)

    # goal_delta is NOT modified by weather in v2026.4.
    # Weather effect is now captured by variance_amplifier read by predict.py

    # Update weather field for display
    match_entry["weather"] = {
        "venue": stadium_info.get("city", "") + " — " + (stadium_info.get("name", "")),
        "condition": condition.replace("_", " ").title(),
        "effect": description,
        "variance_amplifier": variance_amplifier,
    }

    # Update notes
    notes = match_entry.get("notes", [])
    weather_note = f"WEATHER(v2026.4): {stadium_info.get('city', 'Unknown')} — {description}（方差放大 {variance_amplifier:.1f}x）"
    notes = [n for n in notes if not n.startswith("WEATHER")]
    notes.append(weather_note)
    match_entry["notes"] = notes

    return intel_data, 0.0, 0.0  # goal_delta is zero for weather


def classify_weather(description):
    """Classify a weather string into a rule key."""
    desc = description.lower()
    if "heavy rain" in desc or "暴雨" in desc:
        return "heavy_rain"
    if "showers" in desc or "阵雨" in desc:
        return "showers"
    if "light rain" in desc or "小雨" in desc or "drizzle" in desc:
        return "light_rain"
    if ("high temp" in desc or "高温" in desc) and ("extreme" not in desc):
        return "high_temp"
    if "extreme" in desc and "heat" in desc:
        return "extreme_heat"
    if "snow" in desc or "雪" in desc:
        return "snow"
    if "wind" in desc or "风" in desc:
        return "strong_wind"
    if "indoor" in desc or "closed" in desc or "顶棚" in desc:
        return "indoor"
    if "clear" in desc or "sunny" in desc or "晴朗" in desc:
        return "clear"
    return "overcast"


def run_all(intel_dir):
    """Process all known matches."""
    intel_path = os.path.join(intel_dir, "intelligence.json")
    if not os.path.exists(intel_path):
        print(f"intelligence.json not found at {intel_path}")
        return

    intel_data = load_intel(intel_path)

    for (home, away), stadium in MATCH_STADIUMS.items():
        stadium_info = STADIUMS.get(stadium, {})
        notes = stadium_info.get("notes", "")
        condition = classify_weather(notes)

        intel_data, _, _ = inject_weather(intel_data, (home, away), condition, stadium_info)
        rule = WEATHER_RULES.get(condition, (0, 0, 1.0, ""))
        va = rule[2]
        print(f"  {home} vs {away} @ {stadium}: {condition} → variance {va:.1f}x")

    save_intel(intel_path, intel_data)

    # Sync to data/live/
    live_dir = os.path.join(intel_dir, "data", "live")
    if os.path.exists(os.path.join(live_dir, "intelligence.json")):
        save_intel(os.path.join(live_dir, "intelligence.json"), intel_data)
        print("  Synced to data/live/intelligence.json")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--match" and len(sys.argv) >= 4:
        # Single match mode
        home, away = sys.argv[2], sys.argv[3]
        stadium = MATCH_STADIUMS.get((home, away), "Unknown")
        condition_key = classify_weather(STADIUMS.get(stadium, {}).get("notes", ""))
        rule = WEATHER_RULES.get(condition_key, (0, 0, 1.0, ""))

        intel_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        intel_path = os.path.join(intel_dir, "intelligence.json")
        if not os.path.exists(intel_path):
            intel_path = os.path.join(intel_dir, "intelligence.json")

        intel_data = load_intel(intel_path)
        intel_data, _, _ = inject_weather(intel_data, (home, away), condition_key, STADIUMS.get(stadium, {}))
        save_intel(intel_path, intel_data)
        print(f"{home} vs {away} → {condition_key}: variance {rule[2]:.1f}x")

    else:
        # Batch mode
        intel_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        print(f"Weather injection — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print("="*60)
        run_all(intel_dir)
        print("="*60)
        print("Done.")
