# 2026 FIFA World Cup Predictor

> A rational prediction engine for the 2026 FIFA World Cup (USA / Canada / Mexico), powered by **Elo ratings + Poisson scoreline models + Monte Carlo simulation**, with an integrated **Kelly criterion investment engine**.

**Model Version**: `2026.6` | **Tournament**: 48 teams, 12 groups → 32-team knockout

---

## Architecture

```
Elo Ratings
    ↓
Agent Intelligence (injuries, form, weather) → bounded correction (±80 Elo, ±0.35 goals)
    ↓
Goal Supremacy → Poisson λ decomposition
    ↓
Knockout-engine (split-half negative binomial Phase 1/2, underdog inflation)
    ↓
Football Randomness (Shock Points mixing, variance amplification)
    ↓
Monte Carlo Simulation (10k iterations, tournament-wide)
    ↓
Investment Engine (Half-Kelly, 5% cap, 200 CNY max, sequential allocation)
```

## Features

| Layer | Description |
|-------|-------------|
| **Elo Ratings** | 48-team Elo base (~1500–2150), auto-updated after every match via `elo_update.py` |
| **Poisson Scoreline** | Goal expectation derived from Elo gap via calibrated `SUP_SCALE`, truncation at 8 goals |
| **Knockout Engine** | Phase 1/2 split-half + negative-binomial for extra-time; underdog inflation at 1.30× |
| **Shock Points** | 5-point discrete shock distribution (–2σ to +2σ) mixing instead of pure Gaussian, prevents overconfidence |
| **Half-time** | Independent half-time model (`HALF_TOTAL_GOALS=0.7`, `HALF_SUP_SCALE=85.0`) |
| **Penalty Path** | Elo-weighted penalty shootout (scale 600, near 50/50) |
| **Intelligence Overlay** | Team-level `elo_delta` (±80) + match-level `goal_delta` (±0.35) from injury/form/tactical intel |
| **Weather Amplifier** | `weather.py` applies variance inflation for rain/wind/extreme conditions |
| **Live Odds** | `odds.py` fetches real-time 1X2 odds from sporttery.cn, derives fair probabilities + over/under |
| **Investment Engine** | Half-Kelly (k=0.5) with 5% single-bet cap, 200 CNY absolute cap, 30% daily exposure limit |
| **Calibration** | Grid-search `calibrate.py` on 77 group-stage matches (Brier 0.1259 → 0.0941, –25.3%) |
| **Benchmark** | `benchmark.py` tracks performance vs baseline, generates calibration report |

## Quick Start

**Zero dependencies** — Python 3.8+ standard library only.

```bash
git clone https://github.com/your-username/worldcup-2026-predictor.git
cd worldcup-2026-predictor
```

### Predict a single match

```bash
# Group stage (90-minute win/draw/loss)
python scripts/predict.py match ARG BRA

# Knockout stage (includes extra-time + penalty advancement)
python scripts/predict.py match ARG BRA --knockout

# JSON output (for downstream consumption)
python scripts/predict.py match ARG BRA --knockout --json
```

### Predict tournament-wide

```bash
python scripts/predict.py group C              # Group C standings + R32 odds
python scripts/predict.py champion --sims 10000 # Full tournament champion odds
python scripts/predict.py route ARG --sims 5000 # One team's route to the final
python scripts/predict.py bracket               # One sampled knockout bracket
```

### Update Elo after matches

```bash
# Add new results to data/live/results.json, then:
python scripts/elo_update.py           # apply + save
python scripts/elo_update.py --dry-run # preview only
python scripts/elo_update.py --reset   # reset to baseline
```

### Fetch live odds & invest

```bash
python scripts/odds.py                           # Fetch latest 1X2 odds
python scripts/predict.py match FRA ENG --json > pred.json
python scripts/invest.py --prediction pred.json --odds data/live/odds.json
```

### Calibrate & benchmark

```bash
python scripts/calibrate.py --grid-path data/live/results.json
python scripts/benchmark.py
```

## Project Structure

```
.
├── README.md
├── model.md                          # Full mathematical model documentation
├── data/
│   ├── results.json                  # Baseline group-stage results
│   └── live/
│       ├── teams.json                # 48-team Elo ratings (post-calibration)
│       ├── results.json              # All match results (locked by stage)
│       ├── odds.json                 # Live odds snapshot (sporttery.cn)
│       ├── intelligence.json         # Agent-supplied intel (injuries, form, etc.)
│       ├── elo_updated.json          # Elo change log
│       ├── calibration_report.json   # Grid-search calibration results
│       └── benchmark_report.json     # Prediction accuracy benchmark
├── references/
│   ├── teams.json                    # 48-team baseline data
│   └── model.md                      # Model documentation (copy)
└── scripts/
    ├── predict.py                    # Core prediction engine
    ├── invest.py                     # Kelly criterion investment engine
    ├── odds.py                       # Live odds fetcher + fair probability derivation
    ├── weather.py                    # Weather variance amplifier
    ├── elo_update.py                 # Post-match Elo feedback update
    ├── calibrate.py                  # Grid-search parameter calibration
    └── benchmark.py                  # Prediction accuracy benchmark
```

## Calibrated Parameters (v2026.6)

| Parameter | Value | Description |
|-----------|-------|-------------|
| `AVG_GOALS` | 3.4 | Tournament-average total goals |
| `HOME_ADV` | 0.5 | Host nation extra expected goals |
| `SUP_SCALE` | 85.0 | Elo points per ~1 goal of supremacy |
| `MATCH_SHOCK_SD` | 0.40 | Per-match form/tactics shock |
| `PROBABILITY_SHRINK` | 0.0 | No shrinkage (Poisson already calibrated) |
| `GOAL_SUPREMACY_CAP` | 2.5 | Max goal supremacy |
| `K_FACTOR` | 32/40 | Elo K (32 group, 40 knockout) |
| `KNOCKOUT_GOAL_MULTIPLIER` | 0.92 | Knockout goal suppression |
| `HALF_TOTAL_GOALS` | 0.7 | Half-time goal baseline |
| `UNDERDOG_INFLATION` | 1.30 | Underdog variance boost (knockout) |
| `BASE_KNOCKOUT_VARIANCE` | 1.8 | Negative-binomial base variance |
| `MAX_ELO_INTEL_DELTA` | ±80 | Intelligence Elo correction cap |
| `MAX_GOAL_INTEL_DELTA` | ±0.35 | Intelligence goal correction cap |

## Investment Parameters (v2026.7)

| Parameter | Value |
|-----------|-------|
| Kelly fraction | 0.5 (Half-Kelly) |
| Single bet cap | 5% of bankroll |
| Absolute cap | 200 CNY |
| Daily exposure | 30% max |
| Default bankroll | 10,000 CNY |

## JSON Output Schema

```json
{
  "model_version": "2026.6",
  "teams": { "home": {...}, "away": {...} },
  "expected_goals": { "FRA": 2.20, "ENG": 1.61 },
  "probabilities": {
    "home_win": 0.493, "draw": 0.192, "away_win": 0.316
  },
  "main_prediction": {
    "type": "advancement",
    "advancement_probabilities": { "FRA": 0.605, "ENG": 0.395 },
    "regulation_score": { "home": 1, "away": 0, "probability": 0.078 }
  },
  "score_distribution": [...],
  "half_time": { "probabilities": {...}, "score_distribution": [...] },
  "penalty_path": { "winner": "FRA", "home_penalties": 5, "away_penalties": 4 },
  "intelligence": { "confidence": 1.0, "goal_delta": {...}, "factors": [...] },
  "reasons": [...]
}
```

## Model Philosophy

This is a **rational, probabilistic** engine — not a "who will win" oracle. Every output is a probability distribution. The model explicitly models football's inherent randomness through Poisson scorelines, shock point mixing, and negative-binomial variance amplification. Upsets are not bugs; they are baked into the probability mass.

Predictions are for reference only. Gamble responsibly.

## License

MIT
