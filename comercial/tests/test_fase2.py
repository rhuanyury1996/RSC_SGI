import io
from datetime import date, timedelta

from django.urls import reverse
from openpyxl import load_workbook

from comercial.models import AtividadeComercial, Oportunidade
from comercial.tests.test_fase1 import Base
from crm.models import Contato


def post(client, nome, dados, **kw):
    return client.post(reverse(nome, kwargs=kw) if kw else reverse(nome), dados)


class AcoesTests(Base):
    def setUp(self):
        self.client.force_login(self.vend_u)

    def test_mover_para_perdida_exige_motivo_e_so_o_dono_move(self):
        o = self.opp(resp=self.vend)
        r = post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Perdida"].pk}, pk=o.pk)
        self.assertEqual(r.status_code, 400)
        self.assertIn("motivo_perda", r.json()["erros"])
        r = post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Perdida"].pk, "motivo_perda": "preco"}, pk=o.pk)
        self.assertTrue(r.json()["ok"])
        alheia = self.opp(resp=self.outro)
        r = post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Follow-up"].pk}, pk=alheia.pk)
        self.assertEqual(r.status_code, 403)
        alheia.refresh_from_db()
        self.assertEqual(alheia.etapa.nome, "Prospecção")

    def test_ganhar_aceita_valor_em_formato_brasileiro(self):
        o = self.opp(resp=self.vend)
        r = post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Ganha"].pk, "valor_final": "1.234,56"}, pk=o.pk)
        self.assertTrue(r.json()["ok"])
        o.refresh_from_db()
        self.assertEqual(str(o.valor_final), "1234.56")

    def test_reabrir_exige_proxima_acao(self):
        o = self.opp(resp=self.vend)
        post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Perdida"].pk, "motivo_perda": "preco"}, pk=o.pk)
        r = post(self.client, "central_oportunidade_etapa", {"etapa": self.etapa["Follow-up"].pk}, pk=o.pk)
        self.assertEqual(r.status_code, 400)
        r = post(self.client, "central_oportunidade_etapa", {
            "etapa": self.etapa["Follow-up"].pk, "proxima_acao": "Retomar", "proxima_acao_data": date.today().isoformat()}, pk=o.pk)
        self.assertTrue(r.json()["ok"])

    def test_registrar_ligacao_exige_proximo_passo_e_cria_reuniao(self):
        o = self.opp(resp=self.vend)
        base = {"tipo": "ligacao", "status": "concluida", "oportunidade": o.pk, "resultado": "agendou_reuniao"}
        self.assertEqual(post(self.client, "central_atividade_registrar", base).status_code, 400)
        base.update(proxima_acao="Reunião", proxima_acao_data=date.today().isoformat(), data_reuniao="2099-01-05T10:00")
        r = post(self.client, "central_atividade_registrar", base)
        self.assertTrue(r.json()["ok"], r.content)
        self.assertTrue(o.atividades.filter(tipo="reuniao", status="a_fazer").exists())

    def test_agendar_atividade_a_fazer_com_prioridade(self):
        r = post(self.client, "central_atividade_registrar", {
            "tipo": "ligacao", "status": "a_fazer", "empresa": self.empresa.pk, "titulo": "Ligar",
            "data_prevista": date.today().isoformat(), "prioridade": "alta"})
        self.assertTrue(r.json()["ok"], r.content)
        a = AtividadeComercial.objects.get(titulo="Ligar")
        self.assertEqual((a.status, a.prioridade), ("a_fazer", "alta"))

    def test_vendedor_nao_registra_em_oportunidade_alheia(self):
        alheia = self.opp(resp=self.outro)
        r = post(self.client, "central_atividade_registrar", {"tipo": "ligacao", "oportunidade": alheia.pk})
        self.assertEqual(r.status_code, 403)

    def test_nova_oportunidade_pelo_vendedor_fica_com_ele(self):
        r = post(self.client, "central_oportunidade_nova", {
            "empresa": self.empresa.pk, "carteira": self.carteira.pk, "valor": "10.000,00",
            "previsao_fechamento": (date.today() + timedelta(days=20)).isoformat(),
            "proxima_acao": "Ligar", "proxima_acao_data": date.today().isoformat()})
        self.assertTrue(r.json()["ok"], r.content)
        o = Oportunidade.objects.get(pk=r.json()["id"])
        self.assertEqual((o.responsavel, o.etapa.nome, str(o.valor)), (self.vend, "Prospecção", "10000.00"))

    def test_nova_oportunidade_sem_proxima_acao_e_recusada(self):
        r = post(self.client, "central_oportunidade_nova", {
            "empresa": self.empresa.pk, "carteira": self.carteira.pk,
            "previsao_fechamento": date.today().isoformat()})
        self.assertEqual(r.status_code, 400)

    def test_acoes_exigem_post_e_login(self):
        o = self.opp(resp=self.vend)
        self.assertEqual(self.client.get(reverse("central_oportunidade_etapa", args=[o.pk])).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("central_oportunidade_etapa", args=[o.pk]), {}).status_code, 302)
        self.client.force_login(self.fora_u)
        self.assertEqual(self.client.post(reverse("central_oportunidade_etapa", args=[o.pk]), {}).status_code, 403)


class TelasTests(Base):
    def test_exportar_excel_respeita_filtros(self):
        self.opp(resp=self.vend, titulo="A")
        self.opp(resp=self.outro, titulo="B")
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_carteira_exportar"))
        ws = load_workbook(io.BytesIO(r.content)).active
        self.assertEqual(ws.max_row, 2)  # cabeçalho + só a dele
        self.assertEqual(ws["A2"].value, "Acme")

    def test_quadro_lista_gaveta_e_leitura(self):
        meu, alheio = self.opp(resp=self.vend), self.opp(resp=self.outro)
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_carteira"), {"ano": date.today().year, "escopo": "todas"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["colunas"]), 8)
        self.assertEqual({i["opp"].pk: i["editavel"] for i in r.context["itens"]}, {meu.pk: True, alheio.pk: False})
        self.assertEqual(self.client.get(reverse("central_carteira"), {"vis": "lista"}).status_code, 200)
        g = self.client.get(reverse("central_gaveta", args=[alheio.pk]))
        self.assertContains(g, "Somente leitura")
        self.assertNotContains(self.client.get(reverse("central_gaveta", args=[meu.pk])), "Somente leitura")

    def test_empresas_filtros_e_lote(self):
        outra = self.empresa.__class__.objects.create(nome="Beta", estado="SP")
        self.empresa.dono = self.vend
        self.empresa.save()
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_empresas"), {"uf": "PR"})
        self.assertEqual([e.nome for e in r.context["empresas"]], ["Acme"])
        # vendedor marca a dele (ok) e a sem dono (ignorada)
        self.client.post(reverse("central_empresas_lote"), {"ids": [self.empresa.pk, outra.pk], "acao": "alvo_sim"})
        self.empresa.refresh_from_db(); outra.refresh_from_db()
        self.assertEqual((self.empresa.conta_alvo, outra.conta_alvo), (True, False))
        # só o gestor redistribui
        self.client.post(reverse("central_empresas_lote"), {"ids": [self.empresa.pk], "acao": "dono", "valor_dono": self.outro.pk})
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.dono, self.vend)
        self.client.force_login(self.gestor_u)
        self.client.post(reverse("central_empresas_lote"), {"ids": [outra.pk], "acao": "dono", "valor_dono": self.outro.pk})
        outra.refresh_from_db()
        self.assertEqual(outra.dono, self.outro)

    def test_ficha_da_empresa_mostra_linha_do_tempo(self):
        o = self.opp(resp=self.vend)
        from comercial.services import oportunidades as svc
        svc.registrar_atividade(vendedor=self.vend, tipo="email", oportunidade=o, resultado="enviado",
                                proxima_acao="Ligar", proxima_acao_data=date.today(), anotacao="Mandei o material")
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_empresa_ficha", args=[self.empresa.pk]))
        self.assertContains(r, "Mandei o material")
        self.assertEqual(len(r.context["oportunidades"]), 1)

    def test_contatos_filtro_e_lote_por_papel(self):
        self.empresa.dono = self.vend
        self.empresa.save()
        c = Contato.objects.create(empresa=self.empresa, nome="Ana")
        self.client.force_login(self.vend_u)
        self.assertContains(self.client.get(reverse("central_contatos"), {"q": "Ana"}), "Ana")
        self.client.post(reverse("central_contatos_lote"), {"ids": [c.pk], "papel": "decisor"})
        c.refresh_from_db()
        self.assertEqual(c.papel_compra, "decisor")

    def test_telas_novas_exigem_grupo(self):
        self.client.force_login(self.fora_u)
        for nome, args in (("central_empresas", []), ("central_contatos", []), ("central_empresa_ficha", [self.empresa.pk]),
                           ("central_carteira_exportar", [])):
            self.assertEqual(self.client.get(reverse(nome, args=args)).status_code, 403, nome)
