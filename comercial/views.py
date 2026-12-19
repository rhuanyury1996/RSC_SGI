from django.shortcuts import render
from django.utils import timezone

from .models import Carteira, EtapaFunil, Oportunidade, ParametroComercial
from .permissoes import central_required
from .services.oportunidades import resumo_pipeline, semaforo
from funcionarios.models import Funcionario


def _com_semaforo(qs):
    params = ParametroComercial.atual()
    hoje = timezone.localdate()
    return [{"opp": o, "semaforo": semaforo(o, hoje, params)} for o in qs]


def _base():
    return Oportunidade.objects.select_related("empresa", "carteira", "etapa", "responsavel")


@central_required
def meu_dia(request):
    hoje = timezone.localdate()
    minhas = _base().filter(responsavel=request.funcionario) if request.funcionario else Oportunidade.objects.none()
    followups = minhas.abertas().filter(proxima_acao_data__lte=hoje).order_by("proxima_acao_data")
    return render(request, "comercial/meu_dia.html", {
        "aba": "meu_dia", "hoje": hoje, "funcionario": request.funcionario,
        "resumo": resumo_pipeline(minhas, hoje), "followups": _com_semaforo(followups),
        "dias_frio": ParametroComercial.atual().semaforo_amarelo_ate_dias,
    })


@central_required
def carteira(request):
    g = request.GET
    f = {k: g.get(k, "") for k in ("ano", "carteira", "etapa", "resp")}
    f["escopo"] = g.get("escopo", "minhas")
    qs = _base()
    if f["ano"].isdigit():
        qs = qs.do_ano(int(f["ano"]))
    elif not g:  # primeira visita: ano corrente
        f["ano"] = str(timezone.localdate().year)
        qs = qs.do_ano(int(f["ano"]))
    for campo, filtro in (("carteira", "carteira_id"), ("etapa", "etapa_id")):
        if f[campo].isdigit():
            qs = qs.filter(**{filtro: int(f[campo])})
    if request.eh_gestor:
        if f["resp"].isdigit():
            qs = qs.filter(responsavel_id=int(f["resp"]))
    elif f["escopo"] != "todas" and request.funcionario:
        qs = qs.filter(responsavel=request.funcionario)
    anos = Oportunidade.objects.order_by("-ano_referencia").values_list("ano_referencia", flat=True).distinct()
    return render(request, "comercial/carteira.html", {
        "aba": "carteira", "f": f, "eh_gestor": request.eh_gestor,
        "itens": _com_semaforo(qs.order_by("proxima_acao_data", "-criada_em")), "resumo": resumo_pipeline(qs),
        "dias_frio": ParametroComercial.atual().semaforo_amarelo_ate_dias,
        "anos": anos, "carteiras": Carteira.objects.filter(ativa=True),
        "etapas": EtapaFunil.objects.filter(carteira__isnull=True, ativa=True),
        "vendedores": Funcionario.objects.filter(vinculos_comerciais__isnull=False, ativo=True).distinct(),
    })
