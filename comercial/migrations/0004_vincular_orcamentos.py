"""Liga orçamentos GEXCON/RAVEN às oportunidades e marca os da própria RSC como teste.

Os não pareados saem em: python manage.py relatorio_pendencias_comercial
"""
from django.db import migrations


def vincular(apps, schema_editor):
    from comercial.migracao import vincular_orcamentos

    vincular_orcamentos(apps)


def desfazer(apps, schema_editor):
    from comercial.migracao import desfazer_vinculo_orcamentos

    desfazer_vinculo_orcamentos(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("comercial", "0003_converter_cartoes"),
        ("orcamentos", "0005_central_comercial_vinculo"),
    ]

    operations = [migrations.RunPython(vincular, desfazer)]
