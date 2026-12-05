"""Pote: distribui o saldo positivo de cada mês em destinos com percentual fixo."""
from __future__ import annotations

from collections import defaultdict

from decimal import Decimal

from django.db.models import Q

from ledger.models import PoteConfig, Transaction

# (chave, rótulo, percentual padrão, cor). A soma dos percentuais é 100.
POTES = (
    ("fluxo", "Fluxo de caixa", 15, "#257de0"),
    ("reserva", "Reserva", 15, "#f47230"),
    ("infra", "Infraestrutura", 5, "#00b894"),
    ("visitas", "Visitas comerciais", 10, "#f2a600"),
    ("investimentos", "Investimentos (Renda Fixa)", 40, "#ee7fac"),
    ("lucro", "Retirada de Lucro", 15, "#008a17"),
)
# Percentuais são guardados em centésimos de % (bps): 100% = 10000
TOTAL_BPS = 10_000
PADRAO_BPS = tuple(pct * 100 for _c, _r, pct, _cor in POTES)


def distribuir(saldo_cents: int, bps=PADRAO_BPS) -> list[int]:
    """Divide o saldo positivo entre os potes sem perder nem criar centavos."""
    if saldo_cents <= 0:
        return [0] * len(POTES)
    partes = [divmod(saldo_cents * b, TOTAL_BPS) for b in bps]
    valores = [inteiro for inteiro, _resto in partes]
    sobra = saldo_cents - sum(valores)
    # centavos que sobram vão para os maiores restos
    for i in sorted(range(len(POTES)), key=lambda i: -partes[i][1])[:sobra]:
        valores[i] += 1
    return valores


def repartir(saldo_cents: int, bps=PADRAO_BPS) -> list[int]:
    """Como distribuir, mas um saldo negativo desconta dos potes na mesma proporção."""
    if saldo_cents < 0:
        return [-v for v in distribuir(-saldo_cents, bps)]
    return distribuir(saldo_cents, bps)


def formatar_pct(bps: int) -> str:
    """1500 -> "15"; 1250 -> "12,5"."""
    return f"{Decimal(bps) / 100:f}".replace(".", ",")


def percentuais_salvos(workspace) -> tuple[int, ...]:
    """Percentuais do espaço; sem configuração válida, os padrões."""
    config = PoteConfig.objects.for_workspace(workspace).first()
    if config is None:
        return PADRAO_BPS
    bps = tuple(config.percentuais.get(chave) for chave, _r, _p, _c in POTES)
    if any(not isinstance(b, int) or b < 0 for b in bps) or sum(bps) != TOTAL_BPS:
        return PADRAO_BPS
    return bps


def salvar_percentuais(workspace, bps) -> None:
    PoteConfig.objects.update_or_create(
        workspace=workspace,
        defaults={"percentuais": {p[0]: b for p, b in zip(POTES, bps)}},
    )


def descrever(bps) -> list[dict]:
    """Potes com o percentual pronto para a tela."""
    return [
        {
            "chave": chave,
            "rotulo": rotulo,
            "cor": cor,
            "bps": b,
            "pct": formatar_pct(b),
            "peso": str(Decimal(b) / 100),  # com ponto, para o CSS
        }
        for (chave, rotulo, _p, cor), b in zip(POTES, bps)
    ]


def saldos_por_mes(qs) -> dict[tuple[int, int], int]:
    """{(ano, mês de vencimento): saldo em centavos}.

    É o mesmo saldo da tela de Lançamentos: receitas menos todas as saídas, pagas
    ou pendentes (todo lançamento será efetivado). Venda projetada não é receita.
    """
    qs = qs.filter(Q(entry_kind=Transaction.EntryKind.INCOME) | Q(amount_cents__lt=0))
    saldos: dict[tuple[int, int], int] = defaultdict(int)
    for dia, valor in qs.values_list("due_date", "amount_cents"):
        saldos[(dia.year, dia.month)] += valor
    return dict(saldos)
