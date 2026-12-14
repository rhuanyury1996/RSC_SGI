"""Gera templates/tecnico/fontes_app.html a partir do marcador independente.

O marcador é mantido como um único HTML (marcador_fontes.html, nesta pasta),
que também funciona aberto direto no navegador (sem o SGI, 100% localStorage).
Este script embrulha o arquivo em {% verbatim %} e injeta, antes do primeiro
<script>, o JSON do estudo:

    {{ config|json_script:"sgi-fontes" }}

Uso (na raiz do projeto):
    python tecnico/marcador_fontes/gerar_template.py
"""
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ORIGEM = AQUI / "marcador_fontes.html"
DESTINO = AQUI.parent.parent / "templates" / "tecnico" / "fontes_app.html"


def gerar() -> Path:
    html = ORIGEM.read_text(encoding="utf-8")
    if "{% endverbatim %}" in html:
        raise SystemExit("O HTML de origem contém {% endverbatim %}: não dá para embrulhar.")
    i = html.index("<script>")
    corpo = (
        "{% verbatim %}" + html[:i] + "{% endverbatim %}"
        + '{{ config|json_script:"sgi-fontes" }}\n'
        + "{% verbatim %}" + html[i:] + "{% endverbatim %}\n"
    )
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(corpo, encoding="utf-8")
    return DESTINO


if __name__ == "__main__":
    print("Gerado:", gerar())
