"""Modo demonstração: histórico SIMULADO (passeio aleatório) a partir do preço real."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone


def gerar_historico(produto_id: str, preco_real: float, moeda: str, dias: int, hoje: datetime | None = None) -> list[dict]:
    """Gera `dias` linhas (status 'simulado') terminando ontem, andando para trás a partir do preço real.

    Semente fixa por produto: mesma demo, mesmos números.
    """
    rng = random.Random(f"demo-{produto_id}")
    hoje = hoje or datetime.now(timezone.utc)
    base = hoje.replace(hour=12, minute=0, second=0, microsecond=0)
    preco, linhas = preco_real, []
    for d in range(1, dias + 1):  # d=1 é ontem
        preco *= 1 + rng.gauss(0, 0.012)
        if rng.random() < 0.08:  # promoção/repique ocasional
            preco *= 1 + rng.uniform(0.05, 0.12) * rng.choice([-1, 1])
        preco = min(max(preco, preco_real * 0.6), preco_real * 1.6)
        linhas.append({"data_hora": (base - timedelta(days=d)).isoformat(), "id": produto_id,
                       "preco": round(preco, 2), "moeda": moeda, "status": "simulado"})
    return list(reversed(linhas))
