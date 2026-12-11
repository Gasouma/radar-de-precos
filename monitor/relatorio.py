"""Geração de docs/data/precos.json a partir do histórico."""
from __future__ import annotations

import json
from pathlib import Path

from .precos import dispara_alerta, variacao_pct


def montar_produto(p: dict, pontos: list[dict]) -> dict:
    """pontos: linhas do histórico deste produto, ordenadas (data_hora, preco, status)."""
    precos = [x["preco"] for x in pontos]
    atual = precos[-1] if precos else None
    anterior = precos[-2] if len(precos) > 1 else None
    var = variacao_pct(atual, anterior) if atual is not None and anterior else 0.0
    # Alerta só se o ponto anterior for real (não vale comparar com dado simulado).
    anterior_real = len(pontos) > 1 and pontos[-2]["status"] == "ok"
    return {
        "id": p["id"], "nome": p["nome"], "loja": p["loja"], "url": p["url"], "moeda": p["moeda"],
        "preco_atual": atual, "preco_anterior": anterior, "variacao_pct": var,
        "minimo": min(precos) if precos else None,
        "maximo": max(precos) if precos else None,
        "media": round(sum(precos) / len(precos), 2) if precos else None,
        "historico": [{"data": x["data_hora"], "preco": x["preco"]} for x in pontos],
        "alerta": bool(anterior_real and dispara_alerta(var, p["limite_alerta_pct"])),
        "simulado": any(x["status"] == "simulado" for x in pontos),
    }


def montar_json(produtos: list[dict], linhas: list[dict], gerado_em: str) -> dict:
    itens = [montar_produto(p, [l for l in linhas if l["id"] == p["id"]]) for p in produtos]
    quedas = [i for i in itens if i["variacao_pct"] < 0]
    economia: dict[str, float] = {}
    for i in quedas:
        economia[i["moeda"]] = round(economia.get(i["moeda"], 0) + i["preco_anterior"] - i["preco_atual"], 2)
    datas_sim = [h["data"] for i in itens for h in i["historico"] if i["simulado"]
                 and any(l["id"] == i["id"] and l["data_hora"] == h["data"] and l["status"] == "simulado" for l in linhas)]
    return {
        "gerado_em": gerado_em,
        "simulado": bool(datas_sim),
        "historico_simulado_ate": max(datas_sim) if datas_sim else None,
        "resumo": {
            "total_produtos": len(itens),
            "quedas_no_dia": len(quedas),
            "maior_queda_pct": round(max((-i["variacao_pct"] for i in quedas), default=0.0), 2),
            "economia_potencial": round(sum(economia.values()), 2),
            "economia_potencial_por_moeda": economia,
        },
        "produtos": itens,
    }


def gravar_json(dados: dict, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
