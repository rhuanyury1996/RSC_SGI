from datetime import timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from comercial.models import ParametroComercial
from comercial.services import oportunidades as svc
from comercial.services import painel
from comercial.tests.test_fase1 import Base


class PainelTests(Base):
    """Dados fixos e contas feitas à mão: os números do painel precisam bater."""

    def setUp(self):
        self.hoje = timezone.localdate()
        ParametroComercial.atual()  # taxa do euro padrão: 6,32
        # A: DPR, R$ 1.000, Prospecção (5%) → ponderado 50; ação vencida há 10 dias
        self.a = self.opp(resp=self.vend, valor=Decimal("1000"), proxima_acao_data=self.hoje - timedelta(days=10))
        # B: Gexcon, € 100 = R$ 632, Reunião agendada (15%) → ponderado 94,80
        self.b = self.opp("Reunião agendada", resp=self.outro, carteira=self.gexcon, valor=Decimal("100"), moeda="EUR")
        for tipo_res in ("atendeu", "nao_atendeu"):
            svc.registrar_atividade(vendedor=self.vend, tipo="ligacao", oportunidade=self.a, resultado=tipo_res,
                                    proxima_acao="Ligar", proxima_acao_data=self.hoje)

    def test_indicadores_batem_com_a_conta(self):
        i = painel.indicadores(None, self.hoje)
        self.assertEqual((i["aberto"], i["ponderado"], i["qtd"]), (Decimal("1632.00"), Decimal("144.80"), 2))
        so_ele = painel.indicadores(self.vend, self.hoje)
        self.assertEqual((so_ele["aberto"], so_ele["ponderado"]), (Decimal("1000.00"), Decimal("50.00")))

    def test_cobertura_usa_meta_restante_e_alerta_abaixo_de_3(self):
        i = painel.indicadores(None, self.hoje)
        # sem meta cadastrada para o ano corrente nos testes: restante 0 → sem cobertura
        self.assertIsNone(i["cobertura"])
        from comercial.models import Meta
        Meta.objects.create(ano=self.hoje.year, rotulo="T", carteira=self.carteira, valor=Decimal("1000"))
        i = painel.indicadores(None, self.hoje)
        self.assertEqual(i["cobertura"], Decimal("144.80") / Decimal("1000"))
        self.assertTrue(i["cobertura_alerta"])
        self.assertEqual(i["meta_mes"], (Decimal("1000") / 12).quantize(Decimal("0.01")))

    def test_criticas_ordenadas_por_risco(self):
        self.b.ultimo_contato = timezone.now() - timedelta(days=20)
        self.b.proxima_acao_data = self.hoje - timedelta(days=3)
        self.b.save()
        c = painel.criticas(None, self.hoje)
        self.assertEqual((c[0]["opp"], c[0]["vencida"], c[0]["sem_contato"], c[0]["risco"]), (self.b, 3, 20, 23))
        self.assertEqual(c[1]["risco"], 0)  # A foi contatada hoje e a ação foi renovada
        self.assertEqual(len(painel.criticas(None, self.hoje, 1)), 1)

    def test_funil_conta_etapas_e_taxas(self):
        f = {e["nome"]: e for e in painel.funil(None, self.hoje.replace(day=1), self.hoje)}
        self.assertEqual((f["Ligações"]["qtd"], f["Conversas"]["qtd"]), (2, 1))
        self.assertEqual(f["Conversas"]["taxa"], Decimal(50))
        self.assertEqual(f["Ganhas"]["qtd"], 0)

    def test_ganhos_e_perdas_com_motivo(self):
        svc.mover_etapa(self.a, self.etapa["Ganha"], valor_final=Decimal("500"))
        svc.mover_etapa(self.b, self.etapa["Perdida"], motivo_perda="preco")
        g = painel.ganhos_e_perdas(None, self.hoje.replace(day=1), self.hoje, Decimal("6.32"))
        self.assertEqual((g["ganhas"], g["valor_ganho"], g["perdidas"], g["taxa_ganho"]), (1, Decimal("500.00"), 1, Decimal(50)))
        self.assertEqual([n for _, n in g["motivos"]], [1])

    def test_mapa_ignora_mudanca_de_etapa_e_pipeline_por_uf(self):
        svc.mover_etapa(self.b, self.etapa["Proposta solicitada"])  # gera atividade de sistema
        m = painel.mapa_por_uf(None, self.hoje.replace(day=1), self.hoje, Decimal("6.32"))
        self.assertEqual(m["PR"]["atividades"], 2)  # só as 2 ligações
        self.assertEqual((m["PR"]["oportunidades"], m["PR"]["pipeline"]), (2, Decimal("1632.00")))

    def test_produto_x_vendedor_e_origem(self):
        p = painel.produto_x_vendedor(Decimal("6.32"), ponderado=False)
        self.assertEqual(sum(p["totais"].values()), Decimal("1632.00"))
        o = painel.por_origem(None, self.hoje.replace(day=1), self.hoje, Decimal("6.32"))
        self.assertEqual(sum(r["leads"] for r in o), 2)


class TelaGestorTests(Base):
    def test_so_gestor_acessa(self):
        for u in (self.vend_u, self.fora_u):
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse("central_gestor")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("central_gestor")).status_code, 302)

    def test_gestor_ve_o_painel_com_filtros_e_mapa(self):
        self.opp(resp=self.vend)
        self.client.force_login(self.gestor_u)
        r = self.client.get(reverse("central_gestor"), {"vendedor": self.vend.pk, "uf": "PR", "metrica": "pipeline", "de": "x"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["grade"]), 27)
        self.assertEqual(r.context["regiao"]["uf"], "PR")
        self.assertContains(r, "Por que PR?")
        self.assertEqual(self.client.get(reverse("central_gestor"), {"vendedor": "999", "uf": "ZZ", "todas": "1", "pond": "1"}).status_code, 200)


class MenuTests(Base):
    def test_item_da_central_so_para_quem_tem_acesso(self):
        self.client.force_login(self.vend_u)
        self.assertContains(self.client.get("/"), 'title="Central Comercial"')
        self.client.force_login(self.fora_u)
        self.assertNotContains(self.client.get("/"), 'title="Central Comercial"')
