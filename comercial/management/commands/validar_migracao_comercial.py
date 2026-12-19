from django.core.management.base import BaseCommand
from django.db.models import Count, Sum

from comercial.models import Oportunidade
from crm.models import Oportunidade as Cartao


class Command(BaseCommand):
    help = "Confere a conversão dos cartões antigos: totais por etapa e cartões que ficaram de fora."

    def handle(self, *args, **opts):
        elegiveis = Cartao.objects.filter(funil__tipo__in=("pre_vendas", "negociacoes"))
        convertidos = Oportunidade.objects.filter(legado_card__isnull=False)
        self.stdout.write(f"cartões pré-vendas/negociações: {elegiveis.count()} · convertidos: {convertidos.count()}")
        fora = elegiveis.exclude(oportunidade_central__isnull=False)
        for c in fora:
            self.stdout.write(self.style.WARNING(f"fora: cartão {c.pk} · {c.titulo} (funil sem carteira correspondente?)"))
        self.stdout.write(f"pós-venda ignorados (viram Entrega na Fase 6): {Cartao.objects.filter(funil__tipo='pos_vendas').count()}")
        for linha in convertidos.values("etapa__nome").annotate(q=Count("pk"), v=Sum("valor")).order_by("etapa__ordem"):
            self.stdout.write(f"  {linha['etapa__nome']}: {linha['q']} · valor {linha['v']}")
        self.stdout.write(f"a revisar: {convertidos.filter(revisar_migracao=True).count()}")
