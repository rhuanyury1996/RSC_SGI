from django.core.management.base import BaseCommand

from comercial.models import Oportunidade
from orcamentos.models import Orcamento, OrcamentoRaven


class Command(BaseCommand):
    help = "Lista o que precisa de revisão humana: oportunidades migradas e orçamentos sem oportunidade."

    def handle(self, *args, **opts):
        self.stdout.write("== Oportunidades migradas a revisar ==")
        for o in Oportunidade.objects.filter(revisar_migracao=True).select_related("empresa", "carteira"):
            self.stdout.write(f"{o.pk} · {o.empresa.nome} · {o.carteira.nome} · etapa antiga: {o.etapa_legado_nome}")
        self.stdout.write("== Orçamentos sem oportunidade (fora os de teste) ==")
        for rotulo, modelo in (("GEXCON", Orcamento), ("RAVEN", OrcamentoRaven)):
            for orc in modelo.objects.filter(oportunidade__isnull=True, dado_teste=False).select_related("empresa"):
                self.stdout.write(f"{rotulo} {orc.numero} · {orc.empresa.nome if orc.empresa else '—'}")
