import json
from pathlib import Path

import pytest

from monitor.adaptadores import AdaptadorJsonLd, preco_por_css as extrair_preco, preco_por_jsonld
from monitor.adaptadores import ErroColeta
from monitor.demo import gerar_historico
from monitor.precos import dispara_alerta, parse_preco, variacao_pct
from monitor.relatorio import montar_json
from monitor.alertas import enviar_alertas

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("texto,esperado", [
    ("£51.77", 51.77), ("$1,099.99", 1099.99), ("R$ 1.299,90", 1299.90),
    ("R$ 1.299", 1299.0), ("1,5", 1.5), ("$ 416.99", 416.99), ("1.299.000", 1299000.0), ("99", 99.0),
])
def test_parse_preco(texto, esperado):
    assert parse_preco(texto) == pytest.approx(esperado)


def test_parse_preco_invalido():
    with pytest.raises(ValueError):
        parse_preco("sem preço")


def test_extrair_preco_fixtures():
    assert extrair_preco((FIX / "livro.html").read_text(encoding="utf-8"), "p.price_color") == 51.77
    assert extrair_preco((FIX / "ws.html").read_text(encoding="utf-8"), "h4.price") == 416.99


def test_seletor_inexistente():
    with pytest.raises(ErroColeta):
        extrair_preco("<html></html>", "p.preco")


def test_variacao_e_alerta():
    assert variacao_pct(90, 100) == -10.0
    assert variacao_pct(110, 100) == 10.0
    assert dispara_alerta(-5.0, 5) is True
    assert dispara_alerta(-4.99, 5) is False
    assert dispara_alerta(8.0, 5) is False


PROD = {"id": "a", "nome": "A", "loja": "L", "url": "http://x", "moeda": "BRL", "limite_alerta_pct": 5}


def _l(d, preco, status="ok"):
    return {"data_hora": d, "id": "a", "preco": preco, "moeda": "BRL", "status": status}


def test_gerar_json():
    linhas = [_l("2026-01-01T12:00:00+00:00", 100, "simulado"), _l("2026-01-02T12:00:00+00:00", 100),
              _l("2026-01-03T12:00:00+00:00", 90)]
    d = montar_json([PROD], linhas, "2026-01-03T12:00:00+00:00")
    p = d["produtos"][0]
    assert p["preco_atual"] == 90 and p["preco_anterior"] == 100 and p["variacao_pct"] == -10.0
    assert (p["minimo"], p["maximo"], p["media"]) == (90, 100, 96.67)
    assert p["alerta"] is True and p["simulado"] is True
    assert d["resumo"] == {"total_produtos": 1, "quedas_no_dia": 1, "maior_queda_pct": 10.0,
                           "economia_potencial": 10.0, "economia_potencial_por_moeda": {"BRL": 10.0}}
    assert d["historico_simulado_ate"] == "2026-01-01T12:00:00+00:00"
    json.dumps(d)


def test_sem_alerta_contra_dado_simulado():
    linhas = [_l("2026-01-02T12:00:00+00:00", 100, "simulado"), _l("2026-01-03T12:00:00+00:00", 50)]
    assert montar_json([PROD], linhas, "x")["produtos"][0]["alerta"] is False


def test_demo_gera_dias_e_e_deterministica():
    a = gerar_historico("a", 50.0, "GBP", 30)
    assert len(a) == 30 and all(x["status"] == "simulado" for x in a)
    assert a == gerar_historico("a", 50.0, "GBP", 30)


def test_alerta_sem_credenciais_nao_envia(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.delenv("CALLMEBOT_PHONE", raising=False)
    monkeypatch.delenv("CALLMEBOT_APIKEY", raising=False)
    assert enviar_alertas([{"alerta": True}]) == 0


def _fx(nome):
    return (FIX / nome).read_text(encoding="utf-8")


def test_jsonld_escolhe_produto_da_url_da_pagina():
    # a página lista um produto relacionado antes; deve vir o da URL pedida
    assert preco_por_jsonld(_fx("jsonld_multi.html"), "https://loja.com.br/produtos/creatina/") == 64.9


def test_jsonld_graph_e_aggregate_offer():
    assert preco_por_jsonld(_fx("jsonld_graph.html"), "https://x/") == 160.96


def test_jsonld_ausente_devolve_none():
    assert preco_por_jsonld(_fx("sem_jsonld.html"), "https://x/") is None


def test_adaptador_jsonld_fallback_css():
    ad = AdaptadorJsonLd("ua", 5)
    prod = {"url": "https://x/", "seletor_preco": "span.preco"}
    assert ad.extrair_preco(_fx("sem_jsonld.html"), prod) == 1299.90
    assert ad.extrair_preco(_fx("jsonld_graph.html"), prod) == 160.96
    with pytest.raises(ErroColeta):
        ad.extrair_preco(_fx("sem_jsonld.html"), {"url": "https://x/", "seletor_preco": ""})


def test_resumo_whatsapp_agrupa_quedas(monkeypatch):
    from monitor import alertas
    enviados = []
    monkeypatch.setenv("CALLMEBOT_PHONE", "+5500000000000")
    monkeypatch.setenv("CALLMEBOT_APIKEY", "teste")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setattr(alertas, "_enviar_whatsapp", lambda t: enviados.append(t) or True)
    item = {"alerta": True, "nome": "A", "loja": "L", "moeda": "BRL", "preco_anterior": 10.0,
            "preco_atual": 8.0, "variacao_pct": -20.0, "url": "http://x"}
    assert alertas.enviar_alertas([item, {**item, "nome": "B"}]) == 2
    assert len(enviados) == 1 and "2 queda(s)" in enviados[0]
