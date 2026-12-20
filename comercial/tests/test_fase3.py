from datetime import date, timedelta
from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from comercial.models import DesdobramentoMeta, Meta, Produto
from comercial.services import kpis
from comercial.services import oportunidades as svc
from comercial.tests.test_fase1 import Base


class CalculoTests(Base):
    def test_total_2027_confere(self):
        r = kpis.metas_anuais(2027, hoje=date(2026, 12, 19))
        self.assertEqual(len(r["linhas"]), 9)
        self.assertEqual(r["total_meta"], Decimal("2362890.00"))
        self.assertEqual(r["cor"], "neutro")  # ano ainda não começou

    def test_dias_uteis_descontam_feriado(self):
        # semana de Tiradentes (qua 21/04/2027): 4 dias úteis
        self.assertEqual(kpis.dias_uteis(date(2027, 4, 19), date(2027, 4, 23)), 4)
        self.assertEqual(kpis.dias_uteis(date(2027, 4, 24), date(2027, 4, 25)), 0)

    def test_ritmo_semana_mes_ano(self):
        self.assertEqual(kpis.ritmo("semana", date(2026, 12, 16)), Decimal(3) / 5)  # quarta
        self.assertEqual(kpis.ritmo("semana", date(2026, 12, 20)), Decimal(1))  # domingo
        self.assertEqual(kpis.ritmo("ano", date(2027, 12, 31), 2027), Decimal(1))
        self.assertEqual(kpis.ritmo("ano", date(2026, 12, 31), 2027), Decimal(0))

    def test_cores_pelo_ritmo(self):
        e = Decimal("0.5")
        self.assertEqual([kpis.cor(5, 10, e), kpis.cor(4, 10, e), kpis.cor(3, 10, e)], ["verde", "amarelo", "vermelho"])
        self.assertEqual(kpis.cor(None, 10, e), "neutro")
        self.assertEqual(kpis.cor(15, 20, e, menor_melhor=True), "verde")  # no-show abaixo do máximo
        self.assertEqual(kpis.cor(30, 20, e, menor_melhor=True), "vermelho")

    def test_placar_conta_ligacao_material_e_reuniao_sem_duplicar(self):
        o = self.opp(resp=self.vend)
        agora = timezone.now()
        hoje = timezone.localdate()
        svc.registrar_atividade(vendedor=self.vend, tipo="ligacao", oportunidade=o, resultado="agendou_reuniao",
                                material_enviado=True, proxima_acao="Reunião", proxima_acao_data=hoje,
                                data_reuniao=agora + timedelta(days=2))
        svc.registrar_atividade(vendedor=self.vend, tipo="ligacao", oportunidade=o, resultado="atendeu",
                                proxima_acao="Ligar", proxima_acao_data=hoje)
        p = {c["nome"]: c for c in kpis.placar_semana(self.vend, hoje)}
        self.assertEqual(p["Ligações"]["realizado"], 2)
        self.assertEqual(p["Materiais enviados"]["realizado"], 50)
        self.assertEqual(p["Reuniões agendadas"]["realizado"], 1)  # a reunião criada pelo sistema não conta de novo
        outro = {c["nome"]: c for c in kpis.placar_semana(self.outro, hoje)}
        self.assertEqual(outro["Ligações"]["realizado"], 0)
        self.assertIsNone(outro["Materiais enviados"]["realizado"])

    def test_anual_usa_valor_final_e_a_parte_do_vendedor(self):
        ano = timezone.localdate().year
        m = Meta.objects.create(ano=ano, rotulo="DPR teste", carteira=self.carteira, valor=Decimal("100000"),
                                quantidade=2, regra="ou")
        DesdobramentoMeta.objects.create(meta=m, vendedor=self.vend, percentual=Decimal("60"))
        DesdobramentoMeta.objects.create(meta=m, vendedor=self.outro, percentual=Decimal("40"))
        o = self.opp(resp=self.vend, valor=Decimal("50000"))
        svc.mover_etapa(o, self.etapa["Ganha"], valor_final=Decimal("45000"))
        equipe = kpis.metas_anuais(ano)["linhas"][0]
        self.assertEqual((equipe["real_valor"], equipe["real_qtd"]), (Decimal("45000"), 1))
        dele = kpis.metas_anuais(ano, self.vend)["linhas"][0]
        self.assertEqual((dele["meta_valor"], dele["meta_qtd"], dele["real_valor"]), (Decimal("60000"), Decimal("1.2"), Decimal("45000")))
        self.assertFalse(dele["atingida"])  # 45 mil < 60 mil e 1 < 1,2
        svc.mover_etapa(self.opp(resp=self.vend), self.etapa["Ganha"], valor_final=Decimal("20000"))
        self.assertTrue(kpis.metas_anuais(ano, self.vend)["linhas"][0]["atingida"])  # 65 mil ≥ 60 mil
        outro = kpis.metas_anuais(ano, self.outro)["linhas"][0]
        self.assertEqual(outro["real_valor"], 0)
        self.assertFalse(outro["atingida"])


class TelasMetasTests(Base):
    def test_vendedor_ve_so_o_dele_e_gestor_ve_como(self):
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_metas"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("semana", r.context)
        self.assertEqual(self.client.get(reverse("central_metas"), {"vendedor": self.outro.pk}).context["ver_como"], None)
        self.client.force_login(self.gestor_u)
        self.assertIn("grade", self.client.get(reverse("central_metas")).context)
        r = self.client.get(reverse("central_metas"), {"vendedor": self.outro.pk})
        self.assertEqual(r.context["ver_como"], self.outro)

    def test_meu_dia_do_vendedor_tem_placar(self):
        self.client.force_login(self.vend_u)
        self.assertEqual(len(self.client.get(reverse("central_meu_dia")).context["semana"]), 5)

    def test_gestao_so_para_gestor(self):
        self.client.force_login(self.vend_u)
        self.assertEqual(self.client.get(reverse("central_gestao_metas")).status_code, 403)

    def test_gestao_exige_100_por_cento_e_registra_historico(self):
        self.client.force_login(self.gestor_u)
        m = Meta.objects.get(ano=2027, rotulo="BlendDyn")
        url = reverse("central_gestao_metas")
        base = {"acao": "anuais", "ano": 2027, "mes": "2027-01"}
        for meta in Meta.objects.filter(ano=2027):
            base[f"valor_{meta.pk}"] = str(meta.valor)
            base[f"parte_{meta.pk}_{self.vend.pk}"] = "100"
            base[f"parte_{meta.pk}_{self.outro.pk}"] = "0"
        ruim = {**base, f"parte_{m.pk}_{self.vend.pk}": "70", f"parte_{m.pk}_{self.outro.pk}": "20"}
        self.assertEqual(self.client.post(url, ruim).status_code, 200)  # não redireciona: recusou
        self.assertFalse(DesdobramentoMeta.objects.filter(meta=m, vendedor=self.vend, percentual=70).exists())
        ok = {**base, f"valor_{m.pk}": "130.000,00", f"parte_{m.pk}_{self.vend.pk}": "70", f"parte_{m.pk}_{self.outro.pk}": "30"}
        self.assertEqual(self.client.post(url, ok).status_code, 302)
        m.refresh_from_db()
        self.assertEqual(m.valor, Decimal("130000.00"))
        self.assertEqual(m.history.first().valor, Decimal("130000.00"))  # o histórico guarda a mudança
        self.assertEqual(DesdobramentoMeta.objects.get(meta=m, vendedor=self.outro).percentual, 30)

    def test_meta_de_atividade_vale_a_partir_do_mes_e_nao_mexe_nos_anteriores(self):
        from comercial.models import MetaAtividade
        self.client.force_login(self.gestor_u)
        campos = {"ligacoes": 40, "materiais_pct": 85, "reunioes": 4, "followups": 10, "propostas_semana": 2,
                  "propostas_mes": 8, "noshow_max_pct": 20, "solicitacao_min_pct": 35}
        url = reverse("central_gestao_metas")
        self.client.post(url, {"acao": "atividade", "mes": "2027-01", **campos})
        self.client.post(url, {"acao": "atividade", "mes": "2027-04", **{**campos, "ligacoes": 60}})
        self.assertEqual(MetaAtividade.em(date(2027, 3, 31)).ligacoes, 40)  # antes de abril: a meta antiga
        self.assertEqual(MetaAtividade.em(date(2027, 4, 1)).ligacoes, 60)
        self.assertEqual(MetaAtividade.em(date(2027, 12, 31)).ligacoes, 60)
        self.assertEqual(MetaAtividade.em(date(2026, 6, 1)).ligacoes, 40)  # sem linha antes: vale o padrão
        ruim = self.client.post(url, {"acao": "atividade", "mes": "2027-05", **{**campos, "noshow_max_pct": 150}})
        self.assertEqual(ruim.status_code, 200)  # recusou: percentual acima de 100
        self.assertFalse(MetaAtividade.objects.filter(vigencia=date(2027, 5, 1)).exists())
