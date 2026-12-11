"""Coleta de preços: robots.txt, parse do HTML e tratamento de erros por produto."""
from __future__ import annotations

import logging
import time
import urllib.robotparser
from urllib.parse import urlparse

import requests

from .adaptadores import Adaptador, ErroColeta, criar_adaptador, preco_por_css

log = logging.getLogger("monitor")


class Robots:
    """Consulta robots.txt (com cache por domínio)."""

    def __init__(self, user_agent: str, timeout: float):
        self.ua, self.timeout, self._cache = user_agent, timeout, {}

    def permitido(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self._cache:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = requests.get(f"{base}/robots.txt", headers={"User-Agent": self.ua}, timeout=self.timeout)
                if r.status_code == 200:
                    rp.parse(r.text.splitlines())
                elif r.status_code in (401, 403):
                    rp.disallow_all = True
                else:  # 404 etc.: sem regras, tudo permitido
                    rp.allow_all = True
            except requests.RequestException:
                log.warning("robots.txt de %s inacessível; coleta liberada com cautela", base)
                rp.allow_all = True
            self._cache[base] = rp
        return self._cache[base].can_fetch(self.ua, url)


def coletar(produtos: list[dict], adaptadores: dict[str, Adaptador], cfg: dict) -> list[dict]:
    """Coleta todos os produtos (cada um usa o adaptador do campo 'adaptador', ou o padrão da config). Devolve [{id, preco, moeda, status}]; nunca levanta por produto."""
    robots = Robots(cfg["user_agent"], cfg["timeout_segundos"])
    resultados, primeiro = [], True
    for p in produtos:
        r = {"id": p["id"], "preco": None, "moeda": p["moeda"], "status": "ok"}
        try:
            if not robots.permitido(p["url"]):
                r["status"] = "bloqueado_robots"
                log.warning("[%s] bloqueado pelo robots.txt", p["id"])
            else:
                if not primeiro:
                    time.sleep(cfg["atraso_segundos"])
                primeiro = False
                ad = adaptadores[p.get("adaptador", cfg["adaptador"])]
                r["preco"] = ad.extrair_preco(ad.obter_html(p["url"]), p)
                log.info("[%s] %s %.2f", p["id"], p["moeda"], r["preco"])
        except ErroColeta as e:
            r["status"] = f"erro: {e}"[:120]
            log.error("[%s] %s", p["id"], r["status"])
        except Exception as e:  # imprevisto: registra e segue para o próximo
            r["status"] = f"erro inesperado: {e}"[:120]
            log.exception("[%s] erro inesperado", p["id"])
        resultados.append(r)
    return resultados


def criar_adaptadores(produtos: list[dict], cfg: dict) -> dict[str, Adaptador]:
    """Cria um adaptador para cada nome usado (padrão da config + os dos produtos)."""
    nomes = {cfg["adaptador"]} | {p["adaptador"] for p in produtos if "adaptador" in p}
    return {n: criar_adaptador(n, cfg["user_agent"], cfg["timeout_segundos"]) for n in nomes}
