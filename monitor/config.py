"""Leitura da configuração e caminhos do projeto."""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQ_CONFIG = RAIZ / "config" / "produtos.json"
ARQ_HISTORICO = RAIZ / "data" / "historico.csv"
ARQ_JSON = RAIZ / "docs" / "data" / "precos.json"

PADROES = {
    "user_agent": "MonitorPrecosPortfolio/1.0 (projeto de estudo)",
    "atraso_segundos": 2.5,
    "timeout_segundos": 20,
    "adaptador": "requests",
}
CAMPOS_PRODUTO = ("id", "nome", "loja", "url", "seletor_preco", "moeda", "limite_alerta_pct")


def carregar_config(caminho: Path = ARQ_CONFIG) -> tuple[dict, list[dict]]:
    """Devolve (config geral, lista de produtos). Valida campos obrigatórios."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"Arquivo de configuração não encontrado: {caminho}")
    except json.JSONDecodeError as e:
        raise SystemExit(f"JSON inválido em {caminho}: {e}")
    cfg = {**PADROES, **dados.get("config", {})}
    # Respeita o mínimo de 2 s entre requisições, mesmo que a config diga menos.
    cfg["atraso_segundos"] = max(2.0, float(cfg["atraso_segundos"]))
    produtos = dados.get("produtos", [])
    for p in produtos:
        faltando = [c for c in CAMPOS_PRODUTO if c not in p]
        if faltando:
            raise SystemExit(f"Produto {p.get('id', '?')} sem campos: {faltando}")
    return cfg, produtos
