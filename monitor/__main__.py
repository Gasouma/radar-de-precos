"""Ponto de entrada: py -m monitor [--seed-demo N]"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys

from . import historico
from .alertas import canais_configurados, enviar_alertas, enviar_texto
from .coleta import Robots, coletar, criar_adaptadores
from .config import ARQ_HISTORICO, ARQ_JSON, carregar_config
from .demo import gerar_historico
from .relatorio import gravar_json, montar_json

log = logging.getLogger("monitor")


def _ids_com_simulado() -> set[str]:
    if not ARQ_HISTORICO.exists():
        return set()
    with ARQ_HISTORICO.open(newline="", encoding="utf-8") as f:
        return {l["id"] for l in csv.DictReader(f) if l.get("status") == "simulado"}


def verificar_robots(produtos: list[dict], cfg: dict) -> int:
    """Registra em data/robots_check.json se o robots.txt permite cada URL."""
    robots = Robots(cfg["user_agent"], cfg["timeout_segundos"])
    linhas = [{"id": p["id"], "url": p["url"], "permitido": robots.permitido(p["url"])} for p in produtos]
    saida = {"verificado_em": historico.agora_iso(), "user_agent": cfg["user_agent"], "resultados": linhas}
    destino = ARQ_HISTORICO.parent / "robots_check.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    for l in linhas:
        log.info("robots %s: %s", "OK " if l["permitido"] else "BLOQUEADO", l["url"])
    return 0 if all(l["permitido"] for l in linhas) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="monitor", description="Monitor de preços da concorrência")
    ap.add_argument("--seed-demo", type=int, metavar="DIAS",
                    help="gera N dias de histórico SIMULADO a partir do preço real (não envia alertas)")
    ap.add_argument("--verificar-robots", action="store_true",
                    help="só confere o robots.txt de cada URL e grava data/robots_check.json")
    ap.add_argument("--testar-alerta", action="store_true",
                    help="só envia uma mensagem de teste para os canais configurados (WhatsApp/Telegram)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.testar_alerta:
        canais = canais_configurados()
        if not canais:
            logging.error("Nenhum canal configurado (CALLMEBOT_PHONE/CALLMEBOT_APIKEY ou TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID).")
            return 1
        ok = enviar_texto("Radar de Preços: alertas configurados. Você vai receber uma mensagem aqui quando um preço cair acima do limite.")
        logging.info("Teste enviado para %d de %d canal(is): %s", ok, len(canais), ", ".join(canais))
        return 0 if ok == len(canais) else 1

    cfg, produtos = carregar_config()
    if args.verificar_robots:
        return verificar_robots(produtos, cfg)
    adaptadores = criar_adaptadores(produtos, cfg)
    try:
        resultados = coletar(produtos, adaptadores, cfg)
    finally:
        for a in adaptadores.values():
            a.fechar()

    agora = historico.agora_iso()
    historico.anexar([{**r, "data_hora": agora} for r in resultados], ARQ_HISTORICO)

    if args.seed_demo:
        ja = _ids_com_simulado()
        novas = []
        for r in resultados:
            if r["preco"] is None:
                log.warning("[%s] sem preço real; demo pulada", r["id"])
            elif r["id"] in ja:
                log.info("[%s] já possui histórico simulado; mantido", r["id"])
            else:
                novas += gerar_historico(r["id"], r["preco"], r["moeda"], args.seed_demo)
        historico.anexar(novas, ARQ_HISTORICO)
        log.info("%d linhas simuladas adicionadas", len(novas))

    dados = montar_json(produtos, historico.ler(ARQ_HISTORICO), agora)
    gravar_json(dados, ARQ_JSON)
    log.info("JSON gerado: %s", ARQ_JSON)

    if not args.seed_demo:
        enviar_alertas(dados["produtos"])
    falhas = sum(1 for r in resultados if r["status"] != "ok")
    if falhas:
        log.warning("%d produto(s) com falha na coleta", falhas)
    return 0


if __name__ == "__main__":
    sys.exit(main())
