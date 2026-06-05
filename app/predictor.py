"""Motor preditivo do GolCerto 2026.

Usa modelo de Poisson bivariado (Dixon-Coles) calibrado com odds de mercado.
Implementado em Python puro — sem scipy, sem dependências externas.
"""
import math
from typing import Any
from dataclasses import dataclass


@dataclass
class MatchPrediction:
    home_win_prob: float
    draw_prob: float
    away_win_prob: float
    home_goals_expected: float
    away_goals_expected: float
    top_scores: list[dict]
    confidence: float
    model_details: dict


# ── Força base dos times (modelo multiplicativo Dixon-Coles) ──────────────────
# attack > 1.0 = marca acima da média | defense < 1.0 = defesa forte
BASE_TEAM_STRENGTH: dict[str, dict[str, float]] = {
    "Brazil":       {"attack": 1.55, "defense": 0.72},
    "France":       {"attack": 1.50, "defense": 0.76},
    "Argentina":    {"attack": 1.45, "defense": 0.80},
    "England":      {"attack": 1.40, "defense": 0.82},
    "Germany":      {"attack": 1.38, "defense": 0.85},
    "Spain":        {"attack": 1.35, "defense": 0.80},
    "Portugal":     {"attack": 1.30, "defense": 0.88},
    "Netherlands":  {"attack": 1.28, "defense": 0.86},
    "Belgium":      {"attack": 1.22, "defense": 0.92},
    "Croatia":      {"attack": 1.18, "defense": 0.90},
    "Denmark":      {"attack": 1.15, "defense": 0.88},
    "Switzerland":  {"attack": 1.12, "defense": 0.90},
    "Uruguay":      {"attack": 1.15, "defense": 0.94},
    "Colombia":     {"attack": 1.12, "defense": 0.96},
    "Serbia":       {"attack": 1.10, "defense": 0.98},
    "Japan":        {"attack": 1.05, "defense": 1.00},
    "Morocco":      {"attack": 1.02, "defense": 0.96},
    "USA":          {"attack": 1.08, "defense": 1.02},
    "Mexico":       {"attack": 0.95, "defense": 1.10},
    "South Korea":  {"attack": 0.98, "defense": 1.08},
    "Senegal":      {"attack": 0.95, "defense": 1.02},
    "Poland":       {"attack": 1.00, "defense": 1.05},
    "Australia":    {"attack": 0.88, "defense": 1.12},
    "Ecuador":      {"attack": 0.90, "defense": 1.10},
    "Canada":       {"attack": 0.92, "defense": 1.12},
    "Wales":        {"attack": 0.92, "defense": 1.04},
    "Ghana":        {"attack": 0.85, "defense": 1.18},
    "Cameroon":     {"attack": 0.82, "defense": 1.20},
    "Tunisia":      {"attack": 0.82, "defense": 1.15},
    "Iran":         {"attack": 0.75, "defense": 1.12},
    "Saudi Arabia": {"attack": 0.78, "defense": 1.18},
    "Qatar":        {"attack": 0.65, "defense": 1.30},
}

HOME_ADVANTAGE = 1.06


def _poisson_pmf(k: int, lam: float) -> float:
    """Probabilidade de Poisson P(X=k) com média lam. Python puro."""
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def _dixon_coles_correction(h: int, a: int, mu_h: float, mu_a: float, rho: float = -0.13) -> float:
    """Correção Dixon-Coles para placares baixos."""
    if h == 0 and a == 0:
        return 1 - mu_h * mu_a * rho
    elif h == 0 and a == 1:
        return 1 + mu_h * rho
    elif h == 1 and a == 0:
        return 1 + mu_a * rho
    elif h == 1 and a == 1:
        return 1 - rho
    return 1.0


def _get_team_strength(team_name: str, recent_matches: list[dict] | None = None) -> dict[str, float]:
    """Força ajustada com partidas recentes se disponíveis."""
    base = BASE_TEAM_STRENGTH.get(team_name, {"attack": 1.10, "defense": 1.10}).copy()
    if not recent_matches:
        return base

    matches = recent_matches[:5]
    weights = [0.35, 0.25, 0.20, 0.12, 0.08]
    scored_list, conceded_list = [], []

    for i, match in enumerate(matches):
        score = match.get("score", {}).get("fullTime", {})
        is_home = match.get("homeTeam", {}).get("name") == team_name
        goals_scored   = score.get("home" if is_home else "away") or 0
        goals_conceded = score.get("away" if is_home else "home") or 0
        w = weights[i] if i < len(weights) else 0.05
        scored_list.append((goals_scored, w))
        conceded_list.append((goals_conceded, w))

    if scored_list:
        total_w = sum(w for _, w in scored_list)
        avg_scored   = sum(g * w for g, w in scored_list)   / total_w
        avg_conceded = sum(g * w for g, w in conceded_list) / total_w
        base["attack"]  = 0.6 * max(avg_scored, 0.3)   + 0.4 * base["attack"]
        base["defense"] = 0.6 * max(avg_conceded, 0.3) + 0.4 * base["defense"]

    return base


def _calibrate_with_odds(
    model_probs: tuple[float, float, float],
    odds_home: float | None,
    odds_draw: float | None,
    odds_away: float | None,
) -> tuple[float, float, float]:
    """Blend 70% modelo + 30% odds de mercado."""
    p_mh, p_md, p_ma = model_probs

    if odds_home and odds_draw and odds_away:
        raw = [1 / odds_home, 1 / odds_draw, 1 / odds_away]
        total = sum(raw)
        p_mkt_h, p_mkt_d, p_mkt_a = [r / total for r in raw]
        p_mh = 0.70 * p_mh + 0.30 * p_mkt_h
        p_md = 0.70 * p_md + 0.30 * p_mkt_d
        p_ma = 0.70 * p_ma + 0.30 * p_mkt_a

    # Normalizar
    p_mh = max(p_mh, 0.01)
    p_md = max(p_md, 0.01)
    p_ma = max(p_ma, 0.01)
    total = p_mh + p_md + p_ma
    return p_mh / total, p_md / total, p_ma / total


def _compute_confidence(
    probs: tuple[float, float, float],
    recent_home: list | None,
    recent_away: list | None,
    has_odds: bool,
) -> float:
    max_prob = max(probs)
    confidence = 40 + (max_prob - 0.33) * 120
    if recent_home and len(recent_home) >= 3:
        confidence += 8
    if recent_away and len(recent_away) >= 3:
        confidence += 8
    if has_odds:
        confidence += 6
    return round(min(max(confidence, 35), 97), 1)


def predict_match(
    home_team: str,
    away_team: str,
    odds_home: float | None = None,
    odds_draw: float | None = None,
    odds_away: float | None = None,
    recent_home: list[dict] | None = None,
    recent_away: list[dict] | None = None,
    max_goals: int = 7,
) -> MatchPrediction:
    """Predição completa usando Poisson bivariado + Dixon-Coles. Python puro."""
    str_h = _get_team_strength(home_team, recent_home)
    str_a = _get_team_strength(away_team, recent_away)

    mu_home = str_h["attack"] * str_a["defense"] * HOME_ADVANTAGE
    mu_away = str_a["attack"] * str_h["defense"]
    mu_home = max(mu_home, 0.2)
    mu_away = max(mu_away, 0.2)

    score_matrix: dict[tuple[int, int], float] = {}
    p_home_win = p_draw = p_away_win = 0.0

    for h in range(max_goals + 1):
        for a in range(max_goals + 1):
            prob = _poisson_pmf(h, mu_home) * _poisson_pmf(a, mu_away) * _dixon_coles_correction(h, a, mu_home, mu_away)
            score_matrix[(h, a)] = prob
            if h > a:
                p_home_win += prob
            elif h == a:
                p_draw += prob
            else:
                p_away_win += prob

    total = p_home_win + p_draw + p_away_win
    p_home_win /= total
    p_draw     /= total
    p_away_win /= total

    p_home_win, p_draw, p_away_win = _calibrate_with_odds(
        (p_home_win, p_draw, p_away_win), odds_home, odds_draw, odds_away
    )

    sorted_scores = sorted(score_matrix.items(), key=lambda x: x[1], reverse=True)
    top3 = [
        {"rank": i + 1, "home": h, "away": a,
         "score": f"{h} × {a}", "probability": round(prob * 100, 1)}
        for i, ((h, a), prob) in enumerate(sorted_scores[:3])
    ]

    confidence = _compute_confidence(
        (p_home_win, p_draw, p_away_win), recent_home, recent_away,
        bool(odds_home and odds_draw and odds_away)
    )

    return MatchPrediction(
        home_win_prob=round(p_home_win * 100, 1),
        draw_prob=round(p_draw * 100, 1),
        away_win_prob=round(p_away_win * 100, 1),
        home_goals_expected=round(mu_home, 2),
        away_goals_expected=round(mu_away, 2),
        top_scores=top3,
        confidence=confidence,
        model_details={
            "mu_home": round(mu_home, 3),
            "mu_away": round(mu_away, 3),
            "odds_used": bool(odds_home),
            "recent_matches_home": len(recent_home or []),
            "recent_matches_away": len(recent_away or []),
        },
    )


def predict_champion(teams: list[str]) -> list[dict[str, Any]]:
    """Probabilidade de título via simulação Monte Carlo (10.000 torneios)."""
    import random
    n_simulations = 10_000
    champion_count: dict[str, int] = {t: 0 for t in teams}

    for _ in range(n_simulations):
        remaining = list(teams)
        random.shuffle(remaining)

        while len(remaining) > 1:
            next_round = []
            for i in range(0, len(remaining), 2):
                if i + 1 >= len(remaining):
                    next_round.append(remaining[i])
                    continue
                pred = predict_match(remaining[i], remaining[i + 1])
                rand = random.random()
                if rand < pred.home_win_prob / 100:
                    next_round.append(remaining[i])
                elif rand < (pred.home_win_prob + pred.draw_prob) / 100:
                    next_round.append(remaining[i] if random.random() < 0.5 else remaining[i + 1])
                else:
                    next_round.append(remaining[i + 1])
            remaining = next_round

        if remaining:
            champion_count[remaining[0]] += 1

    results = [
        {"team": t, "probability": round(c / n_simulations * 100, 1), "rank": 0}
        for t, c in champion_count.items()
    ]
    results.sort(key=lambda x: x["probability"], reverse=True)
    for i, r in enumerate(results):
        r["rank"] = i + 1
    return results
