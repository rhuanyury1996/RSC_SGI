from django.db import migrations


def criar_representadas(apps, schema_editor):
    """Uma representada para cada carteira existente (não apaga nem altera nada nas carteiras)."""
    Carteira, Representada = apps.get_model("comercial", "Carteira"), apps.get_model("comercial", "Representada")
    for c in Carteira.objects.all():
        Representada.objects.get_or_create(carteira=c, defaults={"moeda_venda": c.moeda_padrao})
    # propostas já emitidas herdam a moeda da oportunidade (a taxa não é conhecida: fica em branco)
    Proposta = apps.get_model("comercial", "Proposta")
    for p in Proposta.objects.select_related("oportunidade"):
        if p.moeda != p.oportunidade.moeda:
            Proposta.objects.filter(pk=p.pk).update(moeda=p.oportunidade.moeda)


def desfazer(apps, schema_editor):
    apps.get_model("comercial", "Representada").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("comercial", "0010_representadas_cambio_territorios")]
    operations = [migrations.RunPython(criar_representadas, desfazer)]
