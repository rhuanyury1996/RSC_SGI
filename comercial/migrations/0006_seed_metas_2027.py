from decimal import Decimal

from django.db import migrations

# (carteira, produto ou None, rótulo, moeda, valor, quantidade, o que conta, regra)
METAS_2027 = [
    ("DPR Engenharia", "Projetos", "DPR — projetos", "BRL", "750000", 12, "projetos novos", "ou"),
    ("Gexcon", "RISKCURVES + EFFECTS", "Gexcon — RISKCURVES + EFFECTS", "EUR", "64500", 2, "clientes novos", "e"),
    ("Gexcon", "EFFECTS", "Gexcon — EFFECTS", "EUR", "45000", 6, "5 novos + 1 renovação", "e"),
    ("RSC Engenharia", None, "RSC Engenharia", "BRL", "260000", None, "", "valor"),
    ("OTILINE", "OTILINE software", "OTILINE — software", "BRL", "187500", 15, "unidades industriais", "e"),
    ("RAVEN", "RAVEN Consultoria", "RAVEN — consultorias", "BRL", "124000", 8, "consultorias", "e"),
    ("BlendDyn", None, "BlendDyn", "BRL", "120000", None, "", "valor"),
    ("CRITEQ", None, "CRITEQ", "BRL", "120000", None, "", "valor"),
    ("RAVEN", "RAVEN Indústria", "RAVEN — indústrias", "BRL", "109350", 3, "indústrias", "e"),
]


def semear(apps, schema_editor):
    Meta, Parte = apps.get_model("comercial", "Meta"), apps.get_model("comercial", "DesdobramentoMeta")
    Carteira, Produto = apps.get_model("comercial", "Carteira"), apps.get_model("comercial", "Produto")
    Funcionario, User = apps.get_model("funcionarios", "Funcionario"), apps.get_model("auth", "User")
    vendedores = list(Funcionario.objects.filter(usuario__groups__name="Comercial – Vendedor", ativo=True).distinct())
    for ordem, (cart, prod, rotulo, moeda, valor, qtd, qrot, regra) in enumerate(METAS_2027):
        carteira = Carteira.objects.filter(nome=cart).first()
        if carteira is None or Meta.objects.filter(ano=2027, rotulo=rotulo).exists():
            continue
        produto = Produto.objects.filter(carteira=carteira, nome=prod).first() if prod else None
        meta = Meta.objects.create(ano=2027, rotulo=rotulo, carteira=carteira, produto=produto, moeda=moeda,
                                   valor=Decimal(valor), quantidade=qtd, quantidade_rotulo=qrot, regra=regra, ordem=ordem)
        if vendedores:  # divisão igual; o gestor ajusta em Gestão de metas
            base = (Decimal(100) / len(vendedores)).quantize(Decimal("0.01"))
            for i, v in enumerate(vendedores):
                pct = base if i < len(vendedores) - 1 else Decimal(100) - base * (len(vendedores) - 1)
                Parte.objects.create(meta=meta, vendedor=v, percentual=pct)


def desfazer(apps, schema_editor):
    apps.get_model("comercial", "Meta").objects.filter(ano=2027).delete()


class Migration(migrations.Migration):
    dependencies = [("comercial", "0005_metas"), ("funcionarios", "0008_acesso_tecnico")]
    operations = [migrations.RunPython(semear, desfazer)]
