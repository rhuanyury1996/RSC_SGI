from django.apps import apps
from django.core.management.base import BaseCommand

from comercial.migracao import configurar_acesso


class Command(BaseCommand):
    help = "Coloca rfloriano (gestor) e jmetzner/boliveira (vendedores) nos grupos da Central. Rode de novo depois de criar o usuário boliveira."

    def handle(self, *args, **opts):
        r = configurar_acesso(apps)
        for linha in r["incluidos"]:
            self.stdout.write(f"ok: {linha}")
        for nome in r["nao_encontrados"]:
            self.stdout.write(self.style.WARNING(f"usuário não encontrado: {nome}"))
        self.stdout.write(f"vínculos criados: {r['vinculos_criados']}")
