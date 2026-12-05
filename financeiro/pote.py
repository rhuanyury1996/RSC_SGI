"""Pote: distribui o saldo positivo de cada mês em destinos com percentual fixo."""
from __future__ import annotations

from collections import defaultdict

from django.db.models import F
from django.db.models.functions import Coalesce

from ledger.models import Transaction

# (chave, rótulo, percentual, cor). A soma dos percentuais é 100.
POTES = (
    ("fluxo", "Fluxo de caixa", 15, "#257de0"),
    ("reserva", "Reserva", 15, "#f47230"),
    ("infra", "Infraestrutura", 5, "#00b894"),
    ("visitas", "Visitas comerciais", 10, "#f2a600"),
    ("investimentos", "Investimentos (Renda Fixa)", 40, "#ee7fac"),
    ("lucro", "Retirada de Lucro", 15, "#008a17"),
)


def distribuir(saldo_cents: int) -> list[int]:
    """Divide o saldo positivo entre os potes sem perder nem criar centavos."""
    if saldo_cents <= 0:
        return [0] * len(POTES)
    partes = [divmod(saldo_cents * pct, 100) for _c, _r, pct, _cor in POTES]
    valores = [inteiro for inteiro, _resto in partes]
    sobra = saldo_cents - sum(valores)
    # centavos que sobram vão para os maiores restos
    for i in sorted(range(len(POTES)), key=lambda i: -partes[i][1])[:sobra]:
        valores[i] += 1
    return valores


def saldos_por_mes(qs, com_pendentes: bool = False) -> dict[tuple[int, int], int]:
    """{(ano, mês): saldo em centavos}.

    Realizado: só lançamentos pagos, no mês do pagamento. Com pendentes: pagos e
    pendentes, no mês do vencimento, sem vendas e compras projetadas.
    Transferências ficam de fora, pois não são receita nem despesa.
    """
    qs = qs.filter(transfer__isnull=True).exclude(
        entry_kind=Transaction.EntryKind.PROJECTED_SALE
    )
    if com_pendentes:
        qs = qs.exclude(entry_kind=Transaction.EntryKind.PROJECTED_PURCHASE)
        data = F("due_date")
    else:
        qs = qs.filter(status=Transaction.Status.PAID)
        data = Coalesce("paid_at", "due_date")
    saldos: dict[tuple[int, int], int] = defaultdict(int)
    for dia, valor in qs.annotate(dia=data).values_list("dia", "amount_cents"):
        saldos[(dia.year, dia.month)] += valor
    return dict(saldos)
