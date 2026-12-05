"""Simulador do Pote: faturamento e custos anuais estimados. Nada é gravado."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from dateutil.relativedelta import relativedelta

from ledger.models import Recurrence, Transaction
from ledger.services import expand_recurrence

from .pote import PADRAO_BPS, POTES, TOTAL_BPS, distribuir, formatar_pct, repartir

REAJUSTE_UNICO = "unico"
REAJUSTE_MENSAL = "mensal"
KINDS_FIXOS = (Transaction.EntryKind.FIXED_EXPENSE, Transaction.EntryKind.SALARY)
MAXIMO_REAIS = Decimal("1000000000000")


def ler_numero(texto: str | None) -> Decimal | None:
    """Aceita 1.200.000,50, 1200000.50 e 1.200.000, com R$ ou % opcionais."""
    limpo = (texto or "").replace("R$", "").replace("%", "").replace(" ", "").strip()
    if "," in limpo:
        limpo = limpo.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", limpo):
        limpo = limpo.replace(".", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", limpo):
        return None
    try:
        numero = Decimal(limpo)
    except InvalidOperation:
        return None
    return numero if abs(numero) <= MAXIMO_REAIS else None


def ler_percentuais(dados) -> tuple[tuple[int, ...] | None, str]:
    """Lê os campos p_<pote>. Devolve (bps, "") ou (None, mensagem de erro)."""
    bps = []
    for chave, rotulo, _p, _c in POTES:
        numero = ler_numero(dados.get(f"p_{chave}"))
        if numero is None or not 0 <= numero <= 100 or numero * 100 % 1:
            return None, f"Percentual inválido em {rotulo} (de 0 a 100, até 2 casas)."
        bps.append(int(numero * 100))
    if sum(bps) != TOTAL_BPS:
        return None, f"Os percentuais precisam somar 100% (somam {formatar_pct(sum(bps))}%)."
    return tuple(bps), ""


def _arredondar(valor: Decimal) -> int:
    return int(valor.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def custo_fixo_do_mes(qs, recorrencias, referencia: date) -> int:
    """Despesas fixas + salários (centavos) com vencimento no mês de referência,
    incluindo recorrências ainda não lançadas."""
    inicio = referencia.replace(day=1)
    fim = inicio + relativedelta(months=1, days=-1)
    total = sum(
        abs(v)
        for v in qs.filter(
            entry_kind__in=KINDS_FIXOS, due_date__gte=inicio, due_date__lte=fim
        ).values_list("amount_cents", flat=True)
    )
    for rec in recorrencias:
        if rec.entry_kind not in KINDS_FIXOS:
            continue
        lancadas = set(
            Transaction.objects.filter(recurrence=rec).values_list("due_date", flat=True)
        )
        total += sum(
            abs(o["amount_cents"])
            for o in expand_recurrence(rec, range_start=inicio, range_end=fim)
            if o["due_date"] not in lancadas
        )
    return total


def custo_fixo_sugerido(qs, recorrencias, hoje: date) -> tuple[int, date | None]:
    """Mês atual; se estiver vazio, o mês mais recente (até 3 atrás) com custo."""
    for atras in range(4):
        referencia = hoje.replace(day=1) - relativedelta(months=atras)
        total = custo_fixo_do_mes(qs, recorrencias, referencia)
        if total:
            return total, referencia
    return 0, None


def _em_doze(total: int) -> list[int]:
    base, sobra = divmod(total, 12)
    return [base + (1 if i < sobra else 0) for i in range(12)]


def simular(
    *,
    faturamento_cents: int,
    fixo_mensal_cents: int,
    reajuste_pct: Decimal,
    mes_inicio: int,
    modo: str,
    imposto_pct: Decimal,
    variavel_anual_cents: int,
    bps=PADRAO_BPS,
) -> dict:
    """Projeta janeiro a dezembro. O reajuste vale de mes_inicio até dezembro:
    "unico" aplica o percentual uma vez; "mensal" acumula a cada mês."""
    fator = 1 + reajuste_pct / 100
    receitas = _em_doze(faturamento_cents)
    variaveis = _em_doze(variavel_anual_cents)
    meses = []
    for i in range(12):
        numero = i + 1
        if numero < mes_inicio:
            multiplicador = Decimal(1)
        elif modo == REAJUSTE_MENSAL:
            multiplicador = fator ** (numero - mes_inicio + 1)
        else:
            multiplicador = fator
        fixo = _arredondar(fixo_mensal_cents * multiplicador)
        imposto = _arredondar(receitas[i] * imposto_pct / 100)
        custo = fixo + imposto + variaveis[i]
        saldo = receitas[i] - custo
        meses.append(
            {
                "numero": numero,
                "receita": receitas[i],
                "fixo": fixo,
                "imposto": imposto,
                "variavel": variaveis[i],
                "custo": custo,
                "saldo": saldo,
                "valores": repartir(saldo, bps),
                "reajustado": numero >= mes_inicio and reajuste_pct != 0,
            }
        )
    totais = {k: sum(m[k] for m in meses) for k in ("receita", "fixo", "imposto", "variavel", "custo", "saldo")}
    totais["fixo_sem_reajuste"] = fixo_mensal_cents * 12
    totais["efeito_reajuste"] = totais["fixo"] - totais["fixo_sem_reajuste"]
    totais["potes"] = distribuir(totais["saldo"], bps)
    totais["distribuido"] = sum(totais["potes"])
    return {"meses": meses, "totais": totais}


def recorrencias_ativas(workspace, entity_ids):
    qs = Recurrence.objects.for_workspace(workspace).filter(active=True).select_related(
        "category", "account", "employee"
    )
    if entity_ids:
        qs = qs.filter(account__entity_id__in=entity_ids)
    return list(qs)
