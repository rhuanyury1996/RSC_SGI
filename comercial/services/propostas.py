"""Abrir proposta: numeração `AA.MM.DD` + tipo + `-` + sequencial do ano (PLANO §2.3)."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    ContadorProposta, EtapaFunil, ParametroComercial, Proposta, StatusProposta, TipoEtapa, TipoProposta,
)
from . import oportunidades as svc
from .cambio import taxa_para

TRANSICOES = {
    StatusProposta.ELABORACAO: {"emitida", "cancelada"},
    StatusProposta.EMITIDA: {"aprovacao", "enviada", "cancelada"},
    StatusProposta.APROVACAO: {"enviada", "emitida", "cancelada"},
    StatusProposta.ENVIADA: {"aceita", "recusada", "cancelada"},
}
LIMITE_ANEXO = 10 * 1024 * 1024
EXTENSOES = (".pdf", ".doc", ".docx", ".xls", ".xlsx")


def tipo_sugerido(opp) -> str:
    return (opp.produto.tipo_proposta_padrao if opp.produto_id else "") or TipoProposta.ST


def _titulo(codigo: str, opp, servico: str, revisao: int = 0) -> str:
    e = opp.empresa
    local = "-".join(x for x in (e.cidade, e.estado) if x)
    partes = [codigo, f"{e.nome_curto or e.nome}" + (f" ({local})" if local else "")]
    if servico:
        partes.append(servico)
    return " - ".join(partes) + (f" - Rev. {revisao:02d}" if revisao else "")


def nome_de_arquivo(titulo: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "-", titulo)


def _servico(opp, servico: str) -> str:
    return (servico or "").strip() or (opp.produto.nome if opp.produto_id else "")


def previa(opp, tipo: str, servico: str = "", hoje: date | None = None) -> str:
    """Título com o próximo número, sem reservar nada."""
    hoje = hoje or timezone.localdate()
    ultimo = ContadorProposta.objects.filter(ano=hoje.year).values_list("ultimo", flat=True).first() or 0
    return _titulo(_codigo(hoje, tipo, ultimo + 1), opp, _servico(opp, servico))


def _codigo(hoje: date, tipo: str, seq: int) -> str:
    return f"{hoje:%y.%m.%d}{tipo}-{seq:03d}"


def _avancar_para(opp, nome_etapa: str, autor):
    """Move a oportunidade para a etapa só se ela ainda está antes (nunca volta)."""
    alvo = EtapaFunil.objects.get(carteira__isnull=True, nome=nome_etapa)
    if opp.aberta and opp.etapa.ordem < alvo.ordem:
        svc.mover_etapa(opp, alvo, autor=autor)


@transaction.atomic
def abrir(opp, *, tipo: str, servico: str = "", autor=None, hoje: date | None = None) -> Proposta:
    if tipo not in TipoProposta.values:
        raise ValidationError({"tipo": "Escolha o tipo da proposta."})
    if not opp.aberta:
        raise ValidationError({"oportunidade": "Só dá para abrir proposta em oportunidade aberta."})
    hoje = hoje or timezone.localdate()
    ContadorProposta.objects.get_or_create(ano=hoje.year)
    contador = ContadorProposta.objects.select_for_update().get(ano=hoje.year)
    contador.ultimo += 1
    contador.save()
    servico = _servico(opp, servico)
    codigo = _codigo(hoje, tipo, contador.ultimo)
    proposta = Proposta.objects.create(
        oportunidade=opp, codigo=codigo, tipo_proposta=tipo, ano=hoje.year, sequencial_ano=contador.ultimo,
        servico=servico, titulo=_titulo(codigo, opp, servico), emitida_por=autor,
        moeda=opp.moeda, taxa_cambio=None if opp.moeda == "BRL" else taxa_para(opp.moeda, hoje, opp.carteira),
    )
    _avancar_para(opp, "Proposta solicitada", autor)
    return proposta


@transaction.atomic
def mudar_status(proposta: Proposta, novo: str, *, autor=None, valor_final: Decimal | None = None,
                 motivo_perda: str = "", detalhe_perda: str = "", gestor: bool = True) -> Proposta:
    if novo not in TRANSICOES.get(proposta.status, ()):
        raise ValidationError({"status": f"De \"{proposta.get_status_display()}\" não dá para ir a esse status."})
    if novo == StatusProposta.ENVIADA and not gestor and ParametroComercial.atual().exige_aprovacao_proposta:
        raise ValidationError({"status": "A proposta só sai com a aprovação do gestor: peça a aprovação primeiro."})
    if novo == StatusProposta.ENVIADA and proposta.status == StatusProposta.APROVACAO and not gestor:
        raise ValidationError({"status": "Só o gestor aprova o envio."})
    if novo == StatusProposta.EMITIDA and proposta.status == StatusProposta.APROVACAO and not gestor:
        raise ValidationError({"status": "Só o gestor devolve a proposta."})
    if novo == StatusProposta.ENVIADA and gestor:
        proposta.aprovada_por, proposta.aprovada_em = autor, timezone.now()
        proposta.save(update_fields=["aprovada_por", "aprovada_em"])
    opp = proposta.oportunidade
    opp.refresh_from_db()  # uma tentativa recusada antes pode ter deixado a instância alterada só em memória
    if novo == StatusProposta.ENVIADA:
        _avancar_para(opp, "Proposta enviada", autor)
    elif novo == StatusProposta.ACEITA:
        if opp.aberta:
            svc.mover_etapa(opp, EtapaFunil.objects.get(carteira__isnull=True, tipo=TipoEtapa.GANHA), autor=autor, valor_final=valor_final)
    elif novo == StatusProposta.RECUSADA:
        if opp.aberta:
            svc.mover_etapa(opp, EtapaFunil.objects.get(carteira__isnull=True, tipo=TipoEtapa.PERDIDA), autor=autor,
                            motivo_perda=motivo_perda, detalhe_perda=detalhe_perda)
    proposta.status = novo
    proposta.save(update_fields=["status"])
    return proposta


def anexar(proposta: Proposta, arquivo) -> Proposta:
    nome = arquivo.name.rsplit("/", 1)[-1]
    if not nome.lower().endswith(EXTENSOES):
        raise ValidationError({"arquivo": "Envie um arquivo PDF, Word ou Excel."})
    if arquivo.size > LIMITE_ANEXO:
        raise ValidationError({"arquivo": "O arquivo passa de 10 MB."})
    proposta.arquivo, proposta.nome_arquivo = arquivo.read(), nome_de_arquivo(nome)
    proposta.save(update_fields=["arquivo", "nome_arquivo"])
    return proposta
