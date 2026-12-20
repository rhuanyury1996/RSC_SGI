"""Indicadores e metas (spec §7). Só agregações no banco; nada é gravado.

shortcut: feriados = nacionais do SGI (apontamentos.services); municipais e pontos facultativos
não entram, upgrade quando houver cadastro por cidade.
shortcut: "propostas emitidas" conta atividades do tipo proposta; orçamentos emitidos entram na Fase 4.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Case, Count, DecimalField, F, Q, Sum, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from apontamentos.services import feriados_nacionais_nomeados

from ..models import (
    AtividadeComercial, DesdobramentoMeta, Fase, Meta, MetaAtividade, Moeda, Oportunidade, OrigemRegistro,
    ParametroComercial, RegraMeta, ResultadoAtividade, StatusAtividade, TipoAtividade, TipoEtapa,
)

CONTATOS = (TipoAtividade.LIGACAO, TipoAtividade.EMAIL, TipoAtividade.WHATSAPP, TipoAtividade.REUNIAO,
            TipoAtividade.VISITA, TipoAtividade.FOLLOW_UP)


# ------------------------------------------------------------------ calendário
def dias_uteis(inicio: date, fim: date) -> int:
    """Dias úteis (seg–sex, sem feriado nacional) entre as datas, inclusive."""
    if fim < inicio:
        return 0
    feriados = set()
    for ano in range(inicio.year, fim.year + 1):
        feriados |= set(feriados_nacionais_nomeados(ano))
    n, d = 0, inicio
    while d <= fim:
        n += d.weekday() < 5 and d not in feriados
        d += timedelta(days=1)
    return n


def semana_de(hoje: date) -> tuple[date, date]:
    ini = hoje - timedelta(days=hoje.weekday())
    return ini, ini + timedelta(days=6)


def mes_de(hoje: date) -> tuple[date, date]:
    ini = hoje.replace(day=1)
    return ini, (ini + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def ritmo(tipo: str, hoje: date, ano: int | None = None) -> Decimal:
    """Fração esperada do período já decorrida (0 a 1)."""
    if tipo == "semana":
        ini, _ = semana_de(hoje)
        return Decimal(min(dias_uteis(ini, hoje), 5)) / 5
    if tipo == "mes":
        ini, fim = mes_de(hoje)
        total = dias_uteis(ini, fim)
        return Decimal(dias_uteis(ini, hoje)) / total if total else Decimal(0)
    ano = ano or hoje.year
    ini, fim = date(ano, 1, 1), date(ano, 12, 31)
    if hoje < ini:
        return Decimal(0)
    return Decimal(((min(hoje, fim) - ini).days + 1)) / ((fim - ini).days + 1)


def cor(realizado, alvo, esperado: Decimal, menor_melhor: bool = False) -> str:
    """verde ≥ ritmo; amarelo ≥ 80% do ritmo; vermelho abaixo; neutro sem base de comparação."""
    if realizado is None or not alvo:
        return "neutro"
    r = Decimal(realizado) / Decimal(alvo)
    if menor_melhor:  # taxa máxima: quanto menor, melhor
        return "verde" if r <= 1 else ("amarelo" if r <= Decimal("1.25") else "vermelho")
    if esperado == 0:
        return "neutro"
    return "verde" if r >= esperado else ("amarelo" if r >= esperado * Decimal("0.8") else "vermelho")


def _limites(ini: date, fim: date):
    tz = timezone.get_current_timezone()
    return (timezone.make_aware(datetime.combine(ini, time.min), tz),
            timezone.make_aware(datetime.combine(fim + timedelta(days=1), time.min), tz))


def _pct(parte, todo):
    return None if not todo else Decimal(parte) * 100 / Decimal(todo)


def _dica(realizado, alvo, esperado, fmt, menor_melhor) -> str:
    """Frase curta que diz se está bem ou mal, sem o gestor precisar interpretar o número."""
    if realizado is None:
        return "Ainda sem base para medir"
    if menor_melhor:
        return f"Limite de {alvo}%"
    if fmt == "pct":
        return f"Mínimo de {alvo}%"
    if realizado >= alvo:
        return "Meta batida"
    return f"Faltam {alvo - realizado} · ritmo de hoje: {round(float(alvo) * float(esperado))}"


def _cartao(nome, realizado, alvo, esperado, fmt="n", menor_melhor=False):
    return {"nome": nome, "realizado": realizado, "alvo": alvo, "fmt": fmt, "dica": _dica(realizado, alvo, esperado, fmt, menor_melhor),
            "cor": cor(realizado, alvo, esperado, menor_melhor), "esperado": esperado * 100,
            "pct": None if realizado is None or not alvo else min(Decimal(realizado) * 100 / Decimal(alvo), Decimal(100))}


# ------------------------------------------------------------------ semana e mês
def _contagens(vendedor, ini: date, fim: date) -> dict:
    a, b = _limites(ini, fim)
    concluida = Q(status=StatusAtividade.CONCLUIDA, data_hora__gte=a, data_hora__lt=b)
    ligacao = concluida & Q(tipo=TipoAtividade.LIGACAO)
    reuniao = Q(tipo=TipoAtividade.REUNIAO)
    qs = AtividadeComercial.objects.filter(vendedor=vendedor) if vendedor else AtividadeComercial.objects.all()
    return qs.aggregate(
        ligacoes=Count("id", filter=ligacao),
        conversas=Count("id", filter=ligacao & Q(resultado__in=(ResultadoAtividade.ATENDEU, ResultadoAtividade.AGENDOU_REUNIAO))),
        com_material=Count("id", filter=ligacao & Q(material_enviado=True)),
        agendadas=Count("id", filter=ligacao & Q(resultado=ResultadoAtividade.AGENDOU_REUNIAO))
        + Count("id", filter=reuniao & Q(criado_em__gte=a, criado_em__lt=b) & ~Q(origem_registro=OrigemRegistro.SISTEMA)),
        followups=Count("id", filter=concluida & Q(tipo__in=CONTATOS, oportunidade__etapa__fase=Fase.NEGOCIACAO)),
        propostas=Count("id", filter=concluida & Q(tipo=TipoAtividade.PROPOSTA)),
        realizadas=Count("id", filter=concluida & reuniao & Q(resultado=ResultadoAtividade.REALIZADA)),
        faltas=Count("id", filter=concluida & reuniao & Q(resultado=ResultadoAtividade.NAO_COMPARECEU)),
        pediram=Count("id", filter=concluida & Q(tipo=TipoAtividade.PEDIU_PROPOSTA)),
    )


def placar_semana(vendedor, hoje: date | None = None) -> list[dict]:
    hoje = hoje or timezone.localdate()
    p = MetaAtividade.em(semana_de(hoje)[0])  # a meta da época, não a de hoje
    c, e = _contagens(vendedor, *semana_de(hoje)), ritmo("semana", hoje)
    return [
        _cartao("Ligações", c["ligacoes"], p.ligacoes, e),
        _cartao("Materiais enviados", _pct(c["com_material"], c["ligacoes"]), p.materiais_pct, e, "pct"),
        _cartao("Reuniões agendadas", c["agendadas"], p.reunioes, e),
        _cartao("Follow-ups", c["followups"], p.followups, e),
        _cartao("Propostas emitidas", c["propostas"], p.propostas_semana, e),
    ]


def placar_mes(vendedor, hoje: date | None = None) -> list[dict]:
    hoje = hoje or timezone.localdate()
    p = MetaAtividade.em(mes_de(hoje)[0])
    c, e = _contagens(vendedor, *mes_de(hoje)), ritmo("mes", hoje)
    return [
        _cartao("Propostas no mês", c["propostas"], p.propostas_mes, e),
        _cartao("No-show (máximo)", _pct(c["faltas"], c["realizadas"] + c["faltas"]), p.noshow_max_pct, e, "pct", menor_melhor=True),
        _cartao("Solicitação de proposta (mínimo)", _pct(c["pediram"], c["realizadas"]), p.solicitacao_min_pct, e, "pct"),
    ]


# ------------------------------------------------------------------ metas anuais
def anos_com_meta() -> list[int]:
    return list(Meta.objects.order_by("ano").values_list("ano", flat=True).distinct())


def ano_padrao(hoje: date | None = None) -> int | None:
    anos, ano = anos_com_meta(), (hoje or timezone.localdate()).year
    return ano if ano in anos else next((a for a in anos if a > ano), anos[-1] if anos else None)


def metas_anuais(ano: int, vendedor=None, hoje: date | None = None, taxa: Decimal | None = None) -> dict:
    """Metas do ano com realizado (valor final das ganhas). Com `vendedor`, só a parte dele."""
    hoje, taxa = hoje or timezone.localdate(), taxa or ParametroComercial.atual().taxa_euro
    esperado = ritmo("ano", hoje, ano)
    metas = list(Meta.objects.filter(ano=ano).select_related("carteira", "produto"))
    partes = {}
    for d in DesdobramentoMeta.objects.filter(meta__in=metas):
        partes.setdefault(d.meta_id, {})[d.vendedor_id] = d.percentual
    ganhas = Oportunidade.objects.filter(ano_referencia=ano, etapa__tipo=TipoEtapa.GANHA)
    if vendedor:
        ganhas = ganhas.filter(responsavel=vendedor)
    brl = Coalesce("valor_brl_no_fechamento", "valor_final", output_field=DecimalField())
    ag = {(r["carteira_id"], r["produto_id"], r["moeda"]): r for r in ganhas.values("carteira_id", "produto_id", "moeda").annotate(
        n=Count("id"), final=Sum("valor_final"), em_brl=Sum(brl))}
    linhas, total_meta, total_real = [], Decimal(0), Decimal(0)
    for m in metas:
        pct = (partes.get(m.id, {}).get(vendedor.id, Decimal(0)) if vendedor else Decimal(100)) / 100
        meta_valor, meta_qtd = m.valor * pct, (None if m.quantidade is None else m.quantidade * pct)
        casam = [r for (c, p, _), r in ag.items() if c == m.carteira_id and (m.produto_id is None or p == m.produto_id)]
        real_valor = sum((r["final"] or 0 if m.moeda == Moeda.EUR else r["em_brl"] or 0) for r in casam)
        real_qtd = sum(r["n"] for r in casam)
        fator = taxa if m.moeda == Moeda.EUR else 1
        ok_v, ok_q = real_valor >= meta_valor > 0, meta_qtd is not None and real_qtd >= meta_qtd > 0
        atingida = (ok_v or ok_q) if m.regra == RegraMeta.OU else (ok_v and (meta_qtd is None or ok_q))
        linhas.append({
            "meta": m, "meta_valor": meta_valor, "meta_qtd": meta_qtd, "real_valor": real_valor, "real_qtd": real_qtd,
            "pct": None if not meta_valor else min(Decimal(real_valor) * 100 / meta_valor, Decimal(999)),
            "meta_brl": meta_valor * fator, "real_brl": real_valor * fator,
            "cor": cor(real_valor, meta_valor, esperado), "atingida": atingida, "parte": pct * 100,
        })
        total_meta += meta_valor * fator
        total_real += real_valor * fator
    return {"ano": ano, "linhas": linhas, "total_meta": total_meta, "total_real": total_real, "taxa": taxa,
            "esperado": esperado * 100, "cor": cor(total_real, total_meta, esperado),
            "pct": None if not total_meta else Decimal(total_real) * 100 / total_meta}


def grade_equipe(vendedores, hoje: date | None = None) -> list[dict]:
    hoje = hoje or timezone.localdate()
    return [{"vendedor": v, "semana": placar_semana(v, hoje), "mes": placar_mes(v, hoje)} for v in vendedores]


# ------------------------------------------------------------------ metas em cascata (representada → vendedor → território)
def _no(nome, meta, real, esperado: Decimal) -> dict:
    """Um nível da cascata: meta, realizado, % da meta e projeção linear do ano (realizado ÷ fração do ano decorrida)."""
    proj = real / esperado if esperado else None
    return {"nome": nome, "meta": meta, "real": real, "pct": _pct(real, meta), "cor": cor(real, meta, esperado),
            "proj": proj, "proj_pct": _pct(proj, meta) if proj is not None else None}


def cascata(ano: int, vendedores, hoje: date | None = None, vendedor=None, taxa: Decimal | None = None) -> dict:
    """Com `vendedor`, só a parte dele; sem, o gestor vê cada representada com a divisão por vendedor e os territórios."""
    hoje = hoje or timezone.localdate()
    esperado = ritmo("ano", hoje, ano)
    taxa = taxa or ParametroComercial.atual().taxa_euro

    def por_carteira(v):
        soma = {}
        for l in metas_anuais(ano, v, hoje, taxa)["linhas"]:
            m = soma.setdefault(l["meta"].carteira, [Decimal(0), Decimal(0)])
            m[0] += l["meta_brl"]
            m[1] += l["real_brl"]
        return soma

    geral = por_carteira(vendedor)
    filhos = {} if vendedor else {v: por_carteira(v) for v in vendedores}
    representadas = []
    for carteira, (meta, real) in sorted(geral.items(), key=lambda kv: (kv[0].ordem, kv[0].nome)):
        no = _no(carteira.nome, meta, real, esperado)
        no["carteira"] = carteira
        no["vendedores"] = [_no(v.nome_completo, *map(Decimal, filhos[v].get(carteira, (0, 0))), esperado) for v in filhos if carteira in filhos[v]]
        representadas.append(no)
    territorios = []
    if not vendedor:
        from ..models import Territorio

        for t in Territorio.objects.filter(ativo=True, meta_anual_valor__isnull=False):
            ganhas = Oportunidade.objects.filter(ano_referencia=ano, etapa__tipo=TipoEtapa.GANHA, empresa__estado__in=t.ufs)
            real = ganhas.aggregate(s=Coalesce(Sum("valor_brl_no_fechamento"), Decimal(0), output_field=DecimalField()))["s"]
            territorios.append(_no(t.nome, t.meta_anual_valor, real, esperado))
    return {"ano": ano, "periodo_pct": esperado * 100, "representadas": representadas, "territorios": territorios,
            "total": _no("Total", sum((r["meta"] for r in representadas), Decimal(0)), sum((r["real"] for r in representadas), Decimal(0)), esperado)}
