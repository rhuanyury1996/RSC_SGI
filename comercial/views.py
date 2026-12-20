import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from crm.choices import ESTADOS_BR
from crm.models import Contato, Empresa, PapelCompra, StatusConta
from funcionarios.models import Funcionario

from .migracao import GRUPO_VENDEDOR, UF_REGIAO
from config.ptbr import plural
from .models import (
    DesdobramentoMeta, Meta, MetaAtividade, Moeda, TaxaCambio, Proposta, StatusProposta, TipoProposta, AtividadeComercial, Carteira, EtapaFunil, ConfirmacaoFechamento, MotivoPerda, Oportunidade, Origem, PRAZO_FOLLOWUP_DIAS, Temperatura, ParametroComercial,
    Produto, StatusAtividade, TipoAtividade, TipoEtapa, RESULTADOS_POR_TIPO,
)
from .permissoes import central_required, gestor_required, pode_editar
from .services import comissoes as comissoes_svc, fluxo, kpis, oportunidades as svc, painel, propostas as propostas_svc

SO_LEITURA = "Esta oportunidade é de outro vendedor: só leitura."


# ------------------------------------------------------------------ utilitários


def _dec(txt) -> Decimal | None:
    txt = (txt or "").strip().replace("R$", "").replace("€", "").strip()
    if not txt:
        return None
    if "," in txt:  # 1.234,56
        txt = txt.replace(".", "").replace(",", ".")
    try:
        return Decimal(txt)
    except InvalidOperation:
        raise ValidationError({"valor": f"Valor inválido: {txt}"})


def _data(txt) -> date | None:
    try:
        return date.fromisoformat(txt) if txt else None
    except ValueError:
        raise ValidationError({"data": "Data inválida."})


def _erro(exc: ValidationError, status=400):
    erros = exc.message_dict if hasattr(exc, "error_dict") else {"__all__": exc.messages}
    return JsonResponse({"ok": False, "erros": erros}, status=status)


def _negado(msg=SO_LEITURA):
    return JsonResponse({"ok": False, "erros": {"__all__": [msg]}}, status=403)


def acao_json(view):
    """POST com login e grupo; ValidationError vira JSON 400 para o diálogo mostrar."""
    @require_POST
    @central_required
    def _wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except ValidationError as exc:
            return _erro(exc)
    _wrapped.__name__ = view.__name__
    return _wrapped


def _editavel(request, obj) -> bool:
    return pode_editar(request.user, request.funcionario, obj)


def _base():
    return Oportunidade.objects.select_related("empresa", "carteira", "etapa", "responsavel", "produto")


def _com_semaforo(qs):
    params = ParametroComercial.atual()
    hoje = timezone.localdate()
    return [{"opp": o, "semaforo": svc.semaforo(o, hoje, params), "atraso": svc.dias_de_atraso_followup(o, hoje)} for o in qs]


# ------------------------------------------------------------------ Meu dia e Carteira


@central_required
def meu_dia(request):
    hoje = timezone.localdate()
    minhas = _base().filter(responsavel=request.funcionario) if request.funcionario else Oportunidade.objects.none()
    followups = minhas.abertas().filter(proxima_acao_data__lte=hoje).order_by("proxima_acao_data")
    return render(request, "comercial/meu_dia.html", {
        "aba": "meu_dia", "hoje": hoje, "funcionario": request.funcionario,
        "resumo": svc.resumo_pipeline(minhas, hoje), "followups": _com_semaforo(followups),
        "dias_frio": ParametroComercial.atual().semaforo_amarelo_ate_dias,
        "semana": kpis.placar_semana(request.funcionario, hoje) if request.funcionario and not request.eh_gestor else None,
        **_contexto_dialogos(request),
    })


def _filtrar(request):
    g = request.GET
    f = {k: g.get(k, "") for k in ("ano", "carteira", "etapa", "resp", "q")}
    f["escopo"] = g.get("escopo", "minhas")
    f["vis"] = "lista" if g.get("vis") == "lista" else "quadro"
    qs = _base()
    if f["ano"].isdigit():
        qs = qs.do_ano(int(f["ano"]))
    elif not g:  # primeira visita: ano corrente
        f["ano"] = str(timezone.localdate().year)
        qs = qs.do_ano(int(f["ano"]))
    for campo, filtro in (("carteira", "carteira_id"), ("etapa", "etapa_id")):
        if f[campo].isdigit():
            qs = qs.filter(**{filtro: int(f[campo])})
    if f["q"]:
        qs = qs.filter(Q(empresa__nome__icontains=f["q"]) | Q(titulo__icontains=f["q"]))
    if request.eh_gestor:
        if f["resp"].isdigit():
            qs = qs.filter(responsavel_id=int(f["resp"]))
    elif f["escopo"] != "todas" and request.funcionario:
        qs = qs.filter(responsavel=request.funcionario)
    return qs.order_by("proxima_acao_data", "-criada_em"), f


def _contexto_dialogos(request):
    """Dados dos diálogos compartilhados (registrar atividade, nova oportunidade)."""
    abertas = _base().abertas()
    if not request.eh_gestor and request.funcionario:
        abertas = abertas.filter(responsavel=request.funcionario)
    return {
        "eh_gestor": request.eh_gestor,
        "opps_abertas": abertas.order_by("empresa__nome"),
        "empresas_todas": Empresa.objects.filter(ativa=True).order_by("nome"),
        "tipos_registro": [(v, l) for v, l in TipoAtividade.choices if v in ("ligacao", "email", "whatsapp", "reuniao", "visita", "tarefa")],
        "resultados_por_tipo": {t: [(r.value, r.label) for r in rs] for t, rs in RESULTADOS_POR_TIPO.items()},
        "motivos": MotivoPerda.choices, "origens": Origem.choices, "temperaturas": Temperatura.choices, "confirmacoes": ConfirmacaoFechamento.choices,
        "carteiras": Carteira.objects.filter(ativa=True),
        "produtos": Produto.objects.filter(ativo=True).select_related("carteira"),
        "vendedores": Funcionario.objects.filter(vinculos_comerciais__isnull=False, ativo=True).distinct(),
        "hoje_iso": timezone.localdate().isoformat(), "tipos_proposta": TipoProposta.choices,
    }


@central_required
def carteira(request):
    qs, f = _filtrar(request)
    itens = _com_semaforo(qs)
    etapas = list(EtapaFunil.objects.filter(carteira__isnull=True, ativa=True))
    colunas = [{"etapa": e, "itens": [i for i in itens if i["opp"].etapa_id == e.pk]} for e in etapas]
    for c in colunas:
        c["soma"] = sum(i["opp"].valor_brl() for i in c["itens"])
    for i in itens:
        i["editavel"] = _editavel(request, i["opp"])
    anos = Oportunidade.objects.order_by("-ano_referencia").values_list("ano_referencia", flat=True).distinct()
    sel = Carteira.objects.filter(pk=int(f["carteira"])).first() if f["carteira"].isdigit() else None
    return render(request, "comercial/carteira.html", {
        "aba": "carteira", "carteira_sel": sel, "f": f, "itens": itens, "hoje_data": timezone.localdate(), "colunas": colunas, "etapas": etapas,
        "resumo": svc.resumo_pipeline(qs), "anos": anos,
        "dias_frio": ParametroComercial.atual().semaforo_amarelo_ate_dias,
        **_contexto_dialogos(request),
    })


@central_required
def carteira_exportar(request):
    from openpyxl import Workbook

    qs, _ = _filtrar(request)
    wb = Workbook()
    ws = wb.active
    ws.title = "Carteira"
    ws.append(["Empresa", "Carteira", "Produto", "Etapa", "Moeda", "Valor", "Valor (R$)", "Probabilidade",
               "Previsão", "Ano", "Próxima ação", "Data", "Responsável"])
    for o in qs:
        ws.append([
            o.empresa.nome, o.carteira.nome, o.produto.nome if o.produto else "", o.etapa.nome, o.moeda,
            float(o.valor_negocio), float(o.valor_brl()), float(o.probabilidade_efetiva), o.previsao_fechamento,
            o.ano_referencia, o.proxima_acao if o.aberta else "", o.proxima_acao_data if o.aberta else None,
            o.responsavel.nome_completo,
        ])
    buf = io.BytesIO()
    wb.save(buf)
    resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = 'attachment; filename="carteira.xlsx"'
    return resp


@central_required
def gaveta(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    timeline = o.atividades.filter(status=StatusAtividade.CONCLUIDA).select_related("vendedor").order_by("-data_hora")[:40]
    return render(request, "comercial/_gaveta.html", {
        "o": o, "editavel": _editavel(request, o), "timeline": timeline,
        "a_fazer": o.atividades.filter(status=StatusAtividade.A_FAZER).order_by("data_prevista"),
        "etapas": EtapaFunil.objects.filter(carteira__isnull=True, ativa=True),
        "semaforo": svc.semaforo(o), "temperaturas": Temperatura.choices, "confirmacoes": ConfirmacaoFechamento.choices, "prazo_dias": PRAZO_FOLLOWUP_DIAS.get(o.temperatura, 20), "propostas": o.propostas.defer("arquivo"), "orcamentos": list(o.orcamentos_gexcon.all()) + list(o.orcamentos_raven.all()),
    })


# ------------------------------------------------------------------ ações (JSON)


@acao_json
def oportunidade_etapa(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    if not _editavel(request, o):
        return _negado()
    p = request.POST
    etapa = get_object_or_404(EtapaFunil.para_carteira(o.carteira), pk=p.get("etapa") or 0)
    svc.mover_etapa(
        o, etapa, autor=request.funcionario,
        motivo_perda=p.get("motivo_perda", ""), detalhe_perda=p.get("detalhe_perda", ""),
        valor_final=_dec(p.get("valor_final")), proxima_acao=p.get("proxima_acao") or None,
        proxima_acao_data=_data(p.get("proxima_acao_data")),
        confirmacao=p.get("confirmacao", ""), confirmacao_ref=p.get("confirmacao_ref", ""),
    )
    return JsonResponse({"ok": True})


@acao_json
def oportunidade_entrega(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    if not _editavel(request, o) or not hasattr(o, "ordem_servico"):
        return _negado()
    fluxo.concluir_entrega(o.ordem_servico, request.funcionario)
    return JsonResponse({"ok": True})


@acao_json
def oportunidade_confirmar_fechamento(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    if not _editavel(request, o):
        return _negado()
    comissoes_svc.confirmar_fechamento(o, request.POST.get("confirmacao", ""), request.POST.get("confirmacao_ref", ""))
    return JsonResponse({"ok": True})


@acao_json
def oportunidade_proxima_acao(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    if not _editavel(request, o):
        return _negado()
    acao, data = request.POST.get("proxima_acao", "").strip(), _data(request.POST.get("proxima_acao_data"))
    if not acao or not data:
        raise ValidationError({"proxima_acao": "Informe a próxima ação e a data."})
    o.proxima_acao, o.proxima_acao_data, o.revisar_migracao = acao[:200], data, False
    o.full_clean()
    o.save()
    return JsonResponse({"ok": True})


@acao_json
def oportunidade_temperatura(request, pk):
    o = get_object_or_404(_base(), pk=pk)
    if not _editavel(request, o):
        return _negado()
    t = request.POST.get("temperatura", "")
    if t not in Temperatura.values:
        raise ValidationError({"temperatura": "Escolha uma temperatura válida."})
    o.temperatura = t
    o.save(update_fields=["temperatura", "atualizada_em"])
    return JsonResponse({"ok": True})


@acao_json
def oportunidade_nova(request):
    p = request.POST
    empresa = get_object_or_404(Empresa, pk=p.get("empresa") or 0)
    cart = get_object_or_404(Carteira, pk=p.get("carteira") or 0)
    produto = Produto.objects.filter(pk=p["produto"], carteira=cart).first() if p.get("produto") else None
    resp = request.funcionario
    if request.eh_gestor and p.get("responsavel"):
        resp = get_object_or_404(Funcionario, pk=p["responsavel"])
    elif request.eh_gestor and resp is None:
        resp = svc.sugerir_responsavel(empresa, cart, produto)
    if resp is None:
        raise ValidationError({"responsavel": "Não há responsável: escolha um vendedor."})
    opp = Oportunidade(
        empresa=empresa, carteira=cart, produto=produto, responsavel=resp, criada_por=request.funcionario,
        etapa=EtapaFunil.para_carteira(cart).order_by("ordem").first(), moeda=(produto.moeda if produto else cart.moeda_padrao),
        titulo=f"{(produto.nome if produto else cart.nome)} — {empresa.nome_curto or empresa.nome}"[:200],
        valor=_dec(p.get("valor")) or Decimal("0"), previsao_fechamento=_data(p.get("previsao_fechamento")),
        temperatura=p.get("temperatura") if p.get("temperatura") in Temperatura.values else Temperatura.MORNO,
        origem=p.get("origem") or Origem.OUTRO, proxima_acao=p.get("proxima_acao", "").strip()[:200],
        proxima_acao_data=_data(p.get("proxima_acao_data")),
    )
    opp.full_clean(exclude=["ano_referencia"])
    opp.save()
    return JsonResponse({"ok": True, "id": opp.pk})


@acao_json
def atividade_registrar(request):
    p = request.POST
    o = get_object_or_404(_base(), pk=p["oportunidade"]) if p.get("oportunidade") else None
    if o is not None and not _editavel(request, o):
        return _negado()
    vendedor = o.responsavel if o else request.funcionario
    if vendedor is None:
        raise ValidationError({"__all__": "Seu usuário não está ligado a um funcionário."})
    empresa = o.empresa if o else get_object_or_404(Empresa, pk=p.get("empresa") or 0)
    a_fazer = p.get("status") == StatusAtividade.A_FAZER
    reuniao = None
    if p.get("data_reuniao"):
        try:
            reuniao = timezone.make_aware(datetime.fromisoformat(p["data_reuniao"]))
        except ValueError:
            raise ValidationError({"data_reuniao": "Data e hora inválidas."})
    svc.registrar_atividade(
        vendedor=vendedor, autor=request.funcionario, tipo=p.get("tipo", ""), oportunidade=o, empresa=empresa,
        status=StatusAtividade.A_FAZER if a_fazer else StatusAtividade.CONCLUIDA,
        resultado=p.get("resultado", ""), material_enviado=p.get("material") == "on", anotacao=p.get("anotacao", ""),
        titulo=p.get("titulo", ""), data_prevista=_data(p.get("data_prevista")) if a_fazer else None,
        prioridade=p.get("prioridade") or "normal", proxima_acao=p.get("proxima_acao", ""),
        proxima_acao_data=_data(p.get("proxima_acao_data")), data_reuniao=reuniao,
    )
    return JsonResponse({"ok": True})


# ------------------------------------------------------------------ Empresas e Contatos


def _empresa_editavel(request, empresa) -> bool:
    return request.eh_gestor or (request.funcionario is not None and empresa.dono_id == request.funcionario.pk)


@central_required
def empresas(request):
    g = request.GET
    f = {k: g.get(k, "") for k in ("q", "uf", "dono", "status", "alvo")}
    qs = Empresa.objects.filter(ativa=True).select_related("dono")
    if f["q"]:
        qs = qs.filter(Q(nome__icontains=f["q"]) | Q(cidade__icontains=f["q"]))
    for campo in ("uf", "dono", "status"):
        if f[campo]:
            qs = qs.filter(**{{"uf": "estado", "dono": "dono_id", "status": "status"}[campo]: f[campo]})
    if f["alvo"]:
        qs = qs.filter(conta_alvo=True)
    total = qs.count()
    return render(request, "comercial/empresas.html", {
        "aba": "empresas", "f": f, "empresas": qs.order_by("nome")[:300], "total": total,
        "ufs": ESTADOS_BR, "status_opcoes": StatusConta.choices,
        "donos": Funcionario.objects.filter(ativo=True, contas_comerciais__isnull=False).distinct(),
        "vendedores": Funcionario.objects.filter(vinculos_comerciais__isnull=False, ativo=True).distinct(),
        **_contexto_dialogos(request),
    })


@require_POST
@central_required
def empresas_lote(request):
    p = request.POST
    alvos = Empresa.objects.filter(pk__in=[i for i in p.getlist("ids") if i.isdigit()])
    acao = p.get("acao", "")
    valor = p.get("valor_" + acao, "")
    if acao == "dono" and not request.eh_gestor:
        messages.error(request, "Só o gestor redistribui contas.")
        return redirect(request.META.get("HTTP_REFERER") or "central_empresas")
    ok = [e for e in alvos if _empresa_editavel(request, e)]
    if acao == "dono":
        novo = Funcionario.objects.filter(pk=valor).first() if valor else None
        Empresa.objects.filter(pk__in=[e.pk for e in ok]).update(dono=novo)
    elif acao in ("alvo_sim", "alvo_nao"):
        Empresa.objects.filter(pk__in=[e.pk for e in ok]).update(conta_alvo=acao == "alvo_sim")
    elif acao == "status" and valor in dict(StatusConta.choices):
        Empresa.objects.filter(pk__in=[e.pk for e in ok]).update(status=valor)
    else:
        messages.error(request, "Escolha uma ação válida.")
        return redirect("central_empresas")
    pulou = len(alvos) - len(ok)
    messages.success(request, f"{plural(len(ok), 'empresa atualizada', 'empresas atualizadas')}." + (f" {plural(pulou, 'ignorada', 'ignoradas')}: não são suas." if pulou else ""))
    return redirect(request.META.get("HTTP_REFERER") or "central_empresas")


@central_required
def empresa_ficha(request, pk):
    e = get_object_or_404(Empresa.objects.select_related("dono"), pk=pk)
    timeline = (AtividadeComercial.objects.filter(empresa=e, status=StatusAtividade.CONCLUIDA)
                .select_related("vendedor", "oportunidade").order_by("-data_hora")[:60])
    return render(request, "comercial/empresa_ficha.html", {
        "aba": "empresas", "e": e, "contatos": e.contatos.filter(ativo=True), "timeline": timeline,
        "oportunidades": _com_semaforo(_base().filter(empresa=e).order_by("-ano_referencia", "proxima_acao_data")),
        "editavel": _empresa_editavel(request, e), **_contexto_dialogos(request),
    })


@central_required
def contatos(request):
    g = request.GET
    f = {k: g.get(k, "") for k in ("q", "papel", "empresa")}
    qs = Contato.objects.filter(ativo=True).select_related("empresa", "empresa__dono")
    if f["q"]:
        qs = qs.filter(Q(nome__icontains=f["q"]) | Q(sobrenome__icontains=f["q"]) | Q(email__icontains=f["q"]) | Q(empresa__nome__icontains=f["q"]))
    if f["papel"]:
        qs = qs.filter(papel_compra=f["papel"])
    if f["empresa"].isdigit():
        qs = qs.filter(empresa_id=int(f["empresa"]))
    return render(request, "comercial/contatos.html", {
        "aba": "contatos", "f": f, "contatos": qs.order_by("empresa__nome", "nome")[:300], "total": qs.count(),
        "papeis": PapelCompra.choices, **_contexto_dialogos(request),
    })


@require_POST
@central_required
def contatos_lote(request):
    p = request.POST
    papel = p.get("papel", "")
    if papel not in dict(PapelCompra.choices) and papel != "":
        messages.error(request, "Papel inválido.")
        return redirect("central_contatos")
    alvos = Contato.objects.filter(pk__in=[i for i in p.getlist("ids") if i.isdigit()]).select_related("empresa")
    ok = [c.pk for c in alvos if _empresa_editavel(request, c.empresa)]
    Contato.objects.filter(pk__in=ok).update(papel_compra=papel)
    pulou = len(alvos) - len(ok)
    messages.success(request, f"{plural(len(ok), 'contato atualizado', 'contatos atualizados')}." + (f" {plural(pulou, 'ignorado', 'ignorados')}: a conta não é sua." if pulou else ""))
    return redirect(request.META.get("HTTP_REFERER") or "central_contatos")


def _vendedores_comerciais():
    return Funcionario.objects.filter(usuario__groups__name=GRUPO_VENDEDOR, ativo=True).distinct().order_by("nome")


@central_required
def metas(request):
    hoje = timezone.localdate()
    ver_como = None
    if request.eh_gestor and request.GET.get("vendedor", "").isdigit():
        ver_como = get_object_or_404(_vendedores_comerciais(), pk=int(request.GET["vendedor"]))
    alvo = ver_como or (None if request.eh_gestor else request.funcionario)
    anos = kpis.anos_com_meta()
    ano = int(request.GET["ano"]) if request.GET.get("ano", "").isdigit() else kpis.ano_padrao(hoje)
    ctx = {"aba": "metas", "hoje": hoje, "anos": anos, "ano": ano, "ver_como": ver_como,
           "anual": kpis.metas_anuais(ano, alvo, hoje) if ano else None,
           "cascata": kpis.cascata(ano, _vendedores_comerciais(), hoje, alvo) if ano else None, **_contexto_dialogos(request)}
    if alvo:
        ctx.update(semana=kpis.placar_semana(alvo, hoje), mes=kpis.placar_mes(alvo, hoje))
    else:
        ctx["grade"] = kpis.grade_equipe(_vendedores_comerciais(), hoje)
    return render(request, "comercial/metas.html", ctx)


def _num(txt, inteiro=False):
    v = _dec(txt) or Decimal(0)
    return int(v) if inteiro else v


# (campo, rótulo, explicação, unidade)
CAMPOS_SEMANA = (
    ("ligacoes", "Ligações", "feitas na semana", "/sem"),
    ("materiais_pct", "Materiais enviados", "em % das ligações", "%"),
    ("reunioes", "Reuniões agendadas", "por ligação ou criadas à mão", "/sem"),
    ("followups", "Follow-ups", "contatos em negociação", "/sem"),
    ("propostas_semana", "Propostas emitidas", "na semana", "/sem"),
)
CAMPOS_MES = (
    ("propostas_mes", "Propostas emitidas", "no mês", "/mês"),
    ("noshow_max_pct", "No-show máximo", "reuniões em que o cliente faltou", "%"),
    ("solicitacao_min_pct", "Pedido de proposta mínimo", "em % das reuniões realizadas", "%"),
)
CAMPOS_GERAIS = (
    ("semaforo_verde_ate_dias", "Semáforo verde", "até quantos dias sem contato", "dias"),
    ("semaforo_amarelo_ate_dias", "Semáforo amarelo", "acima disso fica vermelho", "dias"),
    ("desconto_aprovacao_pct", "Desconto com aprovação", "acima disso o gestor aprova", "%"),
    ("taxa_euro", "Taxa do euro", "reais por euro", "R$"),
)


def _mes(txt, padrao):
    try:
        y, m = (txt or "").split("-")
        return date(int(y), int(m), 1)
    except ValueError:
        return padrao


def _salvar_metas(request, params, etapas, vendedores, ano, mes):
    """Grava a seção enviada (atividade, gerais ou anuais). Devolve a lista de erros; vazia = gravou."""
    p, acao, erros = request.POST, request.POST.get("acao"), []
    if acao == "atividade":
        valores = {c: _num(p.get(c), inteiro=True) for c, *_ in CAMPOS_SEMANA + CAMPOS_MES}
        if any(valores[c] > 100 for c in ("materiais_pct", "noshow_max_pct", "solicitacao_min_pct")):
            return ["Os percentuais ficam entre 0 e 100."]
        MetaAtividade.objects.update_or_create(vigencia=mes, defaults=valores)
    elif acao == "gerais":
        novos = {c: _num(p.get(c), inteiro=c.endswith("_dias")) for c, *_ in CAMPOS_GERAIS}
        if novos["semaforo_verde_ate_dias"] >= novos["semaforo_amarelo_ate_dias"]:
            erros.append("O limite do verde precisa ser menor que o do amarelo.")
        probs = {e.pk: _num(p.get(f"prob_{e.pk}")) / 100 for e in etapas}
        if any(not 0 <= v <= 1 for v in probs.values()):
            erros.append("A probabilidade de cada etapa fica entre 0% e 100%.")
        if not erros:
            with transaction.atomic():
                taxa_mudou = params.taxa_euro != novos["taxa_euro"]
                for c, v in novos.items():
                    setattr(params, c, v)
                params.save()
                if taxa_mudou:  # cada mudança de taxa fica na tabela de cotações, com quem alterou
                    TaxaCambio.objects.update_or_create(moeda=Moeda.EUR, vigencia=timezone.localdate(), defaults={
                        "taxa": novos["taxa_euro"], "origem": "Gestão de metas", "criada_por": request.funcionario})
                for e in etapas:
                    EtapaFunil.objects.filter(pk=e.pk).update(probabilidade=probs[e.pk])
    elif acao == "anuais":
        linhas = []
        for m in Meta.objects.filter(ano=ano):
            partes = {v.pk: _num(p.get(f"parte_{m.pk}_{v.pk}")) for v in vendedores}
            if abs(sum(partes.values()) - 100) >= Decimal("0.01"):
                erros.append(f"A divisão de \"{m.rotulo}\" soma {sum(partes.values())}%: precisa dar 100%.")
            qtd = p.get(f"qtd_{m.pk}", "").strip()
            linhas.append((m, _num(p.get(f"valor_{m.pk}")), int(qtd) if qtd else None, partes))
        if not erros:
            with transaction.atomic():
                for m, valor, qtd, partes in linhas:
                    m.valor, m.quantidade = valor, qtd
                    m.save()
                    for vid, pct in partes.items():
                        DesdobramentoMeta.objects.update_or_create(meta=m, vendedor_id=vid, defaults={"percentual": pct})
    else:
        erros.append("Ação desconhecida.")
    return erros


@gestor_required
def gestao_metas(request):
    vendedores = list(_vendedores_comerciais())
    hoje = timezone.localdate()
    ano = int(request.POST.get("ano") or request.GET.get("ano") or 0) or kpis.ano_padrao() or hoje.year
    mes = _mes(request.POST.get("mes") or request.GET.get("mes"), hoje.replace(day=1))
    params = ParametroComercial.atual()
    etapas = list(EtapaFunil.objects.filter(carteira__isnull=True, tipo=TipoEtapa.ABERTA, ativa=True))
    if request.method == "POST":
        try:
            erros = _salvar_metas(request, params, etapas, vendedores, ano, mes)
        except (ValidationError, ValueError):
            erros = ["Há um número inválido no formulário."]
        if not erros:
            messages.success(request, "Metas salvas. O histórico guarda quem mudou e quando.")
            return redirect(f"{request.path}?ano={ano}&mes={mes:%Y-%m}")
        for e in erros:
            messages.error(request, e)
    em_vigor = MetaAtividade.em(mes)
    partes = {(d.meta_id, d.vendedor_id): d.percentual for d in DesdobramentoMeta.objects.filter(meta__ano=ano)}
    linhas = [{"meta": m, "partes": [(v, partes.get((m.pk, v.pk), 0)) for v in vendedores]} for m in Meta.objects.filter(ano=ano).select_related("carteira")]
    return render(request, "comercial/gestao_metas.html", {
        "aba": "gestao", "ano": ano, "anos": kpis.anos_com_meta(), "mes": mes, "linhas": linhas, "vendedores": vendedores,
        "em_vigor": em_vigor, "vigencias": MetaAtividade.objects.all(),
        "semana": [(*campo, getattr(em_vigor, campo[0])) for campo in CAMPOS_SEMANA],
        "mensal": [(*campo, getattr(em_vigor, campo[0])) for campo in CAMPOS_MES],
        "gerais": [(*campo, getattr(params, campo[0])) for campo in CAMPOS_GERAIS],
        "probs": [(f"prob_{e.pk}", e.nome, e.get_fase_display(), "%", int(e.probabilidade * 100)) for e in etapas], **_contexto_dialogos(request)})


# ------------------------------------------------------------------ propostas

@central_required
def propostas(request):
    itens = Proposta.objects.select_related("oportunidade__empresa", "oportunidade__carteira", "oportunidade__responsavel")
    f = {k: request.GET.get(k, "") for k in ("ano", "status", "tipo", "q")}
    if f["ano"].isdigit():
        itens = itens.filter(ano=int(f["ano"]))
    if f["status"] in StatusProposta.values:
        itens = itens.filter(status=f["status"])
    if f["tipo"] in TipoProposta.values:
        itens = itens.filter(tipo_proposta=f["tipo"])
    if f["q"]:
        itens = itens.filter(Q(titulo__icontains=f["q"]) | Q(oportunidade__empresa__nome__icontains=f["q"]))
    itens = list(itens.defer("arquivo")[:300])
    for p in itens:
        p.editavel = _editavel(request, p.oportunidade)
        p.proximos = [(v, StatusProposta(v).label) for v in sorted(propostas_svc.TRANSICOES.get(p.status, ()))]
    return render(request, "comercial/propostas.html", {
        "aba": "propostas", "itens": itens, "f": f, "status_opcoes": StatusProposta.choices, "tipos": TipoProposta.choices,
        "anos": Proposta.objects.order_by("-ano").values_list("ano", flat=True).distinct(), **_contexto_dialogos(request),
    })


@central_required
def proposta_previa(request):
    o = get_object_or_404(_base(), pk=request.GET.get("oportunidade") or 0)
    tipo = request.GET.get("tipo") or propostas_svc.tipo_sugerido(o)
    return JsonResponse({"tipo": tipo, "titulo": propostas_svc.previa(o, tipo, request.GET.get("servico", "")),
                         "servico": propostas_svc._servico(o, "")})


@acao_json
def proposta_abrir(request):
    o = get_object_or_404(_base(), pk=request.POST.get("oportunidade") or 0)
    if not _editavel(request, o):
        return _negado()
    p = propostas_svc.abrir(o, tipo=request.POST.get("tipo", ""), servico=request.POST.get("servico", ""), autor=request.funcionario)
    return JsonResponse({"ok": True, "codigo": p.codigo, "titulo": p.titulo})


def _da_proposta(request, pk):
    p = get_object_or_404(Proposta.objects.select_related("oportunidade__empresa"), pk=pk)
    return p, _editavel(request, p.oportunidade)


@acao_json
def proposta_status(request, pk):
    p, ok = _da_proposta(request, pk)
    if not ok:
        return _negado()
    d = request.POST
    propostas_svc.mudar_status(p, d.get("status", ""), autor=request.funcionario, valor_final=_dec(d.get("valor_final")),
                               motivo_perda=d.get("motivo_perda", ""), detalhe_perda=d.get("detalhe_perda", ""),
                               gestor=request.eh_gestor)
    return JsonResponse({"ok": True})


@acao_json
def proposta_anexar(request, pk):
    p, ok = _da_proposta(request, pk)
    if not ok:
        return _negado()
    if "arquivo" not in request.FILES:
        raise ValidationError({"arquivo": "Escolha o arquivo."})
    propostas_svc.anexar(p, request.FILES["arquivo"])
    return JsonResponse({"ok": True})


@central_required
def proposta_download(request, pk):
    p = get_object_or_404(Proposta, pk=pk)
    if not p.arquivo:
        raise Http404
    r = HttpResponse(bytes(p.arquivo), content_type="application/octet-stream")
    r["Content-Disposition"] = f'attachment; filename="{p.nome_arquivo}"'
    return r


# ------------------------------------------------------------------ painel do gestor

METRICAS = (("atividades", "Atividades"), ("oportunidades", "Oportunidades"), ("pipeline", "Pipeline"))


def _data_get(txt, padrao):
    try:
        return date.fromisoformat(txt)
    except (TypeError, ValueError):
        return padrao


@gestor_required
def gestor(request):
    from urllib.parse import urlencode

    from .templatetags.comercial_fmt import brl

    g, hoje = request.GET, timezone.localdate()
    vendedores = list(_vendedores_comerciais())
    vendedor = next((v for v in vendedores if str(v.pk) == g.get("vendedor")), None)
    ate = _data_get(g.get("ate"), hoje)
    de = min(_data_get(g.get("de"), date(ate.year, 1, 1)), ate)
    metrica = g.get("metrica") if g.get("metrica") in dict(METRICAS) else "atividades"
    uf = g.get("uf", "").upper() if g.get("uf", "").upper() in UF_REGIAO else ""
    pond, todas = g.get("pond") == "1", g.get("todas") == "1"
    taxa = ParametroComercial.atual().taxa_euro

    mapa = painel.mapa_por_uf(vendedor, de, ate, taxa)
    maximo = max((v[metrica] for v in mapa.values()), default=0) or 1
    grade = [{"uf": u, "nivel": 0 if not mapa.get(u, {}).get(metrica) else 1 + int(4 * mapa[u][metrica] / maximo),
              "valor_fmt": brl(mapa.get(u, {}).get(metrica, 0)) if metrica == "pipeline" else mapa.get(u, {}).get(metrica, 0)}
             for u in sorted(UF_REGIAO)]
    base = {"vendedor": vendedor.pk if vendedor else "", "de": de.isoformat(), "ate": ate.isoformat(), "uf": uf,
            "metrica": metrica, "pond": int(pond), "todas": int(todas)}
    sem = lambda *chaves: urlencode({k: v for k, v in base.items() if k not in chaves})
    lig = painel.ligacoes_por_semana(vendedores if not vendedor else [vendedor], hoje)
    return render(request, "comercial/gestor.html", {
        "aba": "gestor", "vendedores": vendedores, "vendedor": vendedor, "de": de, "ate": ate, "uf": uf, "metrica": metrica,
        "metricas": METRICAS, "pond": pond, "todas": todas, "grade": grade,
        "ind": painel.indicadores(vendedor, ate), "criticas": painel.criticas(vendedor, hoje, None if todas else 10),
        "regiao": painel.por_que_regiao(uf, vendedor, de, ate, taxa) if uf else None,
        "pxv": painel.produto_x_vendedor(taxa, pond), "maiores": painel.maiores_abertos(vendedor, taxa), "lig": lig,
        "funil": painel.funil(vendedor, de, ate), "gp": painel.ganhos_e_perdas(vendedor, de, ate, taxa),
        "origens": painel.por_origem(vendedor, de, ate, taxa),
        "por_cliente": painel.pipeline_por_cliente(vendedor, taxa), "por_opp": painel.atividade_por_oportunidade(vendedor, de, ate),
        "pos": painel.pos_venda(vendedor, ate.year),
        "qs_base": sem("todas"), "qs_sem_metrica": sem("metrica"), "qs_sem_uf": sem("uf"), "qs_sem_pond": sem("pond"),
        **_contexto_dialogos(request)})
