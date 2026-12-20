"""Telas do gestor que cuidam do cadastro comercial: representadas, câmbio, comissão e territórios."""
from datetime import date

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from funcionarios.models import Funcionario

from .models import (FaixaComissao, Moeda, Produto, RegraCambio, Representada, TaxaCambio, Territorio,
                     VinculoVendedor)
from .permissoes import gestor_required
from .views import _data, _dec, _vendedores_comerciais


def _salvar_representada(p, rep) -> list[str]:
    pct = _dec(p.get("comissao_percentual")) or 0
    taxa = _dec(p.get("taxa_fixa"))
    meta = _dec(p.get("meta_anual_valor"))
    erros = []
    if not 0 <= pct <= 100:
        erros.append("A comissão fica entre 0% e 100%.")
    if taxa is not None and taxa <= 0:
        erros.append("A taxa fixa precisa ser maior que zero.")
    ini, fim = _data(p.get("contrato_inicio")), _data(p.get("contrato_fim"))
    if ini and fim and fim < ini:
        erros.append("O fim do contrato não pode ser antes do início.")
    if p.get("moeda_venda") not in Moeda.values or p.get("regra_cambio") not in RegraCambio.values:
        erros.append("Moeda ou regra de câmbio inválida.")
    if erros:
        return erros
    rep.segmento = p.get("segmento", "").strip()[:120]
    rep.moeda_venda, rep.regra_cambio, rep.taxa_fixa, rep.comissao_percentual = p["moeda_venda"], p["regra_cambio"], taxa, pct
    rep.contrato_inicio, rep.contrato_fim = ini, fim
    rep.alerta_renovacao_dias = int(p.get("alerta_renovacao_dias") or 60)
    rep.exclusividade = p.get("exclusividade", "").strip()[:300]
    rep.meta_anual_valor = meta
    rep.meta_anual_unidades = int(p["meta_anual_unidades"]) if p.get("meta_anual_unidades", "").isdigit() else None
    rep.save()
    return []


@gestor_required
def representadas(request):
    hoje = timezone.localdate()
    if request.method == "POST":
        p, acao = request.POST, request.POST.get("acao", "")
        try:
            with transaction.atomic():
                if acao == "salvar":
                    rep = get_object_or_404(Representada, pk=p.get("representada") or 0)
                    erros = _salvar_representada(p, rep)
                    if erros:
                        messages.error(request, " ".join(erros))
                    else:
                        messages.success(request, f"{rep.nome} atualizada.")
                elif acao == "vinculo_add":
                    rep = get_object_or_404(Representada, pk=p.get("representada") or 0)
                    v = get_object_or_404(Funcionario, pk=p.get("vendedor") or 0)
                    terr = Territorio.objects.filter(pk=p["territorio"]).first() if p.get("territorio") else None
                    if not VinculoVendedor.objects.filter(vendedor=v, carteira=rep.carteira, produto__isnull=True, fim__isnull=True).exists():
                        VinculoVendedor.objects.create(vendedor=v, carteira=rep.carteira, territorio=terr, inicio=hoje)
                    messages.success(request, f"{v.nome_completo} vinculado(a) a {rep.nome}.")
                elif acao == "vinculo_fim":
                    VinculoVendedor.objects.filter(pk=p.get("vinculo") or 0, fim__isnull=True).update(fim=hoje)
                    messages.success(request, "Vínculo encerrado (o histórico fica).")
                elif acao == "faixa_add":
                    rep = get_object_or_404(Representada, pk=p.get("representada") or 0)
                    pct = _dec(p.get("percentual"))
                    if pct is None or not 0 <= pct <= 100:
                        messages.error(request, "Informe a comissão da faixa (0 a 100%).")
                    else:
                        prod = Produto.objects.filter(pk=p["produto"], carteira=rep.carteira).first() if p.get("produto") else None
                        FaixaComissao.objects.create(representada=rep, produto=prod, a_partir_de_brl=_dec(p.get("a_partir_de_brl")) or 0, percentual=pct)
                        messages.success(request, "Faixa de comissão adicionada.")
                elif acao == "faixa_rem":
                    FaixaComissao.objects.filter(pk=p.get("faixa") or 0).delete()
                    messages.success(request, "Faixa removida.")
                elif acao == "taxa":
                    taxa = _dec(p.get("taxa"))
                    if p.get("moeda") not in Moeda.values or p.get("moeda") == Moeda.BRL or not taxa or taxa <= 0:
                        messages.error(request, "Informe uma moeda estrangeira e uma taxa maior que zero.")
                    else:
                        TaxaCambio.objects.update_or_create(moeda=p["moeda"], vigencia=_data(p.get("vigencia")) or hoje,
                                                            defaults={"taxa": taxa, "origem": p.get("origem", "")[:120], "criada_por": request.funcionario})
                        messages.success(request, "Cotação registrada.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("central_representadas")

    reps = list(Representada.objects.select_related("carteira").prefetch_related("faixas_comissao__produto", "territorios"))
    vinculos = VinculoVendedor.objects.filter(fim__isnull=True, carteira__isnull=False, produto__isnull=True).select_related("vendedor", "territorio")
    por_carteira = {}
    for v in vinculos:
        por_carteira.setdefault(v.carteira_id, []).append(v)
    linhas = [{"rep": r, "vinculos": por_carteira.get(r.carteira_id, []), "produtos": r.carteira.produtos.filter(ativo=True),
               "dias_contrato": r.dias_para_fim_do_contrato(hoje), "renovar": r.renovacao_proxima(hoje)} for r in reps]
    return render(request, "comercial/representadas.html", {
        "aba": "representadas", "linhas": linhas, "vendedores": _vendedores_comerciais(), "territorios": Territorio.objects.filter(ativo=True),
        "cotacoes": TaxaCambio.objects.all()[:12], "moedas": [(v, l) for v, l in Moeda.choices if v != Moeda.BRL],
        "regras": RegraCambio.choices, "moedas_venda": Moeda.choices, "hoje_iso": hoje.isoformat(),
    })


# ------------------------------------------------------------------ comissões
from decimal import Decimal  # noqa: E402

from django.db.models import Count, Sum  # noqa: E402
from django.http import Http404  # noqa: E402

from .models import Comissao, Oportunidade, StatusComissao  # noqa: E402
from .permissoes import central_required, eh_gestor  # noqa: E402
from .services import comissoes as comissoes_svc  # noqa: E402


@central_required
def comissoes(request):
    gestor = request.eh_gestor
    hoje = timezone.localdate()
    ano = int(request.GET["ano"]) if request.GET.get("ano", "").isdigit() else hoje.year
    if request.method == "POST":
        if not gestor:
            raise Http404()
        c = get_object_or_404(Comissao, pk=request.POST.get("comissao") or 0)
        try:
            comissoes_svc.marcar_paga(c, _data(request.POST.get("paga_em")) or hoje, request.funcionario)
            messages.success(request, "Comissão marcada como paga.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect(f"{request.path}?ano={ano}")

    qs = Comissao.objects.filter(oportunidade__ano_referencia=ano).select_related("oportunidade__empresa", "vendedor", "representada__carteira")
    if not gestor:
        qs = qs.filter(vendedor=request.funcionario)
    soma = lambda q, st: q.filter(status=st).aggregate(t=Sum("valor_brl"))["t"] or Decimal(0)  # noqa: E731
    por_vendedor = {}
    por_rep = {}
    for c in qs:
        for chave, d in ((c.vendedor, por_vendedor), (c.representada, por_rep)):
            linha = d.setdefault(chave, {"acumulada": Decimal(0), "paga": Decimal(0), "n": 0})
            linha[c.status] += c.valor_brl
            linha["n"] += 1
    sem_confirmacao = Oportunidade.objects.filter(etapa__tipo="ganha", ano_referencia=ano, confirmacao_fechamento="").select_related("empresa", "carteira", "responsavel")
    if not gestor:
        sem_confirmacao = sem_confirmacao.filter(responsavel=request.funcionario)
    anos = sorted({hoje.year, ano, *Oportunidade.objects.values_list("ano_referencia", flat=True).distinct()}, reverse=True)
    return render(request, "comercial/comissoes.html", {
        "aba": "comissoes", "gestor": gestor, "ano": ano, "anos": anos, "lista": qs,
        "acumulada": soma(qs, StatusComissao.ACUMULADA), "paga": soma(qs, StatusComissao.PAGA),
        "por_vendedor": sorted(por_vendedor.items(), key=lambda kv: -(kv[1]["acumulada"] + kv[1]["paga"])),
        "por_representada": sorted(por_rep.items(), key=lambda kv: -(kv[1]["acumulada"] + kv[1]["paga"])),
        "sem_confirmacao": sem_confirmacao, "hoje_iso": hoje.isoformat(),
    })
