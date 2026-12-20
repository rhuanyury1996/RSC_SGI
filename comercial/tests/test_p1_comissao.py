from decimal import Decimal

from django.urls import reverse

from comercial.models import Comissao, FaixaComissao, StatusComissao
from comercial.services import comissoes as svc_com
from comercial.services import oportunidades as svc

from .test_fase1 import Base


class ComissaoTests(Base):
    def setUp(self):
        super().setUp()
        rep = self.carteira.representada
        rep.comissao_percentual = Decimal("5")
        rep.save()

    def _ganhar(self, valor="10000", **kw):
        o = self.opp(resp=self.vend)
        svc.mover_etapa(o, self.etapa["Ganha"], autor=self.vend, valor_final=Decimal(valor), **kw)
        o.refresh_from_db()
        return o

    def test_sem_confirmacao_nao_ha_comissao(self):
        o = self._ganhar()
        self.assertFalse(Comissao.objects.filter(oportunidade=o).exists())

    def test_ganhar_com_confirmacao_gera_comissao_do_vendedor(self):
        o = self._ganhar(confirmacao="pedido_compra", confirmacao_ref="PC-77")
        c = o.comissao
        self.assertEqual((c.base_brl, c.percentual, c.valor_brl, c.status), (Decimal("10000.00"), Decimal("5.00"), Decimal("500.00"), "acumulada"))
        self.assertEqual((c.vendedor, c.representada), (self.vend, self.carteira.representada))

    def test_confirmar_depois_gera_a_comissao(self):
        o = self._ganhar()
        svc_com.confirmar_fechamento(o, "contrato", "CT-1")
        self.assertEqual(Comissao.objects.get(oportunidade=o).valor_brl, Decimal("500.00"))

    def test_faixa_por_valor_e_por_produto_tem_prioridade(self):
        rep = self.carteira.representada
        FaixaComissao.objects.create(representada=rep, a_partir_de_brl=Decimal("5000"), percentual=Decimal("7"))
        FaixaComissao.objects.create(representada=rep, a_partir_de_brl=Decimal("0"), percentual=Decimal("3"))
        self.assertEqual(svc_com.percentual_para(rep, None, Decimal("9000")), Decimal("7"))
        self.assertEqual(svc_com.percentual_para(rep, None, Decimal("1000")), Decimal("3"))

    def test_reabrir_cancela_a_comissao_nao_paga_mas_paga_fica(self):
        o = self._ganhar(confirmacao="email_formal")
        svc.mover_etapa(o, self.etapa["Prospecção"], autor=self.vend, proxima_acao="Retomar", proxima_acao_data=o.previsao_fechamento)
        self.assertFalse(Comissao.objects.filter(oportunidade=o).exists())
        o2 = self._ganhar(confirmacao="contrato")
        svc_com.marcar_paga(o2.comissao, autor=self.gestor)
        self.assertEqual(Comissao.objects.get(oportunidade=o2).status, StatusComissao.PAGA)
        self.assertIsNotNone(svc_com.apurar(o2))  # não recalcula o que foi pago

    def test_tela_vendedor_ve_so_as_suas_e_so_gestor_paga(self):
        o = self._ganhar(confirmacao="pedido_compra")
        outra = self.opp(resp=self.outro)
        svc.mover_etapa(outra, self.etapa["Ganha"], autor=self.outro, valor_final=Decimal("2000"), confirmacao="contrato")
        url = reverse("central_comissoes")
        self.client.force_login(self.vend_u)
        r = self.client.get(url, {"ano": o.ano_referencia})
        self.assertEqual(len(r.context["lista"]), 1)
        self.assertEqual(self.client.post(url, {"comissao": o.comissao.pk}).status_code, 404)
        self.client.force_login(self.gestor_u)
        self.assertEqual(len(self.client.get(url, {"ano": o.ano_referencia}).context["lista"]), 2)
        self.client.post(url, {"comissao": o.comissao.pk, "paga_em": "2026-12-20"})
        o.comissao.refresh_from_db()
        self.assertEqual(o.comissao.status, "paga")

    def test_endpoint_de_confirmacao_exige_dono_ou_gestor(self):
        o = self._ganhar()
        u = reverse("central_oportunidade_confirmar", args=[o.pk])
        self.client.force_login(self.outro_u)
        self.assertNotEqual(self.client.post(u, {"confirmacao": "contrato"}).status_code, 200)
        self.client.force_login(self.vend_u)
        self.assertTrue(self.client.post(u, {"confirmacao": "contrato", "confirmacao_ref": "X"}).json()["ok"])
        self.assertTrue(Comissao.objects.filter(oportunidade=o).exists())


class CascataEPainelTests(Base):
    def test_cascata_mostra_meta_real_projecao_e_a_parte_de_cada_vendedor(self):
        from datetime import date

        from comercial.models import DesdobramentoMeta, Meta
        from comercial.services import kpis, painel

        ano = date.today().year
        m = Meta.objects.create(ano=ano, carteira=self.carteira, valor=Decimal("100000"))
        DesdobramentoMeta.objects.create(meta=m, vendedor=self.vend, percentual=Decimal("60"))
        DesdobramentoMeta.objects.create(meta=m, vendedor=self.outro, percentual=Decimal("40"))
        o = self.opp(resp=self.vend)
        svc.mover_etapa(o, self.etapa["Ganha"], autor=self.vend, valor_final=Decimal("30000"))
        c = kpis.cascata(ano, [self.vend, self.outro], date(ano, 7, 2))
        rep = c["representadas"][0]
        self.assertEqual((rep["meta"], rep["real"]), (Decimal("100000"), Decimal("30000.00")))
        self.assertEqual([(v["nome"], v["meta"]) for v in rep["vendedores"]], [(self.vend.nome_completo, Decimal("60000")), (self.outro.nome_completo, Decimal("40000"))])
        self.assertGreater(rep["proj"], rep["real"])  # meio do ano: a projeção dobra o realizado
        # o vendedor só vê a parte dele, sem a divisão por colegas
        meu = kpis.cascata(ano, [], date(ano, 7, 2), vendedor=self.vend)
        self.assertEqual((meu["representadas"][0]["meta"], meu["representadas"][0]["vendedores"]), (Decimal("60000"), []))
        # painel novo roda
        self.assertEqual(painel.pipeline_por_cliente(None, Decimal("6.32")), [])
        self.assertEqual(painel.pos_venda(None, ano)["sem_confirmacao"], 1)
        painel.atividade_por_oportunidade(None, date(ano, 1, 1), date(ano, 12, 31))
