from django.urls import path

from . import views

urlpatterns = [
    path("", views.estudos, name="tecnico"),
    path("classificacao/novo/", views.novo, name="tecnico_estudo_novo"),
    path("classificacao/<int:pk>/", views.abrir, name="tecnico_estudo"),
    path("classificacao/<int:pk>/app/", views.calculadora, name="tecnico_estudo_app"),
    path("classificacao/<int:pk>/salvar/", views.salvar, name="tecnico_estudo_salvar"),
    path("classificacao/<int:pk>/dados/", views.dados, name="tecnico_estudo_dados"),
    path("classificacao/<int:pk>/importar/", views.importar, name="tecnico_estudo_importar"),
    path("classificacao/<int:pk>/duplicar/", views.duplicar, name="tecnico_estudo_duplicar"),
    path("classificacao/<int:pk>/status/", views.mudar_status, name="tecnico_estudo_status"),
    path("fontes/", views.fontes_estudos, name="tecnico_fontes"),
    path("fontes/novo/", views.fontes_novo, name="tecnico_fontes_novo"),
    path("fontes/<int:pk>/", views.fontes_abrir, name="tecnico_fontes_estudo"),
    path("fontes/<int:pk>/app/", views.fontes_app, name="tecnico_fontes_app"),
    path("fontes/<int:pk>/salvar/", views.fontes_salvar, name="tecnico_fontes_salvar"),
    path("fontes/<int:pk>/dados/", views.fontes_dados, name="tecnico_fontes_dados"),
    path("fontes/<int:pk>/importar/", views.fontes_importar, name="tecnico_fontes_importar"),
    path("fontes/<int:pk>/duplicar/", views.fontes_duplicar, name="tecnico_fontes_duplicar"),
    path("fontes/<int:pk>/status/", views.fontes_mudar_status, name="tecnico_fontes_status"),
]
