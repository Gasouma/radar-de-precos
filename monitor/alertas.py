"""Alertas no Telegram (credenciais só via variáveis de ambiente)."""
from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger("monitor")


def montar_mensagem(item: dict) -> str:
    return (f"Queda de preço: {item['nome']} ({item['loja']})\n"
            f"{item['moeda']} {item['preco_anterior']:.2f} -> {item['preco_atual']:.2f} "
            f"({item['variacao_pct']:.2f}%)\n{item['url']}")


def enviar_alertas(itens: list[dict]) -> int:
    """Envia um alerta por item com alerta=True. Devolve quantos foram enviados."""
    alvo = [i for i in itens if i["alerta"]]
    if not alvo:
        return 0
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        log.info("Alerta pulado: TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID não definidos (%d queda(s) acima do limite).", len(alvo))
        return 0
    enviados = 0
    for i in alvo:
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              json={"chat_id": chat, "text": montar_mensagem(i)}, timeout=15)
            r.raise_for_status()
            enviados += 1
        except requests.RequestException as e:
            # Não imprime a exceção completa: a URL contém o token.
            log.error("Falha ao enviar alerta de %s (%s)", i["id"], type(e).__name__)
    return enviados
