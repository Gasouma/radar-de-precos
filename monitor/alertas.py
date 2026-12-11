"""Alertas por WhatsApp (CallMeBot) e/ou Telegram.

As credenciais vêm só de variáveis de ambiente (secrets do GitHub):
- WhatsApp: CALLMEBOT_PHONE (com DDI, ex.: +5511999999999) e CALLMEBOT_APIKEY
- Telegram: TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID
Os canais configurados recebem uma única mensagem com todas as quedas da coleta.
"""
from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger("monitor")


def montar_mensagem(item: dict) -> str:
    return (f"Queda de preço: {item['nome']} ({item['loja']})\n"
            f"{item['moeda']} {item['preco_anterior']:.2f} -> {item['preco_atual']:.2f} "
            f"({item['variacao_pct']:.2f}%)\n{item['url']}")


def montar_resumo(itens: list[dict]) -> str:
    cab = f"Radar de Preços: {len(itens)} queda(s) acima do limite\n\n"
    return cab + "\n\n".join(montar_mensagem(i) for i in itens)


def _enviar_whatsapp(texto: str) -> bool:
    fone, chave = os.environ.get("CALLMEBOT_PHONE"), os.environ.get("CALLMEBOT_APIKEY")
    if not fone or not chave:
        return False
    try:
        r = requests.get("https://api.callmebot.com/whatsapp.php",
                         params={"phone": fone, "text": texto, "apikey": chave}, timeout=30)
        r.raise_for_status()
        if "error" in r.text.lower():
            log.error("CallMeBot recusou a mensagem (verifique telefone e apikey).")
            return False
        return True
    except requests.RequestException as e:
        # Não imprime a exceção completa: a URL contém a apikey.
        log.error("Falha ao enviar WhatsApp (%s)", type(e).__name__)
        return False


def _enviar_telegram(texto: str) -> bool:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": texto}, timeout=15)
        r.raise_for_status()
        return True
    except requests.RequestException as e:
        # Não imprime a exceção completa: a URL contém o token.
        log.error("Falha ao enviar Telegram (%s)", type(e).__name__)
        return False


def canais_configurados() -> list[str]:
    canais = []
    if os.environ.get("CALLMEBOT_PHONE") and os.environ.get("CALLMEBOT_APIKEY"):
        canais.append("whatsapp")
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        canais.append("telegram")
    return canais


def enviar_texto(texto: str) -> int:
    """Envia o texto para todos os canais configurados. Devolve em quantos deu certo."""
    envios = {"whatsapp": _enviar_whatsapp, "telegram": _enviar_telegram}
    return sum(1 for c in canais_configurados() if envios[c](texto))


def enviar_alertas(itens: list[dict]) -> int:
    """Envia um resumo das quedas (alerta=True). Devolve quantos itens foram avisados."""
    alvo = [i for i in itens if i["alerta"]]
    if not alvo:
        return 0
    if not canais_configurados():
        log.info("Alerta pulado: nenhum canal configurado (WhatsApp ou Telegram); %d queda(s) acima do limite.", len(alvo))
        return 0
    return len(alvo) if enviar_texto(montar_resumo(alvo)) else 0
