"""GolCerto 2026 — API FastAPI.

Endpoints REST que alimentam o PWA com dados reais da Copa 2026.
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional
from app import service, football_client as fc

app = FastAPI(
    title="GolCerto 2026 API",
    description="Backend de previsões estatísticas para bolão da Copa 2026",
    version="1.0.0",
)

# CORS liberado para o PWA acessar
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── HEALTH CHECK ────────────────────────────────────────────────────────────

@app.get("/", tags=["Health"])
async def root():
    """Health check básico."""
    return {"status": "ok", "app": "GolCerto 2026", "version": "1.0.0"}


# ─── PARTIDAS ────────────────────────────────────────────────────────────────

@app.get("/matches", tags=["Partidas"])
async def get_matches(
    stage: Optional[str] = Query(
        None,
        description="Fase: GROUP_STAGE | LAST_16 | QUARTER_FINALS | SEMI_FINALS | FINAL"
    )
):
    """Retorna todas as partidas da Copa com predições completas da IA.

    Cada partida inclui:
    - Probabilidades de vitória/empate/derrota
    - Os 3 placares mais prováveis com percentuais
    - Gols esperados por time
    - Índice de confiança do modelo (0-100)
    - Escalação provável
    - Resultados reais (quando disponíveis)
    """
    try:
        matches = await service.get_matches_with_predictions(stage)
        return {"count": len(matches), "matches": matches}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/matches/{match_id}/prediction", tags=["Partidas"])
async def get_match_prediction(match_id: int):
    """Retorna predição detalhada para uma partida específica pelo ID."""
    try:
        all_matches = await service.get_matches_with_predictions()
        match = next((m for m in all_matches if m["id"] == match_id), None)
        if not match:
            raise HTTPException(status_code=404, detail="Partida não encontrada")
        return match
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── TIMES ───────────────────────────────────────────────────────────────────

@app.get("/teams/{team_id}", tags=["Times"])
async def get_team(team_id: int):
    """Retorna dados completos de um time incluindo elenco formatado."""
    try:
        return await service.get_team_details(team_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── PREVISÃO DIRETA ─────────────────────────────────────────────────────────

@app.get("/predict", tags=["Predição"])
async def predict_direct(
    home: str = Query(..., description="Nome do time mandante (ex: Brazil)"),
    away: str = Query(..., description="Nome do time visitante (ex: Mexico)"),
    odds_home: Optional[float] = Query(None, description="Odd para vitória do mandante"),
    odds_draw: Optional[float] = Query(None, description="Odd para empate"),
    odds_away: Optional[float] = Query(None, description="Odd para vitória do visitante"),
):
    """Predição direta para qualquer dois times.

    Útil para simular confrontos hipotéticos ou fases eliminatórias.
    As odds são usadas APENAS internamente para calibrar o modelo —
    não são exibidas ao usuário final.

    Exemplo: GET /predict?home=Brazil&away=France&odds_home=2.10&odds_draw=3.30&odds_away=3.20
    """
    try:
        from app.predictor import predict_match
        pred = predict_match(
            home_team=home,
            away_team=away,
            odds_home=odds_home,
            odds_draw=odds_draw,
            odds_away=odds_away,
        )
        return {
            "home_team": home,
            "away_team": away,
            "home_win_prob": pred.home_win_prob,
            "draw_prob": pred.draw_prob,
            "away_win_prob": pred.away_win_prob,
            "home_goals_expected": pred.home_goals_expected,
            "away_goals_expected": pred.away_goals_expected,
            "top_scores": pred.top_scores,
            "ai_suggestion": pred.top_scores[0] if pred.top_scores else None,
            "confidence": pred.confidence,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── CAMPEÃO ─────────────────────────────────────────────────────────────────

@app.get("/champion-odds", tags=["Predição"])
async def champion_odds():
    """Probabilidades de título via simulação Monte Carlo (50.000 torneios).

    Retorna ranking completo dos times com maior chance de vencer a Copa 2026.
    Atualizado conforme o torneio avança.
    """
    try:
        return {"rankings": await service.get_champion_odds()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── STANDINGS ───────────────────────────────────────────────────────────────

@app.get("/standings", tags=["Classificação"])
async def get_standings():
    """Tabela de classificação da fase de grupos."""
    try:
        return await fc.get_standings()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── CACHE ───────────────────────────────────────────────────────────────────

@app.post("/admin/clear-cache", tags=["Admin"])
async def clear_cache():
    """Limpa o cache em memória forçando atualização dos dados."""
    fc.clear_cache()
    return {"message": "Cache limpo com sucesso"}
