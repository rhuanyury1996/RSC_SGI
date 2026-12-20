from django.utils import timezone

from .permissoes import eh_gestor, tem_acesso

# Telas do CRM e dos orçamentos antigos que a Central abraça: quem tem acesso à Central
# continua vendo o menu dela ao abri-las.
_TELAS_ABRACADAS = {"crm", "crm_empresas", "crm_contatos", "crm_listas", "crm_funis", "crm_funil_detalhe",
                    "crm_empresa_editar", "crm_contato_editar", "orcamentos", "orcamento_novo", "orcamentos_raven",
                    "orcamento_raven_novo", "orcamento_raven_abrir", "orcamento_parametros", "orcamento_parametros_editar"}


def central(request):
    """Item da Central no menu principal e, dentro dela, o menu lateral próprio."""
    u = getattr(request, "user", None)
    if not (u and u.is_authenticated and tem_acesso(u)):
        return {"central_acesso": False}
    nome = getattr(getattr(request, "resolver_match", None), "url_name", "") or ""
    ctx = {"central_acesso": True, "central_gestor": eh_gestor(u), "em_central": nome.startswith("central_") or nome in _TELAS_ABRACADAS}
    if ctx["em_central"]:
        from .models import Carteira

        ctx["central_carteiras"] = list(Carteira.objects.filter(ativa=True).order_by("ordem", "nome"))
        ctx["central_ano"] = timezone.localdate().year
        ctx["central_url"] = nome
        ctx["central_carteira_sel"] = request.GET.get("carteira", "")
    return ctx
