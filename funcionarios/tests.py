from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from .acessos import niveis_do_usuario
from .models import AcessoModulo, Funcionario

User = get_user_model()


def _funcionario(user, **acessos):
    return Funcionario.objects.create(
        nome=user.username,
        sobrenome="Teste",
        data_nascimento=date(1990, 1, 1),
        cargo="executivo",
        centro_custo="rsc",
        usuario=user,
        **acessos,
    )


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class AcessoFinanceiroTests(TestCase):
    def setUp(self):
        self.ceo = User.objects.create_superuser("rfloriano", password="x")
        self.user = User.objects.create_user("akalahary", password="x")

    def _get(self, user, url="/financeiro/"):
        self.client.force_login(user)
        return self.client.get(url)

    def test_ceo_sempre_acessa(self):
        self.assertEqual(self._get(self.ceo).status_code, 200)

    def test_akalahary_acessa_sem_liberacao_no_admin(self):
        self.assertEqual(self._get(self.user).status_code, 200)
        self.assertEqual(self._get(self.user, "/financeiro/lancamentos/").status_code, 200)
        _funcionario(self.user)
        self.assertContains(self._get(self.user, "/"), 'title="Financeiro"')

    def test_outro_usuario_nao_acessa_nem_com_liberacao_antiga(self):
        outro = User.objects.create_user("outro", password="x")
        _funcionario(outro, acesso_financeiro="editar")
        self.assertEqual(self._get(outro).status_code, 404)
        self.assertNotContains(self._get(outro, "/"), 'title="Financeiro"')

    def test_outro_superusuario_nao_acessa(self):
        admin = User.objects.create_superuser("outro.admin", password="x")
        _funcionario(admin, acesso_financeiro="editar")
        self.assertEqual(self._get(admin).status_code, 404)
        self.assertEqual(niveis_do_usuario(admin)["financeiro"], "nenhum")

    def test_espaco_continua_do_ceo(self):
        from workspaces.models import Membership, Workspace

        _funcionario(self.user, acesso_financeiro="editar")
        self._get(self.user)
        espaco = Workspace.objects.get(slug="rsc")
        self.assertEqual(espaco.owner, self.ceo)
        self.assertEqual(
            Membership.objects.get(workspace=espaco, user=self.user).role, "member"
        )

    def test_liberar_tudo_nao_libera_financeiro(self):
        func = _funcionario(self.user, acesso_comercial="nenhum")
        self.client.force_login(self.ceo)
        self.client.post(
            "/admin/funcionarios/acessomodulo/",
            {"action": "liberar_tudo", "_selected_action": [func.pk]},
        )
        func.refresh_from_db()
        self.assertEqual(func.acesso_comercial, "editar")
        self.assertEqual(func.acesso_financeiro, "nenhum")

    def test_matriz_do_admin_nao_tem_coluna_financeiro(self):
        from django.contrib import admin

        self.assertNotIn("acesso_financeiro", admin.site._registry[AcessoModulo].list_editable)
