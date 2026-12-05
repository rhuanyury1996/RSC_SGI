from datetime import date

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from ledger.models import Account, Category, Transaction

from .pote import POTES, distribuir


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

    def test_mes_e_acumulado(self):
        self._tx(100000, date(2025, 12, 10))
        self._tx(200000, date(2026, 1, 10))
        self._tx(-100000, date(2026, 1, 15), kind="variable_expense")
        self._tx(-50000, date(2026, 2, 5), kind="variable_expense")
        self._tx(900000, date(2026, 3, 5), status="pending")
        self._tx(800000, date(2026, 1, 5), kind="projected_sale")
        c = self._pote("ano=2026&mes=3")
        self.assertEqual(c["meses"][0]["saldo"], 100000)
        self.assertEqual(c["meses"][1]["distribuido"], 0)
        self.assertEqual(c["escolhido"]["saldo"], 0)
        self.assertEqual(c["acumulado_total"], 200000)
        self.assertEqual(c["total_negativo"], -50000)
        c = self._pote("ano=2026&mes=3&base=pendentes")
        self.assertEqual(c["escolhido"]["saldo"], 900000)
        self.assertEqual(c["acumulado_total"], 1100000)

    def test_parametros_invalidos(self):
        self._pote("ano=abc&mes=99")
