"""Controle de acesso por módulo do SGI.

Cada funcionário tem um nível por módulo: editar, ver (só leitura) ou nenhum.
Superusuário sempre tem acesso total, exceto nos módulos restritos (Financeiro):
o Financeiro só abre para o CEO e para os usuários de FINANCEIRO_USUARIOS.
"""
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

EDITAR = "editar"
VER = "ver"
NENHUM = "nenhum"

# (chave, rótulo, prefixo de URL)
MODULOS = (
    ("comercial", "Comercial (CRM)", "/comercial/"),
    ("orcamentos", "Orçamentos", "/orcamentos/"),
    ("atividades", "Atividades", "/atividades/"),
    ("apontamentos", "Apontamentos", "/apontamentos/"),
    ("calendario", "Calendário", "/calendario/"),
    ("informativos", "Informativos", "/informativos/"),
    ("financeiro", "Financeiro", "/financeiro/"),
    ("tecnico", "Setor Técnico", "/tecnico/"),
)
CAMPOS_ACESSO = tuple(f"acesso_{chave}" for chave, _r, _p in MODULOS)
METODOS_LEITURA = {"GET", "HEAD", "OPTIONS"}
# Módulos restritos: fechados para todos, inclusive superusuário, e não podem ser
# liberados pelo admin. O CEO sempre tem acesso total.
MODULOS_RESTRITOS = ("financeiro",)
# Além do CEO, só estes logins acessam o Financeiro
FINANCEIRO_USUARIOS = ("akalahary",)
# Áreas só do CEO: para qualquer outro usuário elas não existem (404)
PREFIXOS_SO_CEO = ("/pagamentos/",)


def eh_ceo(user) -> bool:
    """Só o CEO (CEO_USERNAME, padrão rfloriano), ativo e superusuário."""
    import os

    if not getattr(user, "is_authenticated", False):
        return False
    ceo = os.getenv("CEO_USERNAME", "rfloriano").lower()
    return bool(user.is_active and user.is_superuser and (user.username or "").lower() == ceo)


def niveis_do_usuario(user, funcionario=None) -> dict:
    """{modulo: nivel}.

    Módulos comuns: sem funcionário vinculado ou superusuário, tudo liberado.
    Módulos restritos (Financeiro): só o CEO e os logins de FINANCEIRO_USUARIOS.
    """
    niveis = {chave: EDITAR for chave, _r, _p in MODULOS}
    for chave in MODULOS_RESTRITOS:
        niveis[chave] = NENHUM
    if not getattr(user, "is_authenticated", False):
        return niveis
    if eh_ceo(user):
        return {chave: EDITAR for chave, _r, _p in MODULOS}
    if user.is_active and (user.username or "").lower() in FINANCEIRO_USUARIOS:
        niveis["financeiro"] = EDITAR
    if funcionario is None:
        from .models import Funcionario

        funcionario = Funcionario.objects.filter(usuario=user, ativo=True).first()
    if funcionario is None:
        return niveis
    for chave, _r, _p in MODULOS:
        if user.is_superuser or chave in MODULOS_RESTRITOS:
            continue
        niveis[chave] = getattr(funcionario, f"acesso_{chave}", EDITAR) or EDITAR
    return niveis


def modulo_da_url(path: str) -> str | None:
    for chave, _r, prefixo in MODULOS:
        if path.startswith(prefixo):
            return chave
    return None


def _quer_json(request) -> bool:
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
    )


class AcessoModuloMiddleware:
    """Bloqueia módulo sem acesso e escrita em módulo só leitura."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if request.path.startswith(PREFIXOS_SO_CEO) and not eh_ceo(user):
            from django.contrib.auth.views import redirect_to_login
            from django.http import Http404

            if user is None or not user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            raise Http404()
        modulo = modulo_da_url(request.path)
        if (
            modulo
            and user is not None
            and user.is_authenticated
            and (not user.is_superuser or modulo in MODULOS_RESTRITOS)
        ):
            nivel = niveis_do_usuario(user).get(modulo, EDITAR)
            rotulo = dict((c, r) for c, r, _p in MODULOS)[modulo]
            if nivel == NENHUM and modulo in MODULOS_RESTRITOS:
                from django.http import Http404

                raise Http404()  # para quem não tem acesso, a área nem existe
            if nivel == NENHUM:
                return self._negar(request, f"Você não tem acesso ao módulo {rotulo}.", ir_para_home=True)
            if nivel == VER and request.method not in METODOS_LEITURA:
                return self._negar(request, f"Seu acesso a {rotulo} é só leitura.")
        return self.get_response(request)

    @staticmethod
    def _negar(request, texto: str, ir_para_home: bool = False):
        if _quer_json(request):
            return JsonResponse({"ok": False, "erro": texto}, status=403)
        messages.error(request, texto)
        if ir_para_home:
            return redirect("home")
        destino = request.headers.get("referer") or ""
        if not url_has_allowed_host_and_scheme(
            destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            destino = "home"
        return redirect(destino)
