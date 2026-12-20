"""Painel do gestor (spec §6.7). Só leitura e agregações; nada é gravado.

shortcut: meta mensal = meta anual ÷ 12 (sem sazonalidade), upgrade quando houver metas por mês.
shortcut: CAC por canal e investimentos mapeados ficam fora: não há horas nem gastos por canal no sistema.
"""
from __future__ import annotations

from datetime import date, timedelta

from config.ptbr import plural
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce, TruncWeek
from django.utils import timezone

from crm.models import Empresa

from ..models import (
    AtividadeComercial, MetaAtividade, MotivoPerda, Oportunidade, Origem, ParametroComercial, StatusAtividade,
    TipoAtividade, TipoEtapa,
)
from ..migracao import UF_REGIAO
from . import kpis
from . import oportunidades as svc

D0 = Decimal("0")


def _soma(qs, campo):
    return (qs.aggregate(t=Coalesce(Sum(campo), D0))["t"] or D0).quantize(Decimal("0.01"))


def _abertas(vendedor):
    qs = Oportunidade.objects.abertas()
    return qs.filter(responsavel=vendedor) if vendedor else qs


def indicadores(vendedor, hoje: date) -> dict:
    taxa = ParametroComercial.atual().taxa_euro
    abertas = svc.com_valores(_abertas(vendedor), taxa)
    ano = kpis.metas_anuais(hoje.year, vendedor, hoje, taxa)
    meta_ano, vendido = ano["total_meta"], ano["total_real"]
    ini, fim = kpis.mes_de(hoje)
    ponderado = _soma(abertas, "valor_ponderado_calc")
    no_mes = _soma(abertas.filter(previsao_fechamento__range=(ini, fim)), "valor_ponderado_calc")
    restante = meta_ano - vendido
    cobertura = (ponderado / restante) if restante > 0 else None
    return {
        "aberto": _soma(abertas, "valor_brl_calc"), "ponderado": ponderado, "qtd": abertas.count(),
        "previsao_mes": no_mes, "meta_mes": (meta_ano / 12).quantize(Decimal("0.01")),
        "vendido_ano": vendido, "meta_ano": meta_ano, "pct_ano": ano["pct"], "cor_ano": ano["cor"],
        "cobertura": cobertura, "cobertura_alerta": cobertura is not None and cobertura < 3,
    }


def criticas(vendedor, hoje: date, limite: int | None = 10) -> list[dict]:
    """Risco = dias de próxima ação vencida + dias sem contato."""
    itens = []
    for o in _abertas(vendedor).select_related("empresa", "carteira", "responsavel", "etapa"):
        vencida = max((hoje - o.proxima_acao_data).days, 0) if o.proxima_acao_data else 0
        ref = o.ultimo_contato.date() if o.ultimo_contato else o.criada_em.date()
        sem_contato = max((hoje - ref).days, 0)
        itens.append({"opp": o, "vencida": vencida, "sem_contato": sem_contato, "risco": vencida + sem_contato})
    itens.sort(key=lambda i: -i["risco"])
    return itens[:limite] if limite else itens


def mapa_por_uf(vendedor, ini: date, fim: date, taxa: Decimal) -> dict:
    a, b = kpis._limites(ini, fim)
    atv = AtividadeComercial.objects.filter(status=StatusAtividade.CONCLUIDA, data_hora__gte=a, data_hora__lt=b)
    atv = atv.exclude(tipo=TipoAtividade.MUDANCA_ETAPA)  # registro automático, não é trabalho do vendedor
    if vendedor:
        atv = atv.filter(vendedor=vendedor)
    ufs = {r["empresa__estado"]: {"atividades": r["n"]} for r in atv.exclude(empresa__estado="").values("empresa__estado").annotate(n=Count("id"))}
    abertas = svc.com_valores(_abertas(vendedor), taxa).exclude(empresa__estado="")
    for r in abertas.values("empresa__estado").annotate(n=Count("id"), p=Sum("valor_brl_calc")):
        ufs.setdefault(r["empresa__estado"], {})["oportunidades"] = r["n"]
        ufs[r["empresa__estado"]]["pipeline"] = r["p"] or D0
    return {uf: {"atividades": 0, "oportunidades": 0, "pipeline": D0, **v} for uf, v in ufs.items()}


def por_que_regiao(uf: str, vendedor, ini: date, fim: date, taxa: Decimal) -> dict:
    a, b = kpis._limites(ini, fim)
    atv = AtividadeComercial.objects.filter(status=StatusAtividade.CONCLUIDA, data_hora__gte=a, data_hora__lt=b, empresa__estado=uf)
    abertas = svc.com_valores(_abertas(vendedor).filter(empresa__estado=uf), taxa)
    atv = atv.exclude(tipo=TipoAtividade.MUDANCA_ETAPA)
    if vendedor:
        atv = atv.filter(vendedor=vendedor)
    segmentos = list(atv.values("empresa__nicho__nome").annotate(n=Count("id")).order_by("-n")[:5])
    empresas = Empresa.objects.filter(estado=uf)
    status = {r["status"]: r["n"] for r in empresas.values("status").annotate(n=Count("id"))}
    por_produto = list(abertas.values("produto__nome", "carteira__nome").annotate(t=Sum("valor_brl_calc")).order_by("-t")[:5])
    origens = {dict(Origem.choices)[r["origem"]]: r["n"] for r in abertas.values("origem").annotate(n=Count("id"))}
    trabalhadas = list(atv.values("empresa__nome").annotate(n=Count("id")).order_by("-n")[:5])
    total_atv, total_opp = atv.count(), abertas.count()
    frase = (f"{UF_REGIAO.get(uf, '')} · {uf}: {plural(total_atv, 'atividade', 'atividades')} e {plural(total_opp, 'oportunidade aberta', 'oportunidades abertas')}"
             + (f", sobretudo em {segmentos[0]['empresa__nicho__nome']}" if segmentos and segmentos[0]["empresa__nicho__nome"] else "")
             + (f"; {plural(status.get('cliente_ativo', 0), 'cliente ativo', 'clientes ativos')} e {plural(status.get('prospect', 0), 'prospect cadastrado', 'prospects cadastrados')}." if status else "."))
    return {"uf": uf, "segmentos": segmentos, "status": status, "por_produto": por_produto, "origens": origens,
            "trabalhadas": trabalhadas, "frase": frase}


def produto_x_vendedor(taxa: Decimal, ponderado: bool) -> dict:
    campo = "valor_ponderado_calc" if ponderado else "valor_brl_calc"
    qs = svc.com_valores(Oportunidade.objects.abertas(), taxa)
    linhas, vendedores, tot_col = {}, {}, {}
    for r in qs.values("produto__nome", "carteira__nome", "responsavel_id", "responsavel__nome").annotate(t=Sum(campo)):
        nome = r["produto__nome"] or r["carteira__nome"]
        vendedores[r["responsavel_id"]] = r["responsavel__nome"]
        linhas.setdefault(nome, {})[r["responsavel_id"]] = r["t"] or D0
        tot_col[r["responsavel_id"]] = tot_col.get(r["responsavel_id"], D0) + (r["t"] or D0)
    return {"vendedores": sorted(vendedores.items(), key=lambda x: x[1]), "linhas": sorted(linhas.items()), "totais": tot_col}


def maiores_abertos(vendedor, taxa: Decimal, n: int = 5):
    return list(svc.com_valores(_abertas(vendedor).select_related("empresa", "carteira"), taxa).order_by("-valor_brl_calc")[:n])


def ligacoes_por_semana(vendedores, hoje: date, semanas: int = 8) -> dict:
    inicio = kpis.semana_de(hoje)[0] - timedelta(weeks=semanas - 1)
    a, _ = kpis._limites(inicio, inicio)
    contagem = {}
    qs = AtividadeComercial.objects.filter(tipo=TipoAtividade.LIGACAO, status=StatusAtividade.CONCLUIDA, data_hora__gte=a, vendedor__in=vendedores)
    for r in qs.annotate(sem=TruncWeek("data_hora")).values("vendedor_id", "sem").annotate(n=Count("id")):
        contagem[(r["vendedor_id"], r["sem"].date())] = r["n"]
    semanas_ini = [inicio + timedelta(weeks=i) for i in range(semanas)]
    metas = [MetaAtividade.em(s).ligacoes for s in semanas_ini]  # cada semana contra a meta da época
    return {"semanas": list(zip(semanas_ini, metas)),
            "linhas": [(v, [(n, m, "verde" if n >= m else "amarelo" if n * 5 >= m * 4 else "vermelho")
                                  for n, m in ((contagem.get((v.pk, s), 0), m) for s, m in zip(semanas_ini, metas))]) for v in vendedores]}


def funil(vendedor, ini: date, fim: date) -> list[dict]:
    c = kpis._contagens(vendedor, ini, fim)
    a, b = kpis._limites(ini, fim)
    ganhas = Oportunidade.objects.filter(ganha_em__gte=a, ganha_em__lt=b)
    if vendedor:
        ganhas = ganhas.filter(responsavel=vendedor)
    etapas = [("Ligações", c["ligacoes"]), ("Conversas", c["conversas"]), ("Reuniões agendadas", c["agendadas"]),
              ("Reuniões realizadas", c["realizadas"]), ("Pedidos de proposta", c["pediram"]),
              ("Propostas emitidas", c["propostas"]), ("Ganhas", ganhas.count())]
    return [{"nome": n, "qtd": q, "taxa": None if i == 0 or not etapas[i - 1][1] else Decimal(q) * 100 / etapas[i - 1][1]}
            for i, (n, q) in enumerate(etapas)]


def ganhos_e_perdas(vendedor, ini: date, fim: date, taxa: Decimal) -> dict:
    a, b = kpis._limites(ini, fim)
    base = svc.com_valores(Oportunidade.objects.all(), taxa)
    if vendedor:
        base = base.filter(responsavel=vendedor)
    ganhas = base.filter(etapa__tipo=TipoEtapa.GANHA, ganha_em__gte=a, ganha_em__lt=b)
    perdidas = base.filter(etapa__tipo=TipoEtapa.PERDIDA, perdida_em__gte=a, perdida_em__lt=b)
    motivos = dict(MotivoPerda.choices)
    return {"ganhas": ganhas.count(), "valor_ganho": _soma(ganhas, "valor_brl_calc"),
            "perdidas": perdidas.count(), "valor_perdido": _soma(perdidas, "valor_brl_calc"),
            "taxa_ganho": None if not (ganhas.count() + perdidas.count()) else Decimal(ganhas.count()) * 100 / (ganhas.count() + perdidas.count()),
            "motivos": [(motivos.get(r["motivo_perda"], "Sem motivo"), r["n"]) for r in perdidas.values("motivo_perda").annotate(n=Count("id")).order_by("-n")]}


def por_origem(vendedor, ini: date, fim: date, taxa: Decimal) -> list[dict]:
    """Oportunidades criadas no período por origem: quantas chegaram a proposta e quantas foram ganhas."""
    a, b = kpis._limites(ini, fim)
    qs = svc.com_valores(Oportunidade.objects.filter(criada_em__gte=a, criada_em__lt=b), taxa)
    if vendedor:
        qs = qs.filter(responsavel=vendedor)
    rotulos = dict(Origem.choices)
    return [{"origem": rotulos.get(r["origem"], r["origem"]), "leads": r["n"], "propostas": r["prop"], "ganhas": r["g"], "valor": r["v"] or D0}
            for r in qs.values("origem").annotate(
                n=Count("id"), prop=Count("id", filter=Q(propostas__isnull=False), distinct=True),
                g=Count("id", filter=Q(etapa__tipo=TipoEtapa.GANHA)), v=Sum("valor_brl_calc", filter=Q(etapa__tipo=TipoEtapa.GANHA))).order_by("-n")]


def pipeline_por_cliente(vendedor, taxa: Decimal, n: int = 8) -> list[dict]:
    """Quanto está em aberto em cada cliente (valor e ponderado), os maiores primeiro."""
    qs = svc.com_valores(_abertas(vendedor), taxa)
    return [{"empresa": r["empresa__nome"], "qtd": r["q"], "valor": r["v"] or D0, "ponderado": r["p"] or D0}
            for r in qs.values("empresa_id", "empresa__nome").annotate(q=Count("id", distinct=True), v=Sum("valor_brl_calc"), p=Sum("valor_ponderado_calc")).order_by("-v")[:n]]


def atividade_por_oportunidade(vendedor, ini: date, fim: date, n: int = 8) -> list[dict]:
    """Esforço por oportunidade aberta no período (atividades de contato feitas), com os dias parados."""
    qs = _abertas(vendedor).select_related("empresa", "carteira")
    feitas = AtividadeComercial.objects.filter(oportunidade__in=qs, status=StatusAtividade.CONCLUIDA, tipo__in=kpis.CONTATOS,
                                               data_hora__date__range=(ini, fim))
    por_opp = dict(feitas.values_list("oportunidade_id").annotate(q=Count("id")))
    hoje = timezone.localdate()
    linhas = [{"opp": o, "qtd": por_opp.get(o.pk, 0), "parada_dias": (hoje - timezone.localtime(o.ultimo_contato or o.criada_em).date()).days} for o in qs]
    return sorted(linhas, key=lambda l: (l["qtd"], -l["parada_dias"]))[:n]  # menos trabalhadas primeiro


def pos_venda(vendedor, ano: int) -> dict:
    """Pós-venda: só o que o sistema registra. Satisfação, certificado e OS dependem dos blocos de pós-entrega."""
    from ..models import Comissao

    ganhas = Oportunidade.objects.filter(etapa__tipo=TipoEtapa.GANHA, ano_referencia=ano)
    if vendedor:
        ganhas = ganhas.filter(responsavel=vendedor)
    return {"ganhas": ganhas.count(), "sem_confirmacao": ganhas.filter(confirmacao_fechamento="").count(),
            "comissao_a_pagar": _soma(Comissao.objects.filter(oportunidade__in=ganhas, status="acumulada"), "valor_brl")}
