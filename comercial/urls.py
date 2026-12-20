from django.urls import path

from . import views, views_gestao

urlpatterns = [
    path("", views.meu_dia, name="central_meu_dia"),
    path("carteira/", views.carteira, name="central_carteira"),
    path("carteira/exportar/", views.carteira_exportar, name="central_carteira_exportar"),
    path("oportunidades/nova/", views.oportunidade_nova, name="central_oportunidade_nova"),
    path("oportunidades/<int:pk>/gaveta/", views.gaveta, name="central_gaveta"),
    path("oportunidades/<int:pk>/etapa/", views.oportunidade_etapa, name="central_oportunidade_etapa"),
    path("oportunidades/<int:pk>/confirmar-fechamento/", views.oportunidade_confirmar_fechamento, name="central_oportunidade_confirmar"),
    path("oportunidades/<int:pk>/entrega/", views.oportunidade_entrega, name="central_oportunidade_entrega"),
    path("oportunidades/<int:pk>/temperatura/", views.oportunidade_temperatura, name="central_oportunidade_temperatura"),
    path("oportunidades/<int:pk>/proxima-acao/", views.oportunidade_proxima_acao, name="central_oportunidade_proxima_acao"),
    path("atividades/registrar/", views.atividade_registrar, name="central_atividade_registrar"),
    path("empresas/", views.empresas, name="central_empresas"),
    path("empresas/lote/", views.empresas_lote, name="central_empresas_lote"),
    path("empresas/<int:pk>/", views.empresa_ficha, name="central_empresa_ficha"),
    path("contatos/", views.contatos, name="central_contatos"),
    path("propostas/", views.propostas, name="central_propostas"),
    path("propostas/previa/", views.proposta_previa, name="central_proposta_previa"),
    path("propostas/abrir/", views.proposta_abrir, name="central_proposta_abrir"),
    path("propostas/<int:pk>/status/", views.proposta_status, name="central_proposta_status"),
    path("propostas/<int:pk>/anexo/", views.proposta_anexar, name="central_proposta_anexar"),
    path("propostas/<int:pk>/arquivo/", views.proposta_download, name="central_proposta_download"),
    path("gestor/", views.gestor, name="central_gestor"),
    path("metas/", views.metas, name="central_metas"),
    path("comissoes/", views_gestao.comissoes, name="central_comissoes"),
    path("representadas/", views_gestao.representadas, name="central_representadas"),
    path("metas/gestao/", views.gestao_metas, name="central_gestao_metas"),
    path("contatos/lote/", views.contatos_lote, name="central_contatos_lote"),
]
