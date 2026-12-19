from datetime import date, timedelta
from decimal import Decimal

from django.apps import apps as django_apps
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comercial import migracao
from comercial.models import (
    AtividadeComercial, Carteira, EtapaFunil, Oportunidade, ParametroComercial, StatusAtividade, TipoAtividade,
)
from comercial.permissoes import pode_editar
from comercial.services import oportunidades as svc
from crm.models import Empresa, EtapaFunil as EtapaAntiga, Funil, ItemLista, Oportunidade as Cartao
from funcionarios.models import CentroCusto, Funcionario


def _func(username, grupo=None):
    user = User.objects.create_user(username, password="x")
    if grupo:
        user.groups.add(Group.objects.get(name=grupo))
    func = Funcionario.objects.create(
        nome=username.title(), sobrenome="Teste", data_nascimento=date(1990, 1, 1),
        cargo="analista", centro_custo=CentroCusto.RSC, usuario=user,
    )
    return user, func


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.gestor_u, cls.gestor = _func("gestor", migracao.GRUPO_GESTOR)
        cls.vend_u, cls.vend = _func("vend", migracao.GRUPO_VENDEDOR)
        cls.outro_u, cls.outro = _func("outro", migracao.GRUPO_VENDEDOR)
        cls.fora_u, cls.fora = _func("fora")
        cls.empresa = Empresa.objects.create(nome="Acme", cidade="Curitiba", estado="PR")
        cls.carteira = Carteira.objects.get(slug="dpr")
        cls.gexcon = Carteira.objects.get(slug="gexcon")
        cls.etapa = {e.nome: e for e in EtapaFunil.objects.filter(carteira__isnull=True)}

    def opp(self, etapa="Prospecção", resp=None, carteira=None, **kw):
        dados = dict(
            empresa=self.empresa, carteira=carteira or self.carteira, responsavel=resp or self.vend,
            etapa=self.etapa[etapa], titulo="Teste", valor=Decimal("1000"),
            previsao_fechamento=date.today(),
            proxima_acao="Ligar", proxima_acao_data=date.today(),
        )
        dados.update(kw)
        return Oportunidade.objects.create(**dados)


class AcessoTests(Base):
    def test_anonimo_vai_para_login(self):
        r = self.client.get(reverse("central_carteira"))
        self.assertEqual(r.status_code, 302)

    def test_fora_dos_grupos_recebe_403_mesmo_superusuario(self):
        for user in (self.fora_u, User.objects.create_superuser("root", password="x")):
            self.client.force_login(user)
            for nome in ("central_meu_dia", "central_carteira"):
                self.assertEqual(self.client.get(reverse(nome)).status_code, 403, nome)

    def test_vendedor_e_gestor_entram(self):
        for user in (self.vend_u, self.gestor_u):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("central_carteira")).status_code, 200)
            self.assertEqual(self.client.get(reverse("central_meu_dia")).status_code, 200)

    def test_vendedor_edita_so_o_dele(self):
        meu, alheio = self.opp(resp=self.vend), self.opp(resp=self.outro)
        self.assertTrue(pode_editar(self.vend_u, self.vend, meu))
        self.assertFalse(pode_editar(self.vend_u, self.vend, alheio))
        self.assertTrue(pode_editar(self.gestor_u, self.gestor, alheio))

    def test_old_urls_continuam(self):
        self.client.force_login(self.gestor_u)
        for nome in ("crm", "crm_empresas", "crm_contatos", "crm_listas", "crm_funis"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)


class RegrasTests(Base):
    def test_aberta_exige_proxima_acao(self):
        with self.assertRaises(ValidationError):
            self.opp(proxima_acao="").full_clean()

    def test_perdida_exige_motivo_e_ganha_exige_valor_final(self):
        o = self.opp()
        with self.assertRaises(ValidationError):
            svc.mover_etapa(o, self.etapa["Perdida"])
        with self.assertRaises(ValidationError):
            svc.mover_etapa(o, self.etapa["Ganha"])

    def test_ganha_congela_o_valor_em_reais_e_usa_valor_final(self):
        o = self.opp(carteira=self.gexcon, moeda="EUR", valor=Decimal("10000"))
        svc.mover_etapa(o, self.etapa["Ganha"], valor_final=Decimal("9000"))
        o.refresh_from_db()
        taxa = ParametroComercial.atual().taxa_euro
        self.assertEqual(o.valor_brl_no_fechamento, (Decimal("9000") * taxa).quantize(Decimal("0.01")))
        self.assertEqual(o.ano_referencia, timezone.localdate().year)
        ParametroComercial.objects.filter(pk=1).update(taxa_euro=Decimal("7"))
        self.assertEqual(o.valor_brl(), o.valor_brl_no_fechamento)  # mudar a taxa não mexe no fechado

    def test_mudanca_de_etapa_gera_atividade_e_reabrir_limpa_perda(self):
        o = self.opp()
        svc.mover_etapa(o, self.etapa["Perdida"], motivo_perda="preco")
        svc.mover_etapa(o, self.etapa["Follow-up"], proxima_acao="Retomar", proxima_acao_data=date.today())
        o.refresh_from_db()
        self.assertEqual(o.motivo_perda, "")
        self.assertEqual(o.atividades.filter(tipo=TipoAtividade.MUDANCA_ETAPA).count(), 2)

    def test_pipeline_so_conta_abertas(self):
        self.opp(valor=Decimal("1000"))
        ganha = self.opp()
        svc.mover_etapa(ganha, self.etapa["Ganha"], valor_final=Decimal("5000"))
        perdida = self.opp()
        svc.mover_etapa(perdida, self.etapa["Perdida"], motivo_perda="preco")
        resumo = svc.resumo_pipeline(Oportunidade.objects.all())
        self.assertEqual((resumo["qtd"], resumo["aberto"]), (1, Decimal("1000.00")))

    def test_registrar_atividade_exige_proximo_passo_e_atualiza_contato(self):
        o = self.opp()
        with self.assertRaises(ValidationError):
            svc.registrar_atividade(vendedor=self.vend, tipo="ligacao", oportunidade=o, resultado="atendeu")
        amanha = date.today() + timedelta(days=1)
        svc.registrar_atividade(vendedor=self.vend, tipo="ligacao", oportunidade=o, resultado="atendeu",
                                proxima_acao="Enviar proposta", proxima_acao_data=amanha)
        o.refresh_from_db()
        self.assertEqual(o.proxima_acao_data, amanha)
        self.assertIsNotNone(o.ultimo_contato)

    def test_ligacao_agendou_reuniao_cria_reuniao_a_fazer(self):
        o = self.opp()
        svc.registrar_atividade(
            vendedor=self.vend, tipo="ligacao", oportunidade=o, resultado="agendou_reuniao",
            proxima_acao="Reunião", proxima_acao_data=date.today(), data_reuniao=timezone.now() + timedelta(days=2),
        )
        self.assertTrue(o.atividades.filter(tipo="reuniao", status=StatusAtividade.A_FAZER).exists())

    def test_id_externo_nao_duplica(self):
        a = svc.registrar_atividade(vendedor=self.vend, tipo="email", empresa=self.empresa, id_externo="x1")
        b = svc.registrar_atividade(vendedor=self.vend, tipo="email", empresa=self.empresa, id_externo="x1")
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(AtividadeComercial.objects.filter(id_externo="x1").count(), 1)


class TelasTests(Base):
    def test_carteira_filtra_por_ano_e_escopo(self):
        atual = self.opp(resp=self.vend, titulo="ATUAL")
        self.opp(resp=self.vend, titulo="PROX", previsao_fechamento=date(date.today().year + 1, 3, 1))
        self.opp(resp=self.outro, titulo="ALHEIA")
        self.client.force_login(self.vend_u)
        ids = lambda r: {i["opp"].pk for i in r.context["itens"]}
        self.assertEqual(ids(self.client.get(reverse("central_carteira"))), {atual.pk})
        todas = self.client.get(reverse("central_carteira"), {"ano": date.today().year, "escopo": "todas"})
        self.assertEqual(len(ids(todas)), 2)  # inclui a alheia, sem a do ano seguinte

    def test_meu_dia_lista_so_followups_do_dia_e_atrasados(self):
        hoje = self.opp(resp=self.vend)
        atrasada = self.opp(resp=self.vend, proxima_acao_data=date.today() - timedelta(days=3))
        self.opp(resp=self.vend, proxima_acao_data=date.today() + timedelta(days=5))
        self.opp(resp=self.outro)
        self.client.force_login(self.vend_u)
        r = self.client.get(reverse("central_meu_dia"))
        self.assertEqual({i["opp"].pk for i in r.context["followups"]}, {hoje.pk, atrasada.pk})


class MigracaoTests(Base):
    def test_cadastros_e_grupos_da_migracao(self):
        self.assertEqual(Carteira.objects.count(), 7)
        self.assertEqual(EtapaFunil.objects.filter(carteira__isnull=True).count(), 8)
        self.assertTrue(Group.objects.filter(name=migracao.GRUPO_GESTOR).exists())

    def test_conversao_de_cartoes(self):
        cliente = ItemLista.objects.create(tipo="clientes_rsc", nome="DPR")
        self.carteira.cliente_rsc = cliente
        self.carteira.save()
        funil = Funil.objects.create(nome="DPR · Negociações", cliente_rsc=cliente, tipo="negociacoes", ordem=1)
        pos = Funil.objects.create(nome="DPR · Pós", cliente_rsc=cliente, tipo="pos_vendas", ordem=2)
        ganha = EtapaAntiga.objects.create(funil=funil, nome="Proposta Ganha")
        aberta = EtapaAntiga.objects.create(funil=funil, nome="Etapa inventada")
        Cartao.objects.create(funil=funil, etapa=ganha, empresa=self.empresa, titulo="G", valor=Decimal("100"),
                              valor_final_fechado=Decimal("90"))
        Cartao.objects.create(funil=funil, etapa=aberta, empresa=self.empresa, titulo="A", valor=Decimal("50"))
        Cartao.objects.create(funil=pos, empresa=self.empresa, titulo="P", valor=Decimal("100"))
        rel = migracao.converter_cartoes(django_apps)
        self.assertEqual((rel["convertidos"], rel["ignorados_pos_venda"]), (2, 1))
        g = Oportunidade.objects.get(titulo="G")
        self.assertEqual((g.etapa.nome, g.valor_final), ("Ganha", Decimal("90.00")))
        a = Oportunidade.objects.get(titulo="A")
        self.assertEqual(a.etapa.nome, "Proposta solicitada")  # etapa desconhecida cai no padrão do subfunil
        self.assertTrue(a.revisar_migracao and a.proxima_acao)
        self.assertEqual(migracao.converter_cartoes(django_apps)["ja_convertidos"], 2)  # idempotente
