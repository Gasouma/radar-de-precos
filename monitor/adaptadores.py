"""Adaptadores de busca de página.

Para sites que precisam de JavaScript, crie uma classe que herde de
`Adaptador` (ex.: usando Playwright), implemente `obter_html` e registre-a em
`ADAPTADORES`. Depois basta trocar "adaptador" em config/produtos.json.
"""
from __future__ import annotations

import json

import requests
from bs4 import BeautifulSoup

from .precos import parse_preco


class ErroColeta(Exception):
    """Falha esperada na coleta de um produto."""


def preco_por_css(html: str, seletor: str) -> float:
    """Acha o elemento pelo seletor CSS e converte o texto em preço."""
    el = BeautifulSoup(html, "html.parser").select_one(seletor)
    if el is None:
        raise ErroColeta(f"seletor não encontrado: {seletor}")
    try:
        return parse_preco(el.get_text(" ", strip=True))
    except ValueError as e:
        raise ErroColeta(f"preço ilegível: {e}") from e


def _numero(valor) -> float | None:
    """Converte o valor de 'price' do JSON-LD (número ou texto) em float."""
    if isinstance(valor, bool) or valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    try:
        return float(str(valor).strip())  # JSON-LD usa ponto decimal ("64.9")
    except ValueError:
        try:
            return parse_preco(str(valor))
        except ValueError:
            return None


def _normaliza_url(u: str | None) -> str:
    return (u or "").split("#")[0].split("?")[0].rstrip("/").lower()


def _produtos_jsonld(html: str) -> list[dict]:
    """Todos os objetos schema.org Product encontrados nos blocos JSON-LD."""
    achados: list[dict] = []

    def visitar(no):
        if isinstance(no, list):
            for x in no:
                visitar(x)
        elif isinstance(no, dict):
            tipo = no.get("@type")
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if "Product" in tipos:
                achados.append(no)
            visitar(no.get("@graph", []))

    for tag in BeautifulSoup(html, "html.parser").find_all("script", type="application/ld+json"):
        try:
            visitar(json.loads(tag.string or tag.get_text()))
        except (json.JSONDecodeError, TypeError):
            continue  # bloco malformado: ignora
    return achados


def _ofertas(prod: dict) -> list[dict]:
    o = prod.get("offers")
    if isinstance(o, dict):
        return [o]
    return [x for x in o or [] if isinstance(x, dict)]


def _preco_da_oferta(o: dict) -> float | None:
    for campo in ("price", "lowPrice"):
        n = _numero(o.get(campo))
        if n is None and isinstance(o.get("priceSpecification"), dict):
            n = _numero(o["priceSpecification"].get("price"))
        if n is not None:
            return n
    return None


def preco_por_jsonld(html: str, url: str) -> float | None:
    """Preço do Product/offers do JSON-LD. Se a página lista vários produtos
    (relacionados), prefere o que tem a URL da página. None se não achar."""
    candidatos = []
    for prod in _produtos_jsonld(html):
        for o in _ofertas(prod):
            preco = _preco_da_oferta(o)
            if preco is not None:
                urls = {_normaliza_url(o.get("url")), _normaliza_url(prod.get("url"))}
                candidatos.append((_normaliza_url(url) in urls, preco))
    if not candidatos:
        return None
    for casa, preco in candidatos:
        if casa:
            return preco
    return candidatos[0][1]


class Adaptador:
    """Interface: recebe uma URL e devolve o HTML da página."""

    def __init__(self, user_agent: str, timeout: float):
        self.user_agent = user_agent
        self.timeout = timeout

    def obter_html(self, url: str) -> str:
        raise NotImplementedError

    def extrair_preco(self, html: str, produto: dict) -> float:
        """Extrai o preço do HTML. Padrão: seletor CSS do produto."""
        return preco_por_css(html, produto["seletor_preco"])

    def fechar(self) -> None:
        """Libera recursos (ex.: fechar navegador). Opcional."""


class AdaptadorRequests(Adaptador):
    """Busca HTML estático com requests."""

    def __init__(self, user_agent: str, timeout: float):
        super().__init__(user_agent, timeout)
        self.sessao = requests.Session()
        self.sessao.headers["User-Agent"] = user_agent

    def obter_html(self, url: str) -> str:
        try:
            r = self.sessao.get(url, timeout=self.timeout)
            r.raise_for_status()
        except requests.RequestException as e:
            raise ErroColeta(f"falha de rede: {e}") from e
        r.encoding = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else r.apparent_encoding
        return r.text

    def fechar(self) -> None:
        self.sessao.close()


class AdaptadorJsonLd(AdaptadorRequests):
    """Busca com requests e lê o preço do JSON-LD (schema.org); se faltar, usa o seletor CSS."""

    def extrair_preco(self, html: str, produto: dict) -> float:
        preco = preco_por_jsonld(html, produto["url"])
        if preco is not None:
            return preco
        if produto.get("seletor_preco"):
            return preco_por_css(html, produto["seletor_preco"])
        raise ErroColeta("JSON-LD sem preço e sem seletor_preco de reserva")


ADAPTADORES: dict[str, type[Adaptador]] = {"requests": AdaptadorRequests, "jsonld": AdaptadorJsonLd}


def criar_adaptador(nome: str, user_agent: str, timeout: float) -> Adaptador:
    if nome not in ADAPTADORES:
        raise SystemExit(f"Adaptador desconhecido: {nome!r}. Disponíveis: {list(ADAPTADORES)}")
    return ADAPTADORES[nome](user_agent, timeout)
