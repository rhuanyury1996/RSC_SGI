from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from comercial.models import Temperatura
from comercial.services import oportunidades as svc

from .test_fase1 import Base


class TemperaturaTests(Base):
    def _contato_ha(self, o, dias):
        o.ultimo_contato = timezone.now() - timedelta(days=dias)
        o.save()
        return o

    def test_atraso_depende_da_faixa_de_temperatura(self):
        quente = self._contato_ha(self.opp(), 9)
        quente.temperatura = Temperatura.QUENTE  # prazo 7 dias
        quente.save()
        self.assertEqual(svc.dias_de_atraso_followup(quente), 2)
        quente.temperatura = Temperatura.MORNO  # prazo 20 dias: mesmo contato está em dia
        quente.save()
        self.assertEqual(svc.dias_de_atraso_followup(quente), 0)

    def test_oportunidade_fechada_nao_gera_alerta(self):
        g = self._contato_ha(self.opp(etapa="Ganha"), 90)
        self.assertEqual(svc.dias_de_atraso_followup(g), 0)

    def test_quadro_mostra_alerta_e_vendedor_muda_temperatura(self):
        o = self._contato_ha(self.opp(resp=self.vend), 10)
        o.temperatura = Temperatura.QUENTE
        o.save()
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_carteira"))
        self.assertContains(r, "Follow-up atrasado há 3 dias")
        j = self.client.post(reverse("central_oportunidade_temperatura", args=[o.pk]), {"temperatura": "muito_frio"}).json()
        self.assertTrue(j["ok"])
        o.refresh_from_db()
        self.assertEqual(o.temperatura, "muito_frio")
        self.assertNotContains(self.client.get(reverse("central_carteira")), "Follow-up atrasado")

    def test_temperatura_invalida_e_de_outro_vendedor_sao_recusadas(self):
        o = self.opp(resp=self.vend)
        self.client.force_login(self.vend_u)
        self.assertFalse(self.client.post(reverse("central_oportunidade_temperatura", args=[o.pk]), {"temperatura": "fervendo"}).json()["ok"])
        self.client.force_login(self.outro_u)
        self.assertNotEqual(self.client.post(reverse("central_oportunidade_temperatura", args=[o.pk]), {"temperatura": "frio"}).status_code, 200)
