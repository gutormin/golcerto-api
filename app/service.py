"""Serviço principal: combina dados da API com o motor preditivo."""
import asyncio
from typing import Any
from app import football_client as fc
from app.predictor import predict_match, predict_champion, MatchPrediction
from app.config import get_flag_url


# Odds padrão por tier de partida (quando não há odds reais disponíveis)
# Serão substituídas por integração futura com odds API
_DEFAULT_ODDS = {
    "tier1_vs_tier1": (2.10, 3.30, 3.20),   # ambos top-8
    "tier1_vs_tier2": (1.65, 3.50, 4.80),   # top-8 vs resto
    "tier2_vs_tier2": (2.40, 3.10, 2.80),   # equilibrado
}

# Odds estáticas para demonstração (substituir por odds API real)
MATCH_ODDS: dict[str, dict[str, float]] = {
    "Brazil_Mexico":      {"home": 1.72, "draw": 3.80, "away": 5.20},
    "Argentina_Germany":  {"home": 2.10, "draw": 3.30, "away": 3.20},
    "England_Portugal":   {"home": 2.40, "draw": 3.25, "away": 2.80},
    "France_Spain":       {"home": 2.20, "draw": 3.40, "away": 3.10},
    "Brazil_Argentina":   {"home": 2.05, "draw": 3.35, "away": 3.50},
}


def _get_odds(home: str, away: str) -> tuple[float | None, float | None, float | None]:
    """Busca odds pré-cadastradas para uma partida."""
    key = f"{home}_{away}"
    key_rev = f"{away}_{home}"
    if odds := MATCH_ODDS.get(key):
        return odds["home"], odds["draw"], odds["away"]
    if odds := MATCH_ODDS.get(key_rev):
        return odds["away"], odds["draw"], odds["home"]  # inverter
    return None, None, None


def _parse_recent_matches(data: dict, team_name: str) -> list[dict]:
    """Extrai partidas relevantes do retorno da API."""
    matches = data.get("matches", [])
    finished = [m for m in matches if m.get("status") == "FINISHED"]
    return finished[:5]


def _format_player(player: dict) -> dict:
    """Formata dados de um jogador para o frontend."""
    pos_map = {
        "Goalkeeper": "GL",
        "Defender": "ZG",
        "Left-Back": "LE",
        "Right-Back": "LD",
        "Centre-Back": "ZG",
        "Midfielder": "MC",
        "Attacking Midfield": "MA",
        "Central Midfield": "MC",
        "Defensive Midfield": "MV",
        "Left Winger": "AT",
        "Right Winger": "AT",
        "Centre-Forward": "CA",
        "Attacker": "AT",
        "Forward": "AT",
    }
    pos_raw = player.get("position", "")
    pos_abbr = pos_map.get(pos_raw, "??")
    pos_css = {
        "GL": "pos-gk", "ZG": "pos-df", "LE": "pos-df", "LD": "pos-df",
        "MC": "pos-mf", "MA": "pos-mf", "MV": "pos-mf",
        "AT": "pos-fw", "CA": "pos-fw",
    }.get(pos_abbr, "pos-mf")

    return {
        "name": player.get("name", ""),
        "shirt_number": player.get("shirtNumber"),
        "position": pos_abbr,
        "position_css": pos_css,
        "nationality": player.get("nationality", ""),
    }


async def get_matches_with_predictions(stage: str | None = None) -> list[dict[str, Any]]:
    """Retorna lista de partidas com predições completas do modelo.

    Busca partidas da API, executa o modelo preditivo para cada uma
    em paralelo e retorna dados formatados para o frontend PWA.

    Args:
        stage: Fase da competição (GROUP_STAGE, LAST_16, etc.)

    Returns:
        Lista de partidas enriquecidas com predições.
    """
    raw = await fc.get_wc_matches(stage)
    matches = raw.get("matches", [])

    # Filtrar só agendadas ou em andamento
    upcoming = [
        m for m in matches
        if m.get("status") in ("SCHEDULED", "TIMED", "IN_PLAY", "FINISHED")
    ]

    results = []

    for match in upcoming:
        home = match.get("homeTeam", {})
        away = match.get("awayTeam", {})
        home_name = home.get("name", "")
        away_name = away.get("name", "")
        home_id = home.get("id")
        away_id = away.get("id")

        # Buscar partidas recentes dos dois times em paralelo
        recent_home_data, recent_away_data = await asyncio.gather(
            fc.get_team_matches(home_id) if home_id else asyncio.sleep(0),
            fc.get_team_matches(away_id) if away_id else asyncio.sleep(0),
        )

        recent_home = _parse_recent_matches(recent_home_data or {}, home_name)
        recent_away = _parse_recent_matches(recent_away_data or {}, away_name)

        # Odds para calibração interna
        odds_h, odds_d, odds_a = _get_odds(home_name, away_name)

        # Rodar modelo preditivo
        pred: MatchPrediction = predict_match(
            home_team=home_name,
            away_team=away_name,
            odds_home=odds_h,
            odds_draw=odds_d,
            odds_away=odds_a,
            recent_home=recent_home,
            recent_away=recent_away,
        )

        # Score atual (se partida já ocorreu ou está em andamento)
        score = match.get("score", {}).get("fullTime", {})

        results.append({
            "id": match.get("id"),
            "status": match.get("status"),
            "utc_date": match.get("utcDate"),
            "stage": match.get("stage"),
            "group": match.get("group"),
            "matchday": match.get("matchday"),
            "venue": match.get("area", {}).get("name", ""),

            "home_team": {
                "id": home_id,
                "name": home_name,
                "short_name": home.get("shortName", home_name[:3].upper()),
                "flag_url": get_flag_url(home_name),
                "flag_url_sm": get_flag_url(home_name, "w40"),
                "crest": home.get("crest", ""),
            },
            "away_team": {
                "id": away_id,
                "name": away_name,
                "short_name": away.get("shortName", away_name[:3].upper()),
                "flag_url": get_flag_url(away_name),
                "flag_url_sm": get_flag_url(away_name, "w40"),
                "crest": away.get("crest", ""),
            },

            "score": {
                "home": score.get("home"),
                "away": score.get("away"),
            },

            "prediction": {
                "home_win_prob": pred.home_win_prob,
                "draw_prob": pred.draw_prob,
                "away_win_prob": pred.away_win_prob,
                "home_goals_expected": pred.home_goals_expected,
                "away_goals_expected": pred.away_goals_expected,
                "top_scores": pred.top_scores,       # 3 placares + probabilidades
                "ai_suggestion": pred.top_scores[0] if pred.top_scores else None,
                "confidence": pred.confidence,
            },
        })

    return results


async def get_team_details(team_id: int) -> dict[str, Any]:
    """Retorna dados detalhados de um time incluindo elenco formatado.

    Args:
        team_id: ID do time.

    Returns:
        Dict com informações do time e lista de jogadores.
    """
    data = await fc.get_team_info(team_id)
    squad = data.get("squad", [])

    pos_order = {"Goalkeeper": 0, "Defender": 1, "Left-Back": 1,
                 "Right-Back": 1, "Centre-Back": 1, "Midfielder": 2,
                 "Attacking Midfield": 2, "Central Midfield": 2,
                 "Defensive Midfield": 2, "Attacker": 3, "Forward": 3,
                 "Left Winger": 3, "Right Winger": 3, "Centre-Forward": 3}

    sorted_squad = sorted(squad, key=lambda p: (
        pos_order.get(p.get("position", ""), 9),
        p.get("shirtNumber") or 99,
    ))

    return {
        "id": data.get("id"),
        "name": data.get("name"),
        "short_name": data.get("shortName"),
        "flag_url": get_flag_url(data.get("name", "")),
        "squad": [_format_player(p) for p in sorted_squad],
    }


async def get_champion_odds() -> list[dict[str, Any]]:
    """Retorna probabilidades de título via simulação Monte Carlo.

    Returns:
        Lista ordenada de times com probabilidade de ser campeão.
    """
    top_teams = [
        "Brazil", "France", "Argentina", "England", "Germany",
        "Spain", "Portugal", "Netherlands", "Belgium", "Croatia",
        "Uruguay", "Japan", "Morocco", "USA", "Mexico", "South Korea",
    ]
    results = predict_champion(top_teams)
    for r in results:
        r["flag_url"] = get_flag_url(r["team"])
    return results
