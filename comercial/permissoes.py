"""Permissões da Central Comercial — sempre checadas no servidor.

Só entram os grupos `Comercial – Gestor` e `Comercial – Vendedor` (ajuste A2).
Superusuário fora dos grupos também recebe 403 (D-04).
"""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render

from funcionarios.utils import obter_funcionario

from .migracao import GRUPO_GESTOR, GRUPO_VENDEDOR


def _grupos(user) -> set[str]:
    if not getattr(user, "is_authenticated", False) or not user.is_active:
        return set()
    cache = getattr(user, "_grupos_comerciais", None)
    if cache is None:
        cache = set(user.groups.filter(name__in=(GRUPO_GESTOR, GRUPO_VENDEDOR)).values_list("name", flat=True))
        user._grupos_comerciais = cache
    return cache


def eh_gestor(user) -> bool:
    return GRUPO_GESTOR in _grupos(user)


def eh_vendedor(user) -> bool:
    return GRUPO_VENDEDOR in _grupos(user)


def tem_acesso(user) -> bool:
    return bool(_grupos(user))


def dono_de(obj):
    """Funcionário dono do registro (oportunidade, conta, atividade)."""
    for campo in ("responsavel", "dono", "vendedor"):
        if hasattr(obj, f"{campo}_id"):
            return getattr(obj, f"{campo}_id")
    return None


def pode_editar(user, funcionario, obj) -> bool:
    """Gestor edita tudo; vendedor só o que é dele (o resto é só leitura)."""
    if eh_gestor(user):
        return True
    if not eh_vendedor(user) or funcionario is None:
        return False
    return dono_de(obj) == funcionario.pk


def negar(request, mensagem="Você não tem acesso a esta área da Central Comercial."):
    return render(request, "comercial/erro.html", {"titulo": "Acesso negado", "mensagem": mensagem}, status=403)


def central_required(view):
    """Exige login e um dos grupos comerciais. Anexa request.funcionario."""

    @wraps(view)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not tem_acesso(request.user):
            return negar(request)
        request.funcionario = obter_funcionario(request)
        request.eh_gestor = eh_gestor(request.user)
        return view(request, *args, **kwargs)

    return _wrapped


def gestor_required(view):
    @wraps(view)
    @central_required
    def _wrapped(request, *args, **kwargs):
        if not request.eh_gestor:
            return negar(request, "Esta área é só do gestor comercial.")
        return view(request, *args, **kwargs)

    return _wrapped
