"""Regras de oportunidade e atividade (seção 8). Toda view e API passa por aqui."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, Count, DecimalField, ExpressionWrapper, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from . import comissoes, fluxo
from .cambio import taxa_para
from ..models import (
    PRAZO_FOLLOWUP_DIAS,
    ConfirmacaoFechamento,
    TIPOS_CONTATO,
    AtividadeComercial,
    Moeda,
    Oportunidade,
    OrigemRegistro,
    ParametroComercial,
    ResultadoAtividade,
    StatusAtividade,
    TipoAtividade,
    TipoEtapa,
    VinculoVendedor,
)

_DEC = DecimalField(max_digits=18, decimal_places=4)


def taxa_euro() -> Decimal:
    return ParametroComercial.atual().taxa_euro


# ------------------------------------------------------------------ valores em reais (no banco)


def expr_valor_negocio():
    """Ganha: valor final (com desconto, ajuste A10). Senão: valor da proposta."""
    return Case(
        When(etapa__tipo=TipoEtapa.GANHA, valor_final__isnull=False, then=F("valor_final")),
        default=F("valor"),
        output_field=_DEC,
    )


def expr_valor_brl(taxa: Decimal):
    return Case(
        When(etapa__tipo=TipoEtapa.GANHA, valor_brl_no_fechamento__isnull=False, then=F("valor_brl_no_fechamento")),
        When(moeda=Moeda.EUR, then=ExpressionWrapper(expr_valor_negocio() * Value(taxa), output_field=_DEC)),
        default=expr_valor_negocio(),
        output_field=_DEC,
    )


def com_valores(qs, taxa: Decimal | None = None):
    taxa = taxa if taxa is not None else taxa_euro()
    prob = Coalesce(F("probabilidade"), F("etapa__probabilidade"), output_field=_DEC)
    return qs.annotate(
        valor_brl_calc=expr_valor_brl(taxa),
        valor_ponderado_calc=ExpressionWrapper(expr_valor_brl(taxa) * prob, output_field=_DEC),
    )


def resumo_pipeline(qs, hoje: date | None = None, taxa: Decimal | None = None) -> dict:
    """Pipeline em aberto (exclui ganhas e perdidas — regra 3), ponderado, atrasadas e esfriando."""
    hoje = hoje or timezone.localdate()
    params = ParametroComercial.atual()
    taxa = taxa if taxa is not None else params.taxa_euro
    limite = timezone.now() - timedelta(days=params.semaforo_amarelo_ate_dias)
    abertas = com_valores(qs.abertas(), taxa)
    agg = abertas.aggregate(
        qtd=Count("pk"),
        aberto=Coalesce(Sum("valor_brl_calc"), Value(Decimal("0")), output_field=_DEC),
        ponderado=Coalesce(Sum("valor_ponderado_calc"), Value(Decimal("0")), output_field=_DEC),
        atrasadas=Count("pk", filter=Q(proxima_acao_data__lt=hoje)),
        esfriando=Count("pk", filter=Q(ultimo_contato__lt=limite) | Q(ultimo_contato__isnull=True)),
    )
    agg["aberto"] = Decimal(agg["aberto"]).quantize(Decimal("0.01"))
    agg["ponderado"] = Decimal(agg["ponderado"]).quantize(Decimal("0.01"))
    return agg


def dias_de_atraso_followup(opp: Oportunidade, hoje: date | None = None) -> int:
    """Dias além do prazo de contato da temperatura (0 se em dia ou se a oportunidade está fechada)."""
    if not opp.aberta:
        return 0
    hoje = hoje or timezone.localdate()
    base = timezone.localtime(opp.ultimo_contato or opp.criada_em).date()
    return max((hoje - base).days - PRAZO_FOLLOWUP_DIAS.get(opp.temperatura, 20), 0)


def semaforo(opp: Oportunidade, hoje: date | None = None, params: ParametroComercial | None = None) -> str:
    """verde até 7 dias sem contato, amarelo 8–14, vermelho acima ou próxima ação vencida."""
    hoje = hoje or timezone.localdate()
    params = params or ParametroComercial.atual()
    if opp.proxima_acao_data and opp.proxima_acao_data < hoje:
        return "vermelho"
    if opp.ultimo_contato is None:
        return "vermelho"
    dias = (hoje - timezone.localtime(opp.ultimo_contato).date()).days
    if dias <= params.semaforo_verde_ate_dias:
        return "verde"
    if dias <= params.semaforo_amarelo_ate_dias:
        return "amarelo"
    return "vermelho"


# ------------------------------------------------------------------ responsável sugerido (regra 6)


def sugerir_responsavel(empresa, carteira=None, produto=None, hoje: date | None = None):
    """Dono da conta → vendedor vinculado ao produto/carteira → vendedor da região."""
    hoje = hoje or timezone.localdate()
    if empresa is not None and empresa.dono_id and empresa.dono.ativo:
        return empresa.dono
    vigentes = VinculoVendedor.objects.filter(inicio__lte=hoje, vendedor__ativo=True).filter(
        Q(fim__isnull=True) | Q(fim__gte=hoje)
    ).select_related("vendedor")
    uf = (getattr(empresa, "estado", "") or "").upper()

    def escolher(qs):
        lista = list(qs.order_by("vendedor__nome", "pk"))
        com_uf = [v for v in lista if uf and uf in (v.regioes or [])]
        if com_uf:
            return com_uf[0].vendedor
        sem_restricao = [v for v in lista if not v.regioes]
        if len({v.vendedor_id for v in sem_restricao}) == 1:
            return sem_restricao[0].vendedor
        return None

    if produto is not None:
        achado = escolher(vigentes.filter(produto=produto))
        if achado:
            return achado
    if carteira is not None:
        achado = escolher(vigentes.filter(carteira=carteira, produto__isnull=True))
        if achado:
            return achado
    if uf:
        regional = [v for v in vigentes if uf in (v.regioes or [])]
        if regional:
            return regional[0].vendedor
    return None


# ------------------------------------------------------------------ etapa


@transaction.atomic
def mover_etapa(
    opp: Oportunidade,
    etapa,
    *,
    autor=None,
    motivo_perda: str = "",
    detalhe_perda: str = "",
    valor_final: Decimal | None = None,
    proxima_acao: str | None = None,
    proxima_acao_data: date | None = None,
    confirmacao: str = "",
    confirmacao_ref: str = "",
) -> Oportunidade:
    """Muda a etapa validando as regras e registra a atividade "mudança de etapa"."""
    if opp.etapa_id == etapa.pk:
        return opp
    anterior = opp.etapa
    if anterior.tipo != TipoEtapa.ABERTA and etapa.tipo == TipoEtapa.ABERTA and not (
        (proxima_acao or "").strip() and proxima_acao_data
    ):
        raise ValidationError({"proxima_acao": "Para reabrir, informe a nova próxima ação e a data."})
    agora = timezone.now()
    opp.etapa = etapa
    opp.etapa_desde = agora
    opp.probabilidade = None  # volta a seguir a etapa
    if proxima_acao is not None:
        opp.proxima_acao = proxima_acao
    if proxima_acao_data is not None:
        opp.proxima_acao_data = proxima_acao_data

    if etapa.tipo == TipoEtapa.GANHA:
        if valor_final is not None:
            opp.valor_final = valor_final
        opp.ganha_em = agora
        opp.perdida_em = None
        opp.motivo_perda = ""
        if confirmacao in ConfirmacaoFechamento.values:
            opp.confirmacao_fechamento, opp.confirmacao_referencia, opp.confirmada_em = confirmacao, confirmacao_ref.strip()[:120], agora
        if opp.valor_final is not None:
            taxa = taxa_para(opp.moeda, None, opp.carteira)  # fixa da representada → cotação → taxa geral
            opp.taxa_euro_no_fechamento = taxa if opp.moeda == Moeda.EUR else None
            opp.valor_brl_no_fechamento = (
                (opp.valor_final * taxa).quantize(Decimal("0.01")) if opp.moeda == Moeda.EUR else opp.valor_final
            )
    elif etapa.tipo == TipoEtapa.PERDIDA:
        opp.motivo_perda = motivo_perda or opp.motivo_perda
        opp.detalhe_perda = detalhe_perda or opp.detalhe_perda
        opp.perdida_em = agora
        opp.ganha_em = None
    else:
        opp.ganha_em = None
        opp.perdida_em = None
        opp.motivo_perda = ""
        opp.descartada_pre_vendas = False
        opp.valor_final = None
        opp.valor_brl_no_fechamento = None
        opp.taxa_euro_no_fechamento = None
        opp.confirmacao_fechamento, opp.confirmacao_referencia, opp.confirmada_em = "", "", None

    opp.full_clean()
    opp.save()
    comissoes.apurar(opp)
    fluxo.apos_mudar_etapa(opp, etapa, autor)
    AtividadeComercial.objects.create(
        tipo=TipoAtividade.MUDANCA_ETAPA,
        titulo=f"Etapa: {anterior} → {etapa}",
        status=StatusAtividade.CONCLUIDA,
        data_hora=agora,
        concluida_em=agora,
        empresa_id=opp.empresa_id,
        contato_id=opp.contato_principal_id,
        oportunidade=opp,
        vendedor=opp.responsavel,
        criado_por=autor,
        origem_registro=OrigemRegistro.SISTEMA,
    )
    return opp


# ------------------------------------------------------------------ atividades


@transaction.atomic
def registrar_atividade(
    *,
    vendedor,
    tipo: str,
    autor=None,
    oportunidade: Oportunidade | None = None,
    empresa=None,
    contato=None,
    status: str = StatusAtividade.CONCLUIDA,
    resultado: str = "",
    material_enviado: bool = False,
    data_hora: datetime | None = None,
    data_prevista: date | None = None,
    prioridade: str = "normal",
    duracao_min: int | None = None,
    anotacao: str = "",
    titulo: str = "",
    proxima_acao: str = "",
    proxima_acao_data: date | None = None,
    data_reuniao: datetime | None = None,
    origem_registro: str = OrigemRegistro.MANUAL,
    id_externo: str | None = None,
) -> AtividadeComercial:
    """Registra uma atividade e aplica as regras:

    - em oportunidade aberta, atividade concluída exige próximo passo com data (regra 1);
    - atualiza próxima ação e último contato da oportunidade;
    - ligação com "agendou reunião" cria a reunião a fazer na data informada;
    - `id_externo` (Outlook) nunca duplica (regra 9): devolve a existente.
    """
    if id_externo:
        existente = AtividadeComercial.objects.filter(id_externo=id_externo).first()
        if existente:
            return existente

    if oportunidade is not None:
        empresa = empresa or oportunidade.empresa
        contato = contato or oportunidade.contato_principal

    agora = timezone.now()
    concluida = status == StatusAtividade.CONCLUIDA
    erros = {}
    if oportunidade is not None and oportunidade.aberta and concluida and tipo in TIPOS_CONTATO:
        if not (proxima_acao or "").strip():
            erros["proxima_acao"] = "Informe o próximo passo."
        if not proxima_acao_data:
            erros["proxima_acao_data"] = "Informe a data do próximo passo."
    if tipo == TipoAtividade.LIGACAO and resultado == ResultadoAtividade.AGENDOU_REUNIAO and not data_reuniao:
        erros["data_reuniao"] = "Informe a data da reunião agendada."
    if erros:
        raise ValidationError(erros)

    atividade = AtividadeComercial(
        tipo=tipo,
        titulo=titulo,
        status=status,
        prioridade=prioridade,
        resultado=resultado,
        material_enviado=material_enviado,
        data_hora=(data_hora or agora) if concluida else None,
        concluida_em=agora if concluida else None,
        data_prevista=data_prevista,
        duracao_min=duracao_min,
        empresa=empresa,
        contato=contato,
        oportunidade=oportunidade,
        vendedor=vendedor,
        criado_por=autor,
        anotacao=anotacao,
        origem_registro=origem_registro,
        id_externo=id_externo,
    )
    atividade.full_clean()
    atividade.save()

    if tipo == TipoAtividade.LIGACAO and resultado == ResultadoAtividade.AGENDOU_REUNIAO:
        local = timezone.localtime(data_reuniao)
        AtividadeComercial.objects.create(
            tipo=TipoAtividade.REUNIAO,
            titulo="Reunião agendada na ligação",
            status=StatusAtividade.A_FAZER,
            resultado=ResultadoAtividade.AGENDADA,
            data_prevista=local.date(),
            hora_prevista=local.time().replace(second=0, microsecond=0),
            empresa=empresa,
            contato=contato,
            oportunidade=oportunidade,
            vendedor=vendedor,
            criado_por=autor,
            origem_registro=OrigemRegistro.SISTEMA,
            atividade_origem=atividade,
        )

    if oportunidade is not None:
        campos = []
        if concluida and tipo in TIPOS_CONTATO:
            oportunidade.ultimo_contato = atividade.data_hora
            campos.append("ultimo_contato")
        if (proxima_acao or "").strip() and proxima_acao_data:
            oportunidade.proxima_acao = proxima_acao.strip()[:200]
            oportunidade.proxima_acao_data = proxima_acao_data
            oportunidade.revisar_migracao = False
            campos += ["proxima_acao", "proxima_acao_data", "revisar_migracao"]
        if campos:
            oportunidade.save(update_fields=campos + ["atualizada_em", "ano_referencia"])
    return atividade
