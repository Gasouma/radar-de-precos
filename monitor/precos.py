"""Conversão de texto de preço em número e cálculos de variação."""
from __future__ import annotations

import re


def parse_preco(texto: str) -> float:
    """Converte '£51.77', '$1,099.99', 'R$ 1.299,90' etc. em float.

    Regra: o último separador (',' ou '.') é decimal se for seguido de 1 a 2
    dígitos; caso contrário (3 dígitos) é separador de milhar.
    """
    if texto is None:
        raise ValueError("Texto de preço vazio")
    m = re.search(r"\d[\d.,\s]*\d|\d", texto)
    if not m:
        raise ValueError(f"Nenhum número encontrado em: {texto!r}")
    num = re.sub(r"\s", "", m.group(0))
    ult = max(num.rfind(","), num.rfind("."))
    if ult == -1:
        return float(num)
    sep = num[ult]
    frac = num[ult + 1:]
    ambos = "," in num and "." in num
    # Milhar quando: só um tipo de separador repetido, ou 3 dígitos após o único separador.
    so_milhar = not ambos and (num.count(sep) > 1 or len(frac) == 3)
    if so_milhar:
        return float(re.sub(r"[.,]", "", num))
    inteira = re.sub(r"[.,]", "", num[:ult])
    return float(f"{inteira}.{frac}")


def variacao_pct(atual: float, anterior: float) -> float:
    """Variação percentual (negativa = queda)."""
    if not anterior:
        return 0.0
    return round((atual - anterior) / anterior * 100, 2)


def dispara_alerta(variacao: float, limite_pct: float) -> bool:
    """True se houve queda igual ou maior que o limite."""
    return variacao < 0 and -variacao >= limite_pct
