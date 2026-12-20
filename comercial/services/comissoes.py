"""Comissão: nasce com venda ganha + fechamento confirmado; faixas por valor e por produto."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import Comissao, ConfirmacaoFechamento, Oportunidade, Representada, StatusComissao

CENTAVOS = Decimal("0.01")


def percentual_para(rep: Representada, produto, base_brl: Decimal) -> Decimal:
    """Faixa do produto (se houver) → faixa geral → comissão padrão. Vale a maior faixa cujo piso a venda atinge."""
    faixas = list(rep.faixas_comissao.all())

    def melhor(grupo):
        atingidas = [f for f in grupo if f.a_partir_de_brl <= base_brl]
        return max(atingidas, key=lambda f: f.a_partir_de_brl) if atingidas else None

    faixa = melhor([f for f in faixas if produto and f.produto_id == produto.pk]) or melhor([f for f in faixas if f.produto_id is None])
    return faixa.percentual if faixa else rep.comissao_percentual


@transaction.atomic
def apurar(opp: Oportunidade) -> Comissao | None:
    """Cria ou atualiza a comissão (enquanto não paga) ou a cancela se a condição deixou de valer."""
    atual = Comissao.objects.filter(oportunidade=opp).first()
    valida = opp.ganha and opp.confirmacao_fechamento and opp.valor_brl_no_fechamento is not None
    if not valida:
        if atual and atual.status == StatusComissao.ACUMULADA:
            atual.delete()
        return None
    if atual and atual.status == StatusComissao.PAGA:
        return atual  # o que já foi pago não muda sozinho
    rep, _ = Representada.objects.get_or_create(carteira=opp.carteira, defaults={"moeda_venda": opp.carteira.moeda_padrao})
    base = opp.valor_brl_no_fechamento
    pct = percentual_para(rep, opp.produto, base)
    campos = {"vendedor": opp.responsavel, "representada": rep, "base_brl": base, "percentual": pct,
              "valor_brl": (base * pct / 100).quantize(CENTAVOS), "apurada_em": timezone.now()}
    if atual:
        for k, v in campos.items():
            setattr(atual, k, v)
        atual.save()
        return atual
    return Comissao.objects.create(oportunidade=opp, **campos)


@transaction.atomic
def confirmar_fechamento(opp: Oportunidade, tipo: str, referencia: str = "") -> Comissao | None:
    if not opp.ganha:
        raise ValidationError({"confirmacao": "Só dá para confirmar o fechamento de uma venda ganha."})
    if tipo not in ConfirmacaoFechamento.values:
        raise ValidationError({"confirmacao": "Escolha como o fechamento foi confirmado."})
    opp.confirmacao_fechamento, opp.confirmacao_referencia, opp.confirmada_em = tipo, referencia.strip()[:120], timezone.now()
    opp.save(update_fields=["confirmacao_fechamento", "confirmacao_referencia", "confirmada_em", "atualizada_em"])
    return apurar(opp)


@transaction.atomic
def marcar_paga(comissao: Comissao, quando: date | None = None, autor=None) -> Comissao:
    if comissao.status == StatusComissao.PAGA:
        raise ValidationError({"comissao": "Esta comissão já está paga."})
    comissao.status, comissao.paga_em, comissao.paga_por = StatusComissao.PAGA, quando or timezone.localdate(), autor
    comissao.save()
    return comissao
