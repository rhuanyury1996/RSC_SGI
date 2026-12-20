from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from . import models

for modelo in (models.Carteira, models.Produto, models.VinculoVendedor, models.ParametroComercial, models.EtapaFunil,
               models.Territorio, models.TaxaCambio, models.OrdemServico, models.AvisoFaturamento):
    admin.site.register(modelo, SimpleHistoryAdmin)


class FaixaComissaoInline(admin.TabularInline):
    model = models.FaixaComissao
    extra = 0


@admin.register(models.Representada)
class RepresentadaAdmin(SimpleHistoryAdmin):
    list_display = ("carteira", "moeda_venda", "regra_cambio", "comissao_percentual", "contrato_fim", "ativa")
    filter_horizontal = ("territorios",)
    inlines = [FaixaComissaoInline]


@admin.register(models.Oportunidade)
class OportunidadeAdmin(SimpleHistoryAdmin):
    list_display = ("titulo", "empresa", "carteira", "etapa", "responsavel", "ano_referencia", "revisar_migracao")
    list_filter = ("carteira", "etapa", "ano_referencia", "revisar_migracao")
    search_fields = ("titulo", "empresa__nome")
    raw_id_fields = ("empresa", "contato_principal", "legado_card", "criada_por")


@admin.register(models.AtividadeComercial)
class AtividadeComercialAdmin(admin.ModelAdmin):
    list_display = ("__str__", "tipo", "status", "vendedor", "data_hora", "origem_registro")
    list_filter = ("tipo", "status", "origem_registro")
    raw_id_fields = ("empresa", "contato", "oportunidade", "atividade_origem")


admin.site.register(models.ItemOportunidade)
