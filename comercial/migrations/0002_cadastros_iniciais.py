"""Carteiras, produtos, etapas padrão, parâmetros, grupos e vínculos (ajuste A2)."""
from django.db import migrations


def criar(apps, schema_editor):
    from comercial.migracao import configurar_acesso, criar_cadastros

    criar_cadastros(apps)
    configurar_acesso(apps)


def desfazer(apps, schema_editor):
    from comercial.migracao import desfazer_cadastros

    desfazer_cadastros(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("comercial", "0001_initial"),
        ("crm", "0027_central_comercial_campos"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("funcionarios", "0008_acesso_tecnico"),
    ]

    operations = [migrations.RunPython(criar, desfazer)]
