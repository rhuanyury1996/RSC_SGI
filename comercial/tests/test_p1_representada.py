from decimal import Decimal

from django.urls import reverse

from comercial.models import (Carteira, FaixaComissao, Moeda, Representada, TaxaCambio, VinculoVendedor)
from comercial.services import oportunidades as svc
from comercial.services import propostas as propostas_svc
from comercial.services.cambio import taxa_para

from .test_fase1 import Base


class RepresentadaTests(Base):
    def test_toda_carteira_tem_representada_e_a_migracao_cobriu_as_existentes(self):
        self.assertEqual(Carteira.objects.count(), Representada.objects.count())
        nova = Carteira.objects.create(nome="Nova Rep", slug="nova-rep", moeda_padrao="EUR")
        self.assertEqual(nova.representada.moeda_venda, "EUR")

    def test_taxa_para_segue_a_ordem_fixa_cotacao_geral(self):
        rep = self.gexcon.representada
        self.assertEqual(taxa_para("BRL"), Decimal("1"))
        self.assertEqual(taxa_para("EUR", None, self.gexcon), Decimal("6.32"))  # taxa geral do sistema
        TaxaCambio.objects.create(moeda="EUR", taxa=Decimal("6.50"), vigencia="2020-01-01")
        self.assertEqual(taxa_para("EUR", None, self.gexcon), Decimal("6.50"))  # cotação
        rep.taxa_fixa = Decimal("7.00")
        rep.save()
        self.gexcon.refresh_from_db()
        self.assertEqual(taxa_para("EUR", None, self.gexcon), Decimal("7.00"))  # fixa da representada

    def test_venda_e_proposta_gravam_a_taxa_usada(self):
        rep = self.gexcon.representada
        rep.taxa_fixa = Decimal("6.80")
        rep.save()
        o = self.opp(carteira=self.gexcon, moeda="EUR", valor=Decimal("1000"), resp=self.vend)
        p = propostas_svc.abrir(o, tipo="RV", autor=self.vend)
        self.assertEqual((p.moeda, p.taxa_cambio), ("EUR", Decimal("6.8000")))
        o.refresh_from_db()
        svc.mover_etapa(o, self.etapa["Ganha"], autor=self.vend, valor_final=Decimal("1000"))
        o.refresh_from_db()
        self.assertEqual(o.taxa_euro_no_fechamento, Decimal("6.8000"))
        self.assertEqual(o.valor_brl_no_fechamento, Decimal("6800.00"))

    def test_tela_so_do_gestor_e_salva_com_validacao(self):
        rep = self.gexcon.representada
        url = reverse("central_representadas")
        self.client.force_login(self.vend_u)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.gestor_u)
        self.assertContains(self.client.get(url), "Gexcon")
        base = {"acao": "salvar", "representada": rep.pk, "moeda_venda": "EUR", "regra_cambio": "fixa", "comissao_percentual": "5,5",
                "taxa_fixa": "6,40", "contrato_fim": "2027-06-30", "alerta_renovacao_dias": "90", "segmento": "Segurança de processos"}
        self.client.post(url, base)
        rep.refresh_from_db()
        self.assertEqual((rep.comissao_percentual, rep.taxa_fixa, str(rep.contrato_fim)), (Decimal("5.50"), Decimal("6.4000"), "2027-06-30"))
        self.client.post(url, {**base, "comissao_percentual": "150"})  # inválida: não grava
        rep.refresh_from_db()
        self.assertEqual(rep.comissao_percentual, Decimal("5.50"))

    def test_vinculo_faixa_e_cotacao(self):
        rep = self.gexcon.representada
        url = reverse("central_representadas")
        self.client.force_login(self.gestor_u)
        self.client.post(url, {"acao": "vinculo_add", "representada": rep.pk, "vendedor": self.vend.pk})
        v = VinculoVendedor.objects.get(vendedor=self.vend, carteira=self.gexcon, fim__isnull=True)
        self.client.post(url, {"acao": "vinculo_fim", "vinculo": v.pk})
        v.refresh_from_db()
        self.assertIsNotNone(v.fim)
        self.client.post(url, {"acao": "faixa_add", "representada": rep.pk, "a_partir_de_brl": "100.000,00", "percentual": "7"})
        self.assertEqual(FaixaComissao.objects.get().a_partir_de_brl, Decimal("100000.00"))
        self.client.post(url, {"acao": "taxa", "moeda": "EUR", "taxa": "6,41", "origem": "PTAX"})
        self.assertEqual(TaxaCambio.objects.get(moeda=Moeda.EUR).taxa, Decimal("6.4100"))
