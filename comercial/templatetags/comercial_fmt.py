"""Formatação única da Central: R$ 1.234.567,89 e € 22.575,00 (seção 7.4)."""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


def _num(valor) -> Decimal | None:
    if valor is None or valor == "":
        return None
    try:
        return Decimal(str(valor))
    except (InvalidOperation, ValueError, TypeError):
        return None


def formatar_numero(valor, casas: int = 2) -> str:
    n = _num(valor)
    if n is None:
        return ""
    texto = f"{n:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_moeda(valor, moeda: str = "BRL") -> str:
    texto = formatar_numero(valor)
    if not texto:
        return "—"
    simbolo = "€" if moeda == "EUR" else "R$"
    return f"{simbolo} {texto}"


@register.filter
def brl(valor):
    return formatar_moeda(valor, "BRL")


@register.filter
def eur(valor):
    return formatar_moeda(valor, "EUR")


@register.filter
def em_moeda(valor, moeda):
    return formatar_moeda(valor, moeda)


@register.filter
def pct(valor, casas=0):
    n = _num(valor)
    if n is None:
        return "—"
    return f"{formatar_numero(n * 100, int(casas))}%"


@register.filter
def get_item(dicionario, chave):
    return dicionario.get(chave, 0)
