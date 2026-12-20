"""Taxa de câmbio por moeda, dia e representada. A taxa usada fica gravada na venda e na proposta."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.utils import timezone

from ..models import Moeda, ParametroComercial, RegraCambio, TaxaCambio


def taxa_para(moeda: str, dia: date | None = None, carteira=None) -> Decimal:
    """BRL = 1. Senão: taxa fixa da representada → tabela de cotações (a mais recente até o dia) → taxa geral do sistema."""
    if moeda == Moeda.BRL:
        return Decimal("1")
    dia = dia or timezone.localdate()
    rep = getattr(carteira, "representada", None) if carteira is not None else None
    if rep is not None and rep.regra_cambio == RegraCambio.FIXA and rep.taxa_fixa:
        return rep.taxa_fixa
    cotacao = TaxaCambio.objects.filter(moeda=moeda, vigencia__lte=dia).order_by("-vigencia").first()
    if cotacao is not None:
        return cotacao.taxa
    return ParametroComercial.atual().taxa_euro
