"""Automação do pós-fechamento: prefixos P/F nas propostas, OS ao ganhar e rotina de entrega concluída."""
from __future__ import annotations

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from ..models import (
    AtividadeComercial, AvisoFaturamento, OrdemServico, OrigemRegistro, StatusAtividade, StatusOS, TipoAtividade,
    TipoEtapa,
)

PREFIXOS = ("F - ", "P - ")


def _prefixar(opp, prefixo: str) -> None:
    for p in opp.propostas.all():
        base = p.titulo[4:] if p.titulo.startswith(PREFIXOS) else p.titulo
        novo = prefixo + base if prefixo else base
        if novo != p.titulo:
            p.titulo = novo
            p.save(update_fields=["titulo"])


def apos_mudar_etapa(opp, etapa, autor=None) -> None:
    """Ganha: prefixo "F -" e OS aberta. Perdida: "P -". Reaberta: tira o prefixo."""
    if etapa.tipo == TipoEtapa.GANHA:
        _prefixar(opp, "F - ")
        OrdemServico.objects.get_or_create(oportunidade=opp, defaults={
            "numero": f"OS-{timezone.localdate().year}-{opp.pk:05d}",
            "descricao": f"{opp.empresa.nome} · {opp.produto.nome if opp.produto_id else opp.carteira.nome}"[:300]})
    elif etapa.tipo == TipoEtapa.PERDIDA:
        _prefixar(opp, "P - ")
    else:
        _prefixar(opp, "")


@transaction.atomic
def concluir_entrega(os: OrdemServico, autor=None) -> OrdemServico:
    """Libera o faturamento e cria as tarefas do vendedor: pesquisa de satisfação, certificado e novo negócio."""
    if os.status == StatusOS.CONCLUIDA:
        raise ValidationError({"os": "Esta entrega já foi concluída."})
    agora, hoje, opp = timezone.now(), timezone.localdate(), os.oportunidade
    os.status, os.concluida_em = StatusOS.CONCLUIDA, agora
    os.save()
    AvisoFaturamento.objects.get_or_create(oportunidade=opp)
    for tipo, titulo, dias in (
        (TipoAtividade.PESQUISA, "Enviar a pesquisa de satisfação", 3),
        (TipoAtividade.TAREFA, "Providenciar o certificado de conclusão técnica", 7),
        (TipoAtividade.FOLLOW_UP, "Prospectar adicional ou novo negócio neste cliente", 30),
    ):
        AtividadeComercial.objects.create(
            tipo=tipo, titulo=titulo, status=StatusAtividade.A_FAZER, data_prevista=hoje + timedelta(days=dias),
            empresa_id=opp.empresa_id, contato_id=opp.contato_principal_id, oportunidade=opp, vendedor=opp.responsavel,
            criado_por=autor, origem_registro=OrigemRegistro.SISTEMA)
    return os
