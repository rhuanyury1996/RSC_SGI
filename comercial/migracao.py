"""Carga inicial e conversão do CRM antigo para a Central Comercial.

Todas as funções recebem `apps` (o registro de models). Assim servem tanto às
migrações (models históricos) quanto aos comandos e testes (`django.apps.apps`).
Models históricos não têm os métodos `save()`/`clean()` customizados, então
tudo o que eles calculariam é preenchido aqui explicitamente.
"""
from __future__ import annotations

import calendar
import unicodedata
from datetime import date, datetime, time
from decimal import Decimal

GRUPO_GESTOR = "Comercial – Gestor"
GRUPO_VENDEDOR = "Comercial – Vendedor"

# Ajuste A2 da revisão: só estes usuários entram na Central
USUARIOS_GESTOR = ("rfloriano",)
USUARIOS_VENDEDOR = ("jmetzner", "boliveira")

CARTEIRAS = (
    # ordem, nome, slug, cor, moeda, nomes do cliente RSC antigo
    (1, "DPR Engenharia", "dpr", "#003F86", "BRL", ("DPR ENGENHARIA", "DPR")),
    (2, "Gexcon", "gexcon", "#C8102E", "EUR", ("GEXCON",)),
    (3, "RAVEN", "raven", "#6D28D9", "BRL", ("RAVEN",)),
    (4, "OTILINE", "otiline", "#0092BF", "BRL", ("OTILINE",)),
    (5, "RSC Engenharia", "rsc-engenharia", "#008376", "BRL", ("RSC", "RSC ENGENHARIA")),
    (6, "BlendDyn", "blenddyn", "#D97706", "BRL", ("BLENDDYN",)),
    (7, "CRITEQ", "criteq", "#475569", "BRL", ("CRITEQ",)),
)

PRODUTOS = (
    # slug da carteira, nome, tipo, moeda, unidade, tipo de proposta
    ("dpr", "Projetos", "servico", "BRL", "projeto", ""),
    ("gexcon", "EFFECTS", "software", "EUR", "licença", "TC"),
    ("gexcon", "RISKCURVES + EFFECTS", "software", "EUR", "licença", "TC"),
    ("raven", "RAVEN Indústria", "software", "BRL", "unidade industrial", "RV"),
    ("raven", "RAVEN Consultoria", "software", "BRL", "consultoria", "RV"),
    ("otiline", "OTILINE software", "software", "BRL", "unidade industrial", ""),
    ("rsc-engenharia", "Classificação de áreas", "servico", "BRL", "projeto", "ST"),
)

ETAPAS_PADRAO = (
    # ordem, nome, fase, probabilidade, tipo
    (1, "Prospecção", "pre_vendas", "0.05", "aberta"),
    (2, "Reunião agendada", "pre_vendas", "0.15", "aberta"),
    (3, "Proposta solicitada", "negociacao", "0.30", "aberta"),
    (4, "Proposta enviada", "negociacao", "0.45", "aberta"),
    (5, "Follow-up", "negociacao", "0.55", "aberta"),
    (6, "Aguardando desfecho", "negociacao", "0.70", "aberta"),
    (7, "Ganha", "fechamento", "1.00", "ganha"),
    (8, "Perdida", "fechamento", "0.00", "perdida"),
)

# (subfunil antigo, etapa antiga) → etapa nova (PLANO.md §3, aprovado)
_MAPA_ETAPAS_NOMES = {
    ("pre_vendas", "captura"): "Prospecção",
    ("pre_vendas", "1º Contato"): "Prospecção",
    ("pre_vendas", "retornar contato"): "Prospecção",
    ("pre_vendas", "Envio de material | Reunião"): "Reunião agendada",
    ("pre_vendas", "follow up"): "Prospecção",
    ("pre_vendas", "sem oportunidade"): "Perdida",
    ("pre_vendas", "Concluído"): "Proposta solicitada",
    ("negociacoes", "oportunidade confirmada"): "Proposta solicitada",
    ("negociacoes", "elaborando proposta"): "Proposta solicitada",
    ("negociacoes", "proposta enviada"): "Proposta enviada",
    ("negociacoes", "follow up"): "Follow-up",
    ("negociacoes", "aguardando desfecho"): "Aguardando desfecho",
    ("negociacoes", "proposta ganha"): "Ganha",
    ("negociacoes", "proposta perdida"): "Perdida",
}
ETAPA_PADRAO_POR_SUBFUNIL = {"pre_vendas": "Prospecção", "negociacoes": "Proposta solicitada"}

MAPA_ORIGEM = {
    "linkedin": "linkedin",
    "indicacao": "indicacao",
    "site": "site",
    "cold_call": "ligacao",
    "evento": "evento",
    "email": "email",
    "outro": "outro",
}

PROXIMA_ACAO_PROVISORIA = "Revisar oportunidade migrada"

UF_REGIAO = {
    **dict.fromkeys(("AC", "AM", "AP", "PA", "RO", "RR", "TO"), "Norte"),
    **dict.fromkeys(("AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"), "Nordeste"),
    **dict.fromkeys(("DF", "GO", "MS", "MT"), "Centro-Oeste"),
    **dict.fromkeys(("ES", "MG", "RJ", "SP"), "Sudeste"),
    **dict.fromkeys(("PR", "RS", "SC"), "Sul"),
}


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e com espaços simples ("1º Contato" → "1o contato")."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


MAPA_ETAPAS = {(sub, normalizar(nome)): novo for (sub, nome), novo in _MAPA_ETAPAS_NOMES.items()}


def _ultimo_dia_mes(ano: int, mes: int) -> date:
    return date(ano, mes, calendar.monthrange(ano, mes)[1])


# ------------------------------------------------------------------ carga inicial


def criar_cadastros(apps) -> None:
    """Carteiras, produtos, etapas padrão, parâmetro e região das empresas. Idempotente."""
    Carteira = apps.get_model("comercial", "Carteira")
    Produto = apps.get_model("comercial", "Produto")
    EtapaFunil = apps.get_model("comercial", "EtapaFunil")
    ParametroComercial = apps.get_model("comercial", "ParametroComercial")
    ItemLista = apps.get_model("crm", "ItemLista")
    Empresa = apps.get_model("crm", "Empresa")

    clientes = {normalizar(c.nome).upper(): c for c in ItemLista.objects.filter(tipo="clientes_rsc")}
    for ordem, nome, slug, cor, moeda, nomes_antigos in CARTEIRAS:
        cliente = next((clientes[n] for n in (normalizar(x).upper() for x in nomes_antigos) if n in clientes), None)
        carteira, criada = Carteira.objects.get_or_create(
            slug=slug,
            defaults={"nome": nome, "cor": cor, "moeda_padrao": moeda, "ordem": ordem, "cliente_rsc": cliente},
        )
        if not criada and carteira.cliente_rsc_id is None and cliente is not None:
            carteira.cliente_rsc = cliente
            carteira.save(update_fields=["cliente_rsc"])

    for slug, nome, tipo, moeda, unidade, tipo_proposta in PRODUTOS:
        Produto.objects.get_or_create(
            carteira=Carteira.objects.get(slug=slug),
            nome=nome,
            defaults={"tipo": tipo, "moeda": moeda, "unidade": unidade, "tipo_proposta_padrao": tipo_proposta},
        )

    for ordem, nome, fase, prob, tipo in ETAPAS_PADRAO:
        EtapaFunil.objects.get_or_create(
            carteira=None,
            nome=nome,
            defaults={"fase": fase, "ordem": ordem, "probabilidade": Decimal(prob), "tipo": tipo},
        )

    ParametroComercial.objects.get_or_create(pk=1)

    for empresa in Empresa.objects.exclude(estado="").only("pk", "estado"):
        regiao = UF_REGIAO.get(empresa.estado.upper(), "")
        Empresa.objects.filter(pk=empresa.pk).update(regiao=regiao)


def configurar_acesso(apps) -> dict:
    """Grupos, membros (ajuste A2) e vínculos dos vendedores com todas as carteiras. Idempotente."""
    Group = apps.get_model("auth", "Group")
    User = apps.get_model("auth", "User")
    Funcionario = apps.get_model("funcionarios", "Funcionario")
    Carteira = apps.get_model("comercial", "Carteira")
    VinculoVendedor = apps.get_model("comercial", "VinculoVendedor")

    gestor, _ = Group.objects.get_or_create(name=GRUPO_GESTOR)
    vendedor, _ = Group.objects.get_or_create(name=GRUPO_VENDEDOR)

    resultado = {"incluidos": [], "nao_encontrados": [], "vinculos_criados": 0}
    for grupo, nomes in ((gestor, USUARIOS_GESTOR), (vendedor, USUARIOS_VENDEDOR)):
        for nome in nomes:
            user = User.objects.filter(username__iexact=nome).first()
            if user is None:
                resultado["nao_encontrados"].append(nome)
                continue
            grupo.user_set.add(user)
            resultado["incluidos"].append(f"{user.username} → {grupo.name}")
            func = Funcionario.objects.filter(usuario_id=user.pk, ativo=True).first()
            if func is None:
                continue
            for carteira in Carteira.objects.filter(ativa=True):
                _, criado = VinculoVendedor.objects.get_or_create(
                    vendedor=func, carteira=carteira, produto=None, fim=None,
                    defaults={"regioes": [], "inicio": date(2026, 1, 1)},
                )
                resultado["vinculos_criados"] += int(criado)
    return resultado


def desfazer_cadastros(apps) -> None:
    for nome in ("VinculoVendedor", "Produto", "EtapaFunil", "ParametroComercial", "Carteira"):
        apps.get_model("comercial", nome).objects.all().delete()
    apps.get_model("auth", "Group").objects.filter(name__in=(GRUPO_GESTOR, GRUPO_VENDEDOR)).delete()


# ------------------------------------------------------------------ conversão dos cartões


def _aware(valor, tz):
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor
    return datetime.combine(valor, time(12, 0), tzinfo=tz)


def _funcionario_gestor(apps):
    Funcionario = apps.get_model("funcionarios", "Funcionario")
    for nome in USUARIOS_GESTOR:
        func = Funcionario.objects.filter(usuario__username__iexact=nome).first()
        if func:
            return func
    return Funcionario.objects.filter(cargo="socio").order_by("pk").first() or Funcionario.objects.order_by("pk").first()


def converter_cartoes(apps, hoje: date | None = None) -> dict:
    """Converte crm.Oportunidade (pré-vendas e negociações) em comercial.Oportunidade.

    Pós-vendas não vira oportunidade: o cartão filho repete o valor do pai
    (vira Entrega na Fase 6). Idempotente: cartão já convertido é ignorado.
    """
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("America/Sao_Paulo")
    hoje = hoje or datetime.now(tz).date()

    Cartao = apps.get_model("crm", "Oportunidade")
    Historico = apps.get_model("crm", "HistoricoOportunidade")
    Carteira = apps.get_model("comercial", "Carteira")
    EtapaFunil = apps.get_model("comercial", "EtapaFunil")
    Oportunidade = apps.get_model("comercial", "Oportunidade")
    Atividade = apps.get_model("comercial", "AtividadeComercial")

    etapas = {e.nome: e for e in EtapaFunil.objects.filter(carteira__isnull=True)}
    carteiras = {c.cliente_rsc_id: c for c in Carteira.objects.exclude(cliente_rsc__isnull=True)}
    gestor = _funcionario_gestor(apps)
    relatorio = {"convertidos": 0, "ignorados_pos_venda": 0, "sem_carteira": [], "revisar": 0, "ja_convertidos": 0}

    cartoes = (
        Cartao.objects.select_related("funil", "etapa", "empresa")
        .filter(funil__tipo__in=("pre_vendas", "negociacoes"))
        .order_by("pk")
    )
    relatorio["ignorados_pos_venda"] = Cartao.objects.filter(funil__tipo="pos_vendas").count()

    for card in cartoes:
        if Oportunidade.objects.filter(legado_card_id=card.pk).exists():
            relatorio["ja_convertidos"] += 1
            continue
        carteira = carteiras.get(card.funil.cliente_rsc_id)
        if carteira is None:
            relatorio["sem_carteira"].append(card.pk)
            continue

        revisar = False
        sub = card.funil.tipo
        nome_antigo = card.etapa.nome if card.etapa_id else ""
        nome_novo = MAPA_ETAPAS.get((sub, normalizar(nome_antigo)))
        if nome_novo is None:
            nome_novo = ETAPA_PADRAO_POR_SUBFUNIL[sub]
            revisar = True
        etapa = etapas[nome_novo]

        responsavel = card.responsavel if card.responsavel_id else gestor
        revisar = revisar or not card.responsavel_id

        valor = card.valor if card.valor is not None else Decimal("0")
        etapa_desde = card.etapa_desde or card.atualizado_em or card.criado_em
        dados = {
            "empresa_id": card.empresa_id,
            "contato_principal_id": card.contato_id,
            "carteira": carteira,
            "responsavel": responsavel,
            "etapa": etapa,
            "titulo": (card.titulo or "")[:200] or card.empresa.nome,
            "moeda": carteira.moeda_padrao,
            "valor": valor,
            "origem": MAPA_ORIGEM.get(card.origem or "", "outro"),
            "etapa_desde": etapa_desde,
            "criada_em": card.criado_em,
            "legado_card_id": card.pk,
            "etapa_legado_nome": nome_antigo,
        }

        if etapa.tipo == "aberta":
            acao_data = card.data_contato_follow_up or card.data_retorno or card.data_retorno_envio
            dados["proxima_acao"] = (card.proxima_acao or "").strip()[:200]
            dados["proxima_acao_data"] = acao_data
            dados["previsao_fechamento"] = acao_data if acao_data and acao_data >= hoje else _ultimo_dia_mes(
                hoje.year, ((hoje.month - 1) // 3 + 1) * 3
            )
            if not dados["proxima_acao"] or not acao_data:
                dados["proxima_acao"] = dados["proxima_acao"] or PROXIMA_ACAO_PROVISORIA
                dados["proxima_acao_data"] = acao_data or hoje
                revisar = True
            ano = dados["previsao_fechamento"].year
        elif etapa.tipo == "ganha":
            final = card.valor_final_fechado
            if final is None:
                final = valor
                revisar = True
            dados["valor_final"] = final
            dados["valor_brl_no_fechamento"] = final  # cartões antigos são todos em reais
            dados["ganha_em"] = etapa_desde
            dados["previsao_fechamento"] = etapa_desde.astimezone(tz).date()
            ano = dados["previsao_fechamento"].year
        else:  # perdida
            dados["motivo_perda"] = "outro"
            dados["perdida_em"] = etapa_desde
            dados["previsao_fechamento"] = etapa_desde.astimezone(tz).date()
            if sub == "pre_vendas":
                dados["descartada_pre_vendas"] = True
                dados["detalhe_perda"] = (card.motivo_sem_oportunidade or "Sem oportunidade (pré-vendas)").strip()
            else:
                dados["detalhe_perda"] = "Perdida no CRM antigo (sem motivo registrado)."
            ano = dados["previsao_fechamento"].year

        historicos = list(Historico.objects.filter(oportunidade_id=card.pk).order_by("criado_em"))
        dados["ano_referencia"] = ano
        dados["revisar_migracao"] = revisar
        # Último contato aproximado: última movimentação do cartão (o CRM antigo não registrava contatos)
        dados["ultimo_contato"] = max([h.criado_em for h in historicos] + [card.atualizado_em])
        opp = Oportunidade.objects.create(**dados)

        for h in historicos:
            Atividade.objects.create(
                tipo="mudanca_etapa" if h.tipo == "etapa" else "nota",
                titulo=(h.descricao or "")[:200],
                anotacao=h.descricao or "",
                status="concluida",
                data_hora=h.criado_em,
                concluida_em=h.criado_em,
                empresa_id=card.empresa_id,
                contato_id=card.contato_id,
                oportunidade=opp,
                vendedor=responsavel,
                criado_por_id=h.autor_id,
                origem_registro="migracao",
                criado_em=h.criado_em,
            )
        relatorio["convertidos"] += 1
        relatorio["revisar"] += int(revisar)
    return relatorio


def desfazer_conversao(apps) -> None:
    # As atividades vão junto (CASCADE)
    apps.get_model("comercial", "Oportunidade").objects.filter(legado_card__isnull=False).delete()


# ------------------------------------------------------------------ orçamentos


def vincular_orcamentos(apps) -> dict:
    """Liga GEXCON/RAVEN à oportunidade quando a empresa tem exatamente uma na carteira certa.

    Orçamentos emitidos para a própria RSC viram dado de teste (D-11).
    """
    Oportunidade = apps.get_model("comercial", "Oportunidade")
    resultado = {"vinculados": 0, "pendentes": [], "teste": []}
    for modelo, slug in (("Orcamento", "gexcon"), ("OrcamentoRaven", "raven")):
        Model = apps.get_model("orcamentos", modelo)
        for orc in Model.objects.select_related("empresa").order_by("data", "sequencial"):
            empresa = orc.empresa
            if empresa is not None and normalizar(empresa.nome).upper() in ("RSC", "RSC ENGENHARIA", "RSC CONSULTORIA"):
                if not orc.dado_teste:
                    Model.objects.filter(pk=orc.pk).update(dado_teste=True)
                resultado["teste"].append(orc.numero)
                continue
            if orc.oportunidade_id:
                continue
            candidatas = list(
                Oportunidade.objects.filter(empresa_id=orc.empresa_id, carteira__slug=slug).values_list("pk", flat=True)
            ) if orc.empresa_id else []
            if len(candidatas) == 1:
                Model.objects.filter(pk=orc.pk).update(oportunidade_id=candidatas[0])
                resultado["vinculados"] += 1
            else:
                motivo = "sem oportunidade" if not candidatas else f"{len(candidatas)} oportunidades possíveis"
                rotulo = "GEXCON" if modelo == "Orcamento" else "RAVEN"
                resultado["pendentes"].append((rotulo, orc.numero, empresa.nome if empresa else "—", motivo))
    return resultado


def desfazer_vinculo_orcamentos(apps) -> None:
    for modelo in ("Orcamento", "OrcamentoRaven"):
        apps.get_model("orcamentos", modelo).objects.update(oportunidade=None, dado_teste=False)
