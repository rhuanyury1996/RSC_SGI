from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from ledger.models import Account, Category, Transaction

from .pote import POTES, distribuir
from .simulador import ler_numero, simular


class DistribuirTests(SimpleTestCase):
    def test_percentuais_somam_cem(self):
        self.assertEqual(sum(p[2] for p in POTES), 100)

    def test_divisao_exata(self):
        self.assertEqual(distribuir(1_000_000), [150000, 150000, 50000, 100000, 400000, 150000])

    def test_nao_perde_centavos(self):
        for saldo in (1, 7, 99, 101, 333333):
            self.assertEqual(sum(distribuir(saldo)), saldo)

    def test_saldo_negativo_nao_distribui(self):
        self.assertEqual(distribuir(-500), [0] * 6)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class PoteViewTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_superuser("rfloriano", password="x"))
        self.client.get("/financeiro/")  # cria e semeia o espaço
        self.conta = Account.objects.first()
        self.categoria = Category.objects.first()

    def _tx(self, cents, dia, status="paid", kind="income"):
        Transaction.objects.create(
            workspace=self.conta.workspace, account=self.conta, category=self.categoria,
            amount_cents=cents, description="x", competence_date=dia, due_date=dia,
            paid_at=dia if status == "paid" else None, status=status,
            entry_kind=kind, nature="professional",
        )

    def _pote(self, query):
        resp = self.client.get(f"/financeiro/pote/?{query}")
        self.assertEqual(resp.status_code, 200)
        return resp.context

    def test_pote_usa_o_saldo_de_lancamentos(self):
        self._tx(16_805_635, date(2026, 1, 10), status="pending")
        self._tx(-10_423_638, date(2026, 2, 15), kind="variable_expense")
        self._tx(-1_000, date(2027, 1, 5), kind="projected_purchase", status="pending")
        self._tx(800_000, date(2026, 1, 5), kind="projected_sale")
        lista = self.client.get("/financeiro/lancamentos/").context["totals"]
        c = self._pote("")
        self.assertEqual(c["saldo_total"], lista["balance_cents"])
        self.assertEqual(c["saldo_total"], 6_380_997)
        self.assertEqual(sum(p["total"] for p in c["potes"]), 6_380_997)
        c = self._pote("ano=2026&mes=2")
        self.assertEqual(c["escolhido"]["saldo"], -10_423_638)
        self.assertEqual(sum(p["mes"] for p in c["potes"]), -10_423_638)
        self.assertEqual(sum(p["acumulado"] for p in c["potes"]), 6_381_997)

    def test_saldo_negativo_deixa_o_pote_vazio(self):
        self._tx(-5_000, date(2026, 1, 5), kind="variable_expense")
        c = self._pote("")
        self.assertEqual(sum(p["total"] for p in c["potes"]), 0)

    def test_alterar_percentuais(self):
        self._tx(100_000, date(2026, 1, 10))
        dados = dict(p_fluxo="20", p_reserva="10", p_infra="2,5", p_visitas="12,5", p_investimentos="40", p_lucro="15")
        self.assertEqual(self.client.post("/financeiro/pote/percentuais/", dados).status_code, 302)
        c = self._pote("")
        self.assertEqual([p["total"] for p in c["potes"]], [20000, 10000, 2500, 12500, 40000, 15000])
        self.client.post("/financeiro/pote/percentuais/", {**dados, "p_fluxo": "30"})
        self.assertEqual(self._pote("")["potes"][0]["total"], 20000)
        self.client.post("/financeiro/pote/percentuais/", {"restaurar": "1"})
        self.assertEqual(self._pote("")["potes"][0]["total"], 15000)

    def test_percentuais_so_da_simulacao_nao_sao_salvos(self):
        dados = dict(faturamento="1000", fixo="0", imposto="0", p_fluxo="100", p_reserva="0", p_infra="0", p_visitas="0", p_investimentos="0", p_lucro="0")
        c = self.client.get("/financeiro/pote/simulador/", dados).context
        self.assertEqual(c["resultado"]["totais"]["potes"][0], 100_000)
        self.assertEqual(self._pote("")["potes"][0]["pct"], "15")

    def test_parametros_invalidos(self):
        self._pote("ano=abc&mes=99")

    def test_simulador_abre_e_calcula(self):
        hoje = date.today()
        self._tx(-1_000_000, hoje.replace(day=1), kind="fixed_expense")
        resp = self.client.get("/financeiro/pote/simulador/")
        self.assertIsNone(resp.context["resultado"])
        self.assertEqual(resp.context["sugerido"], 1_000_000)
        resp = self.client.get(
            "/financeiro/pote/simulador/",
            {"faturamento": "600.000", "reajuste": "10", "inicio": "7", "imposto": "0"},
        )
        self.assertEqual(resp.context["resultado"]["totais"]["fixo"], 12_600_000)
        resp = self.client.get("/financeiro/pote/simulador/", {"faturamento": "abc"})
        self.assertContains(resp, "Valor inválido")


class SimuladorTests(SimpleTestCase):
    def _sim(self, modo="unico", pct="10", inicio=11, fat=12_000_000):
        return simular(
            faturamento_cents=fat, fixo_mensal_cents=100_000, reajuste_pct=Decimal(pct),
            mes_inicio=inicio, modo=modo, imposto_pct=Decimal("10"), variavel_anual_cents=120_000,
        )

    def test_reajuste_unico(self):
        t = self._sim()["totais"]
        self.assertEqual(t["fixo"], 1_220_000)
        self.assertEqual(t["efeito_reajuste"], 20_000)
        self.assertEqual(t["saldo"], 12_000_000 - 1_220_000 - 1_200_000 - 120_000)
        self.assertEqual(t["distribuido"], t["saldo"])

    def test_reajuste_mensal_acumula(self):
        meses = self._sim(modo="mensal")["meses"]
        self.assertEqual([m["fixo"] for m in meses[-3:]], [100_000, 110_000, 121_000])

    def test_prejuizo_nao_distribui(self):
        self.assertEqual(self._sim(fat=0)["totais"]["distribuido"], 0)

    def test_leitura_de_numeros(self):
        for texto in ("1.200.000,00", "1200000", "1.200.000", "R$ 1200000.00"):
            self.assertEqual(ler_numero(texto), Decimal("1200000"))
        for texto in ("abc", "", "1,2,3", "NaN", "1e9"):
            self.assertIsNone(ler_numero(texto))
