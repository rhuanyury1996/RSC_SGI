"""Converte os cartões dos funis antigos (pré-vendas e negociações) em oportunidades.

Reverso: apaga só as oportunidades com cartão de origem e as atividades migradas.
Conferência: python manage.py validar_migracao_comercial
"""
from django.db import migrations


def converter(apps, schema_editor):
    from comercial.migracao import converter_cartoes

    converter_cartoes(apps)


def desfazer(apps, schema_editor):
    from comercial.migracao import desfazer_conversao

    desfazer_conversao(apps)


class Migration(migrations.Migration):
    dependencies = [("comercial", "0002_cadastros_iniciais")]

    operations = [migrations.RunPython(converter, desfazer)]
