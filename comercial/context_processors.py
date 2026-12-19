from .permissoes import tem_acesso


def central(request):
    """Mostra o item da Central Comercial no menu só para quem tem acesso a ela."""
    u = getattr(request, "user", None)
    return {"central_acesso": bool(u and u.is_authenticated and tem_acesso(u))}
