"""Cliente para football-data.org API com cache em memória."""
import time
import httpx
from typing import Any, Optional
from app.config import FOOTBALL_API_URL, HEADERS, CACHE_TTL_SECONDS, WC_COMPETITION_CODE


# Cache simples em memória: { chave: (dados, timestamp) }
_cache: dict[str, tuple[Any, float]] = {}


def _cached(key: str) -> Optional[Any]:
    """Retorna dado do cache se ainda válido."""
    if key in _cache:
        data, ts = _cache[key]
        if time.time() - ts < CACHE_TTL_SECONDS:
            return data
    return None


def _store(key: str, data: Any) -> Any:
    _cache[key] = (data, time.time())
    return data


async def get_wc_matches(stage: Optional[str] = None) -> dict:
    """Busca todas as partidas da Copa do Mundo 2026.

    Args:
        stage: Filtrar por fase (GROUP_STAGE, LAST_16, QUARTER_FINALS, etc.)

    Returns:
        Dicionário com lista de partidas da API.
    """
    key = f"wc_matches_{stage or 'all'}"
    if cached := _cached(key):
        return cached

    params = {}
    if stage:
        params["stage"] = stage

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FOOTBALL_API_URL}/competitions/{WC_COMPETITION_CODE}/matches",
            headers=HEADERS,
            params=params,
        )
        resp.raise_for_status()
        return _store(key, resp.json())


async def get_team_matches(team_id: int, limit: int = 10) -> dict:
    """Busca últimas partidas de um time para análise de forma recente.

    Args:
        team_id: ID do time na football-data.org.
        limit: Número máximo de partidas a retornar.

    Returns:
        Dicionário com partidas recentes do time.
    """
    key = f"team_matches_{team_id}_{limit}"
    if cached := _cached(key):
        return cached

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FOOTBALL_API_URL}/teams/{team_id}/matches",
            headers=HEADERS,
            params={"limit": limit, "status": "FINISHED"},
        )
        resp.raise_for_status()
        return _store(key, resp.json())


async def get_team_info(team_id: int) -> dict:
    """Busca informações detalhadas e elenco de um time.

    Args:
        team_id: ID do time na football-data.org.

    Returns:
        Dicionário com dados do time e jogadores.
    """
    key = f"team_info_{team_id}"
    if cached := _cached(key):
        return cached

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FOOTBALL_API_URL}/teams/{team_id}",
            headers=HEADERS,
        )
        resp.raise_for_status()
        return _store(key, resp.json())


async def get_standings() -> dict:
    """Busca tabela de classificação da fase de grupos.

    Returns:
        Dicionário com classificação por grupo.
    """
    key = "wc_standings"
    if cached := _cached(key):
        return cached

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{FOOTBALL_API_URL}/competitions/{WC_COMPETITION_CODE}/standings",
            headers=HEADERS,
        )
        resp.raise_for_status()
        return _store(key, resp.json())


def clear_cache() -> None:
    """Limpa todo o cache em memória."""
    _cache.clear()
