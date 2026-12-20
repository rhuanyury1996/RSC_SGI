"""Concordância em português do Brasil para contadores (0 e 1 no singular, 2 ou mais no plural).

Nos templates (já carregado por padrão, sem `{% load %}`): `{{ n|conta:"card,cards" }}` → "1 card".
No Python: `plural(n, "empresa", "empresas")`.
"""
from django import template

register = template.Library()


def plural(n, singular: str, plural_: str | None = None) -> str:
    n = n or 0
    return f"{n} {singular if abs(n) < 2 else (plural_ or singular + 's')}"


@register.filter
def conta(n, formas: str) -> str:
    singular, _, plural_ = formas.partition(",")
    return plural(n, singular, plural_ or None)
