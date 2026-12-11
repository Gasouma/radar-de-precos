"""Leitura e gravação de data/historico.csv."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

CABECALHO = ["data_hora", "id", "preco", "moeda", "status"]


def agora_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def anexar(linhas: list[dict], caminho: Path) -> None:
    """Acrescenta linhas ao CSV (cria com cabeçalho se não existir)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists() or caminho.stat().st_size == 0
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CABECALHO)
        if novo:
            w.writeheader()
        for l in linhas:
            w.writerow({k: l.get(k, "") if l.get(k) is not None else "" for k in CABECALHO})


def ler(caminho: Path) -> list[dict]:
    """Lê o CSV. Devolve só linhas com preço (status ok ou simulado), em ordem de data."""
    if not caminho.exists():
        return []
    with caminho.open(newline="", encoding="utf-8") as f:
        linhas = []
        for l in csv.DictReader(f):
            if l.get("status") in ("ok", "simulado") and l.get("preco"):
                l["preco"] = float(l["preco"])
                linhas.append(l)
    return sorted(linhas, key=lambda l: l["data_hora"])
