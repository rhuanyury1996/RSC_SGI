"""Central Comercial — models da Fase 1.

Empresa e Contato continuam no app `crm` (estendidos lá). Os cartões antigos
(`crm.Oportunidade`) ficam só leitura; a oportunidade nova é `comercial.Oportunidade`.
Responsáveis e autores apontam para `Funcionario`, como no resto do SGI.
"""
import re
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone
from simple_history.models import HistoricalRecords

from crm.models import Contato, Empresa, ItemLista
from crm.models import Oportunidade as CartaoLegado
from funcionarios.models import Funcionario

from .migracao import UF_REGIAO

# ------------------------------------------------------------------ choices


class Moeda(models.TextChoices):
    BRL = "BRL", "Real (R$)"
    EUR = "EUR", "Euro (€)"


class TipoProduto(models.TextChoices):
    SOFTWARE = "software", "Software"
    SERVICO = "servico", "Serviço"


class TipoProposta(models.TextChoices):
    ST = "ST", "ST — Suporte Técnico"
    SC = "SC", "SC — Suporte Comercial"
    TC = "TC", "TC — Tecnologia"
    RV = "RV", "RV — Software RAVEN"


class Fase(models.TextChoices):
    PRE_VENDAS = "pre_vendas", "Pré-vendas"
    NEGOCIACAO = "negociacao", "Negociação"
    POS_VENDA = "pos_venda", "Pós-venda"
    FECHAMENTO = "fechamento", "Fechamento"


class TipoEtapa(models.TextChoices):
    ABERTA = "aberta", "Aberta"
    GANHA = "ganha", "Ganha"
    PERDIDA = "perdida", "Perdida"


class Temperatura(models.TextChoices):
    """Cadência de follow-up do processo comercial da RSC: define de quantos em quantos dias o lead precisa de contato."""
    MUITO_QUENTE = "muito_quente", "Muito quente"
    QUENTE = "quente", "Quente"
    MORNO = "morno", "Morno"
    FRIO = "frio", "Frio"
    MUITO_FRIO = "muito_frio", "Muito frio"


# dias máximos sem contato em cada faixa (muito quente 2–3 dias, quente 5–7, morno 15–20, frio 35, muito frio 60)
PRAZO_FOLLOWUP_DIAS = {"muito_quente": 3, "quente": 7, "morno": 20, "frio": 35, "muito_frio": 60}


class ConfirmacaoFechamento(models.TextChoices):
    """Regra da RSC: só fecha de verdade com pedido de compra, e-mail formal ou contrato; só então a comissão vale."""
    PEDIDO_COMPRA = "pedido_compra", "Pedido de compra"
    EMAIL_FORMAL = "email_formal", "E-mail formal de aceite"
    CONTRATO = "contrato", "Contrato assinado"


class Origem(models.TextChoices):
    LIGACAO = "ligacao", "Ligação"
    EMAIL = "email", "E-mail"
    LINKEDIN = "linkedin", "LinkedIn"
    WEBINAR = "webinar", "Webinar"
    WORKSHOP = "workshop", "Workshop"
    EVENTO = "evento", "Evento"
    INDICACAO = "indicacao", "Indicação"
    PARCEIRO = "parceiro", "Parceiro"
    SITE = "site", "Site"
    CLIENTE_ATUAL = "cliente_atual", "Cliente atual / pós-venda"
    LISTA = "lista", "Lista"
    GEXCON = "gexcon", "Gexcon"
    LIVE_RAVEN = "live_raven", "Live RAVEN"
    OUTRO = "outro", "Outro"


class MotivoPerda(models.TextChoices):
    PRECO = "preco", "Preço"
    PRAZO = "prazo", "Prazo"
    CONCORRENTE = "concorrente", "Concorrente"
    SEM_ORCAMENTO = "sem_orcamento", "Sem orçamento"
    SEM_RESPOSTA = "sem_resposta", "Sem resposta"
    ESCOPO = "escopo", "Escopo não atendido"
    OUTRO = "outro", "Outro"


class TipoAtividade(models.TextChoices):
    LIGACAO = "ligacao", "Ligação"
    EMAIL = "email", "E-mail"
    WHATSAPP = "whatsapp", "WhatsApp"
    REUNIAO = "reuniao", "Reunião"
    VISITA = "visita", "Visita técnica"
    MATERIAL = "material", "Material enviado"
    FOLLOW_UP = "follow_up", "Follow-up"
    PROPOSTA = "proposta", "Proposta emitida"
    ACOMPANHAMENTO = "acompanhamento", "Acompanhamento de entrega"
    PESQUISA = "pesquisa", "Pesquisa de satisfação enviada"
    PEDIU_PROPOSTA = "pediu_proposta", "Cliente pediu proposta"
    TAREFA = "tarefa", "Tarefa"
    NOTA = "nota", "Anotação"
    MUDANCA_ETAPA = "mudanca_etapa", "Mudança de etapa"


# Tipos que contam como contato com o cliente (para "último contato" e semáforo)
TIPOS_CONTATO = (
    TipoAtividade.LIGACAO,
    TipoAtividade.EMAIL,
    TipoAtividade.WHATSAPP,
    TipoAtividade.REUNIAO,
    TipoAtividade.VISITA,
    TipoAtividade.MATERIAL,
    TipoAtividade.FOLLOW_UP,
    TipoAtividade.PROPOSTA,
    TipoAtividade.ACOMPANHAMENTO,
    TipoAtividade.PESQUISA,
    TipoAtividade.PEDIU_PROPOSTA,
)


class ResultadoAtividade(models.TextChoices):
    # ligação
    ATENDEU = "atendeu", "Atendeu e conversou"
    NAO_ATENDEU = "nao_atendeu", "Não atendeu"
    CAIXA_POSTAL = "caixa_postal", "Caixa postal"
    AGENDOU_REUNIAO = "agendou_reuniao", "Agendou reunião"
    SEM_INTERESSE = "sem_interesse", "Sem interesse"
    # reunião / visita
    AGENDADA = "agendada", "Agendada"
    REALIZADA = "realizada", "Realizada"
    REMARCADA = "remarcada", "Remarcada"
    NAO_COMPARECEU = "nao_compareceu", "Não compareceu"
    # e-mail / WhatsApp
    ENVIADO = "enviado", "Enviado"
    RESPONDIDO = "respondido", "Respondido"


RESULTADOS_POR_TIPO = {
    TipoAtividade.LIGACAO: (
        ResultadoAtividade.ATENDEU,
        ResultadoAtividade.NAO_ATENDEU,
        ResultadoAtividade.CAIXA_POSTAL,
        ResultadoAtividade.AGENDOU_REUNIAO,
        ResultadoAtividade.SEM_INTERESSE,
    ),
    TipoAtividade.REUNIAO: (
        ResultadoAtividade.AGENDADA,
        ResultadoAtividade.REALIZADA,
        ResultadoAtividade.REMARCADA,
        ResultadoAtividade.NAO_COMPARECEU,
    ),
    TipoAtividade.VISITA: (ResultadoAtividade.REALIZADA, ResultadoAtividade.REMARCADA),
    TipoAtividade.EMAIL: (ResultadoAtividade.ENVIADO, ResultadoAtividade.RESPONDIDO),
    TipoAtividade.WHATSAPP: (ResultadoAtividade.ENVIADO, ResultadoAtividade.RESPONDIDO),
}


class StatusAtividade(models.TextChoices):
    """Como nas Atividades do SGI: a fazer → concluída (ou cancelada)."""

    A_FAZER = "a_fazer", "A fazer"
    CONCLUIDA = "concluida", "Concluída"
    CANCELADA = "cancelada", "Cancelada"


class PrioridadeAtividade(models.TextChoices):
    BAIXA = "baixa", "Baixa"
    NORMAL = "normal", "Normal"
    ALTA = "alta", "Alta"
    URGENTE = "urgente", "Urgente"


class OrigemRegistro(models.TextChoices):
    MANUAL = "manual", "Manual"
    OUTLOOK_EMAIL = "outlook_email", "Outlook · e-mail"
    OUTLOOK_AGENDA = "outlook_agenda", "Outlook · agenda"
    SISTEMA = "sistema", "Sistema"
    MIGRACAO = "migracao", "Migração do CRM antigo"


def regiao_da_uf(uf: str) -> str:
    return UF_REGIAO.get((uf or "").upper(), "")


# ------------------------------------------------------------------ cadastros


class Carteira(models.Model):
    nome = models.CharField("Nome", max_length=80, unique=True)
    slug = models.SlugField("Slug", max_length=40, unique=True)
    cor = models.CharField("Cor", max_length=7, default="#0092BF")
    moeda_padrao = models.CharField("Moeda padrão", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    ordem = models.PositiveSmallIntegerField("Ordem", default=0)
    ativa = models.BooleanField("Ativa", default=True)
    cliente_rsc = models.OneToOneField(
        ItemLista,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="carteira_comercial",
        verbose_name="Cliente RSC (CRM antigo)",
        help_text="Liga a carteira ao cliente RSC dos funis antigos.",
    )
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Carteira"
        verbose_name_plural = "Carteiras"
        ordering = ["ordem", "nome"]

    def __str__(self) -> str:
        return self.nome

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # toda carteira tem a sua representada (contrato, câmbio, comissão e meta anual)
        Representada.objects.get_or_create(carteira=self, defaults={"moeda_venda": self.moeda_padrao})


class Produto(models.Model):
    carteira = models.ForeignKey(Carteira, on_delete=models.PROTECT, related_name="produtos")
    nome = models.CharField("Nome", max_length=120)
    tipo = models.CharField("Tipo", max_length=10, choices=TipoProduto.choices, default=TipoProduto.SERVICO)
    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    unidade = models.CharField("Unidade", max_length=40, blank=True, help_text="licença, projeto, unidade industrial, hora…")
    preco_referencia = models.DecimalField("Preço de referência", max_digits=14, decimal_places=2, null=True, blank=True)
    tipo_proposta_padrao = models.CharField(
        "Tipo de proposta padrão", max_length=2, choices=TipoProposta.choices, blank=True
    )
    ativo = models.BooleanField("Ativo", default=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
        ordering = ["carteira__ordem", "nome"]
        constraints = [models.UniqueConstraint(fields=["carteira", "nome"], name="uniq_produto_carteira_nome")]

    def __str__(self) -> str:
        return f"{self.carteira} — {self.nome}"


class VinculoVendedor(models.Model):
    """Quem atende o quê. Base da divisão de metas e da sugestão de responsável."""

    vendedor = models.ForeignKey(Funcionario, on_delete=models.CASCADE, related_name="vinculos_comerciais")
    carteira = models.ForeignKey(Carteira, on_delete=models.CASCADE, null=True, blank=True, related_name="vinculos")
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, null=True, blank=True, related_name="vinculos")
    regioes = models.JSONField("UFs atendidas", default=list, blank=True, help_text="Lista de UFs; vazio = todas.")
    territorio = models.ForeignKey("Territorio", on_delete=models.SET_NULL, null=True, blank=True, related_name="vinculos")
    inicio = models.DateField("Início", default=date.today)
    fim = models.DateField("Fim", null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Vínculo de vendedor"
        verbose_name_plural = "Vínculos de vendedores"
        ordering = ["vendedor__nome", "carteira__ordem"]

    def __str__(self) -> str:
        alvo = self.produto or self.carteira or "todas as carteiras"
        return f"{self.vendedor} · {alvo}"

    def vigente_em(self, dia: date) -> bool:
        return self.inicio <= dia and (self.fim is None or self.fim >= dia)


class Territorio(models.Model):
    """Região de atuação (por UFs e/ou critério livre, como raio de atendimento)."""

    nome = models.CharField("Nome", max_length=80, unique=True)
    ufs = models.JSONField("UFs", default=list, blank=True)
    criterio = models.CharField("Critério", max_length=200, blank=True, help_text="Ex.: raio de 150 km de Curitiba.")
    meta_anual_valor = models.DecimalField("Meta anual do território (R$)", max_digits=14, decimal_places=2, null=True, blank=True)
    ativo = models.BooleanField("Ativo", default=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Território"
        verbose_name_plural = "Territórios"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome


class RegraCambio(models.TextChoices):
    FIXA = "fixa", "Taxa fixa configurável"
    MERCADO = "mercado", "Cotação de mercado (tabela de taxas)"


class Representada(models.Model):
    """A empresa que a RSC representa: contrato, moeda e câmbio, comissão, território e meta anual."""

    carteira = models.OneToOneField(Carteira, on_delete=models.CASCADE, related_name="representada")
    segmento = models.CharField("Segmento", max_length=120, blank=True)
    moeda_venda = models.CharField("Moeda de venda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    regra_cambio = models.CharField("Regra de câmbio", max_length=8, choices=RegraCambio.choices, default=RegraCambio.FIXA)
    taxa_fixa = models.DecimalField(
        "Taxa fixa (R$ por unidade da moeda)", max_digits=8, decimal_places=4, null=True, blank=True,
        help_text="Com regra fixa e taxa preenchida, vale para toda proposta desta representada. Vazio: vale a taxa geral do sistema.",
    )
    comissao_percentual = models.DecimalField("Comissão padrão (%)", max_digits=5, decimal_places=2, default=Decimal("0"))
    contrato_inicio = models.DateField("Contrato: início", null=True, blank=True)
    contrato_fim = models.DateField("Contrato: fim", null=True, blank=True)
    alerta_renovacao_dias = models.PositiveSmallIntegerField("Avisar renovação com (dias)", default=60)
    exclusividade = models.CharField("Território e exclusividade", max_length=300, blank=True, help_text="Região ou critério, ex.: raio de atendimento.")
    territorios = models.ManyToManyField(Territorio, blank=True, related_name="representadas")
    meta_anual_valor = models.DecimalField("Meta anual (R$)", max_digits=14, decimal_places=2, null=True, blank=True)
    meta_anual_unidades = models.PositiveIntegerField("Meta anual (unidades)", null=True, blank=True)
    ativa = models.BooleanField("Ativa", default=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Representada"
        verbose_name_plural = "Representadas"
        ordering = ["carteira__ordem", "carteira__nome"]

    def __str__(self) -> str:
        return self.carteira.nome

    @property
    def nome(self) -> str:
        return self.carteira.nome

    def dias_para_fim_do_contrato(self, hoje: date | None = None) -> int | None:
        return None if not self.contrato_fim else (self.contrato_fim - (hoje or date.today())).days

    def renovacao_proxima(self, hoje: date | None = None) -> bool:
        d = self.dias_para_fim_do_contrato(hoje)
        return d is not None and d <= self.alerta_renovacao_dias


class FaixaComissao(models.Model):
    """Degrau de comissão: vale para vendas a partir do valor indicado (em R$), geral ou de um produto."""

    representada = models.ForeignKey(Representada, on_delete=models.CASCADE, related_name="faixas_comissao")
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, null=True, blank=True, related_name="+")
    a_partir_de_brl = models.DecimalField("Venda a partir de (R$)", max_digits=14, decimal_places=2, default=Decimal("0"))
    percentual = models.DecimalField("Comissão (%)", max_digits=5, decimal_places=2)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Faixa de comissão"
        verbose_name_plural = "Faixas de comissão"
        ordering = ["representada", "produto_id", "a_partir_de_brl"]

    def __str__(self) -> str:
        return f"{self.representada}: {self.percentual}% a partir de R$ {self.a_partir_de_brl}"


class TaxaCambio(models.Model):
    """Cotação em vigor desde a data. A taxa usada em cada venda e proposta fica gravada nelas."""

    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices)
    taxa = models.DecimalField("Taxa (R$)", max_digits=8, decimal_places=4)
    vigencia = models.DateField("Vale desde", default=date.today)
    origem = models.CharField("Origem", max_length=120, blank=True)
    criada_por = models.ForeignKey(Funcionario, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Taxa de câmbio"
        verbose_name_plural = "Taxas de câmbio"
        ordering = ["-vigencia", "moeda"]
        constraints = [models.UniqueConstraint(fields=["moeda", "vigencia"], name="uniq_taxa_moeda_vigencia")]

    def __str__(self) -> str:
        return f"{self.moeda} {self.taxa} desde {self.vigencia:%d/%m/%Y}"


class ParametroComercial(models.Model):
    """Parâmetros do gestor (registro único, pk=1). Toda alteração fica no histórico."""

    taxa_euro = models.DecimalField("Taxa do euro (R$/€)", max_digits=8, decimal_places=4, default=Decimal("6.32"))
    # metas semanais padrão por vendedor
    semaforo_verde_ate_dias = models.PositiveSmallIntegerField("Verde até (dias sem contato)", default=7)
    semaforo_amarelo_ate_dias = models.PositiveSmallIntegerField(
        "Amarelo até (dias sem contato); acima disso, vermelho", default=14
    )
    dias_revisao_oportunidade = models.PositiveSmallIntegerField("Revisão do gestor após (dias sem atividade)", default=30)
    dias_redistribuicao_conta = models.PositiveSmallIntegerField("Redistribuir conta após (dias sem atividade)", default=90)
    desconto_aprovacao_pct = models.DecimalField("Desconto que exige aprovação (%)", max_digits=5, decimal_places=2, default=Decimal("10"))
    custo_hora_cac = models.DecimalField("Custo-hora para o CAC (R$)", max_digits=10, decimal_places=2, default=Decimal("0"))
    meta_contas_alvo_trimestre = models.PositiveSmallIntegerField("Contas-alvo por vendedor e trimestre", default=30)
    exige_aprovacao_proposta = models.BooleanField(
        "Proposta só sai com aprovação do gestor", default=False,
        help_text="Ligado: o vendedor pede aprovação e só o gestor libera o envio do PDF.")
    atualizado_em = models.DateTimeField(auto_now=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Parâmetros comerciais"
        verbose_name_plural = "Parâmetros comerciais"

    def __str__(self) -> str:
        return "Parâmetros comerciais"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def atual(cls) -> "ParametroComercial":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class MetaAtividade(models.Model):
    """Metas de semana e mês por vendedor, com vigência: cada linha vale do mês indicado até a próxima.

    Mudar a meta cria ou altera a linha do mês escolhido; os meses anteriores continuam como eram.
    """

    vigencia = models.DateField("Vale a partir de", unique=True, help_text="Sempre o dia 1 do mês.")
    ligacoes = models.PositiveSmallIntegerField("Ligações por semana", default=40)
    materiais_pct = models.PositiveSmallIntegerField("Materiais enviados (% das ligações)", default=85)
    reunioes = models.PositiveSmallIntegerField("Reuniões agendadas por semana", default=4)
    followups = models.PositiveSmallIntegerField("Follow-ups por semana", default=10)
    propostas_semana = models.PositiveSmallIntegerField("Propostas por semana", default=2)
    propostas_mes = models.PositiveSmallIntegerField("Propostas por mês", default=8)
    noshow_max_pct = models.PositiveSmallIntegerField("No-show máximo (%)", default=20)
    solicitacao_min_pct = models.PositiveSmallIntegerField("Solicitação de proposta mínima (%)", default=35)
    history = HistoricalRecords()

    class Meta:
        ordering = ["-vigencia"]
        verbose_name = "meta de atividade"
        verbose_name_plural = "metas de atividade"

    def __str__(self):
        return f"Metas de atividade desde {self.vigencia:%m/%Y}"

    @classmethod
    def em(cls, dia: date) -> "MetaAtividade":
        """Metas em vigor no dia. Sem nenhuma cadastrada, vale o padrão (não gravado)."""
        return cls.objects.filter(vigencia__lte=dia).order_by("-vigencia").first() or cls(vigencia=dia.replace(day=1))


class EtapaFunil(models.Model):
    carteira = models.ForeignKey(
        Carteira, on_delete=models.CASCADE, null=True, blank=True, related_name="etapas",
        help_text="Vazio = etapa padrão para todas as carteiras.",
    )
    nome = models.CharField("Nome", max_length=80)
    fase = models.CharField("Fase", max_length=12, choices=Fase.choices)
    ordem = models.PositiveSmallIntegerField("Ordem", default=0)
    probabilidade = models.DecimalField("Probabilidade (0–1)", max_digits=4, decimal_places=3, default=Decimal("0"))
    tipo = models.CharField("Tipo", max_length=8, choices=TipoEtapa.choices, default=TipoEtapa.ABERTA)
    descricao = models.TextField("Descrição", blank=True)
    ativa = models.BooleanField("Ativa", default=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Etapa do funil"
        verbose_name_plural = "Etapas do funil"
        ordering = ["ordem", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["carteira", "nome"], name="uniq_etapa_carteira_nome"),
            models.UniqueConstraint(
                fields=["nome"], condition=Q(carteira__isnull=True), name="uniq_etapa_padrao_nome"
            ),
        ]

    def __str__(self) -> str:
        return self.nome

    @classmethod
    def para_carteira(cls, carteira: Carteira | None):
        """Etapas da carteira; sem etapas próprias, as padrão."""
        qs = cls.objects.filter(ativa=True)
        if carteira is not None and qs.filter(carteira=carteira).exists():
            return qs.filter(carteira=carteira)
        return qs.filter(carteira__isnull=True)


# ------------------------------------------------------------------ oportunidades


class OportunidadeQuerySet(models.QuerySet):
    def abertas(self):
        return self.filter(etapa__tipo=TipoEtapa.ABERTA)

    def ganhas(self):
        return self.filter(etapa__tipo=TipoEtapa.GANHA)

    def perdidas(self):
        return self.filter(etapa__tipo=TipoEtapa.PERDIDA)

    def do_ano(self, ano: int | None):
        return self.filter(ano_referencia=ano) if ano else self


class Oportunidade(models.Model):
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, related_name="oportunidades_comerciais")
    contato_principal = models.ForeignKey(
        Contato, on_delete=models.SET_NULL, null=True, blank=True, related_name="oportunidades_comerciais"
    )
    carteira = models.ForeignKey(Carteira, on_delete=models.PROTECT, related_name="oportunidades")
    produto = models.ForeignKey(
        Produto, on_delete=models.SET_NULL, null=True, blank=True, related_name="oportunidades",
        help_text="Quando há um produto só. Com vários, use os itens.",
    )
    responsavel = models.ForeignKey(Funcionario, on_delete=models.PROTECT, related_name="oportunidades_comerciais")
    etapa = models.ForeignKey(EtapaFunil, on_delete=models.PROTECT, related_name="oportunidades")
    titulo = models.CharField("Título", max_length=200)

    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    valor = models.DecimalField("Valor da proposta", max_digits=14, decimal_places=2, default=Decimal("0"))
    valor_final = models.DecimalField(
        "Valor final fechado", max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Obrigatório ao ganhar (já com desconto). É o valor que conta nas metas.",
    )
    valor_brl_no_fechamento = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    taxa_euro_no_fechamento = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    probabilidade = models.DecimalField("Probabilidade (0–1)", max_digits=4, decimal_places=3, null=True, blank=True)

    previsao_fechamento = models.DateField("Previsão de fechamento")
    ano_referencia = models.PositiveSmallIntegerField(
        "Ano", db_index=True, editable=False,
        help_text="Aberta: ano da previsão. Ganha/perdida: ano do desfecho.",
    )
    origem = models.CharField("Origem", max_length=20, choices=Origem.choices, default=Origem.OUTRO)

    proxima_acao = models.CharField("Próxima ação", max_length=200, blank=True)
    proxima_acao_data = models.DateField("Data da próxima ação", null=True, blank=True)

    motivo_perda = models.CharField("Motivo da perda", max_length=20, choices=MotivoPerda.choices, blank=True)
    detalhe_perda = models.TextField("Detalhe da perda", blank=True)
    descartada_pre_vendas = models.BooleanField(
        "Descartada em pré-vendas", default=False,
        help_text="Lead sem oportunidade: conta como perdida, mas fica fora da taxa de ganho.",
    )

    ganha_em = models.DateTimeField("Ganha em", null=True, blank=True)
    perdida_em = models.DateTimeField("Perdida em", null=True, blank=True)
    etapa_desde = models.DateTimeField("Nesta etapa desde", default=timezone.now)
    ultimo_contato = models.DateTimeField("Último contato", null=True, blank=True, db_index=True)
    temperatura = models.CharField("Temperatura", max_length=12, choices=Temperatura.choices, default=Temperatura.MORNO)
    confirmacao_fechamento = models.CharField("Confirmação do fechamento", max_length=14, choices=ConfirmacaoFechamento.choices, blank=True)
    confirmacao_referencia = models.CharField("Nº do pedido, contrato ou data do e-mail", max_length=120, blank=True)
    confirmada_em = models.DateTimeField("Fechamento confirmado em", null=True, blank=True)

    criada_por = models.ForeignKey(
        Funcionario, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    criada_em = models.DateTimeField("Criada em", default=timezone.now, db_index=True)
    atualizada_em = models.DateTimeField("Atualizada em", auto_now=True)

    # migração do CRM antigo
    legado_card = models.OneToOneField(
        CartaoLegado, on_delete=models.SET_NULL, null=True, blank=True, related_name="oportunidade_central",
        verbose_name="Cartão do CRM antigo",
    )
    etapa_legado_nome = models.CharField("Etapa no CRM antigo", max_length=120, blank=True)
    revisar_migracao = models.BooleanField(
        "Migrada a revisar", default=False,
        help_text="Recebeu valores provisórios na migração (próxima ação, previsão ou valor final).",
    )

    objects = OportunidadeQuerySet.as_manager()
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Oportunidade"
        verbose_name_plural = "Oportunidades"
        ordering = ["proxima_acao_data", "-criada_em"]
        indexes = [
            models.Index(fields=["responsavel", "etapa"], name="opp_resp_etapa_idx"),
            models.Index(fields=["carteira", "ano_referencia"], name="opp_carteira_ano_idx"),
            models.Index(fields=["proxima_acao_data"], name="opp_prox_acao_idx"),
            models.Index(fields=["previsao_fechamento"], name="opp_previsao_idx"),
            models.Index(fields=["empresa", "criada_em"], name="opp_empresa_idx"),
        ]

    def __str__(self) -> str:
        return self.titulo

    # ----- estado
    @property
    def aberta(self) -> bool:
        return self.etapa.tipo == TipoEtapa.ABERTA

    @property
    def ganha(self) -> bool:
        return self.etapa.tipo == TipoEtapa.GANHA

    @property
    def perdida(self) -> bool:
        return self.etapa.tipo == TipoEtapa.PERDIDA

    @property
    def probabilidade_efetiva(self) -> Decimal:
        if self.probabilidade is not None:
            return self.probabilidade
        return self.etapa.probabilidade

    @property
    def valor_negocio(self) -> Decimal:
        """Ganha: valor final (com desconto). Senão: valor da proposta."""
        if self.ganha and self.valor_final is not None:
            return self.valor_final
        return self.valor or Decimal("0")

    def valor_brl(self, taxa: Decimal | None = None) -> Decimal:
        """Em reais pela taxa vigente (ganha: pela taxa congelada no fechamento)."""
        if self.ganha and self.valor_brl_no_fechamento is not None:
            return self.valor_brl_no_fechamento
        if self.moeda == Moeda.EUR:
            taxa = taxa if taxa is not None else ParametroComercial.atual().taxa_euro
            return (self.valor_negocio * taxa).quantize(Decimal("0.01"))
        return self.valor_negocio

    def calcular_ano_referencia(self) -> int:
        if self.etapa_id and self.etapa.tipo == TipoEtapa.GANHA and self.ganha_em:
            return timezone.localtime(self.ganha_em).year
        if self.etapa_id and self.etapa.tipo == TipoEtapa.PERDIDA and self.perdida_em:
            return timezone.localtime(self.perdida_em).year
        if self.previsao_fechamento:
            return self.previsao_fechamento.year
        return timezone.localdate().year

    # ----- regras do servidor (seção 8)
    def clean(self):
        erros = {}
        if not self.etapa_id:
            raise ValidationError({"etapa": "Escolha a etapa."})
        if not self.previsao_fechamento:
            erros["previsao_fechamento"] = "Informe a previsão de fechamento."
        tipo = self.etapa.tipo
        if tipo == TipoEtapa.ABERTA:
            if not (self.proxima_acao or "").strip():
                erros["proxima_acao"] = "Oportunidade aberta precisa de próxima ação."
            if not self.proxima_acao_data:
                erros["proxima_acao_data"] = "Informe a data da próxima ação."
        if tipo == TipoEtapa.PERDIDA and not self.motivo_perda:
            erros["motivo_perda"] = "Informe o motivo da perda."
        if tipo == TipoEtapa.GANHA and self.valor_final is None:
            erros["valor_final"] = "Informe o valor final fechado (com desconto)."
        if self.etapa.carteira_id and self.carteira_id and self.etapa.carteira_id != self.carteira_id:
            erros["etapa"] = "Esta etapa é de outra carteira."
        if erros:
            raise ValidationError(erros)

    def save(self, *args, **kwargs):
        if not self.titulo and self.empresa_id:
            self.titulo = self.empresa.nome_curto or self.empresa.nome
        self.ano_referencia = self.calcular_ano_referencia()
        super().save(*args, **kwargs)


class ItemOportunidade(models.Model):
    oportunidade = models.ForeignKey(Oportunidade, on_delete=models.CASCADE, related_name="itens")
    produto = models.ForeignKey(Produto, on_delete=models.PROTECT, related_name="itens_oportunidade")
    quantidade = models.DecimalField("Quantidade", max_digits=10, decimal_places=2, default=Decimal("1"))
    valor_unitario = models.DecimalField("Valor unitário", max_digits=14, decimal_places=2, default=Decimal("0"))
    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)

    class Meta:
        verbose_name = "Item da oportunidade"
        verbose_name_plural = "Itens da oportunidade"

    def __str__(self) -> str:
        return f"{self.produto} × {self.quantidade}"

    @property
    def total(self) -> Decimal:
        return (self.quantidade * self.valor_unitario).quantize(Decimal("0.01"))


# ------------------------------------------------------------------ atividades


class AtividadeComercial(models.Model):
    """Atividade comercial: funciona como as Atividades do SGI (a fazer → concluída),
    com o resultado comercial registrado na conclusão."""

    tipo = models.CharField("Tipo", max_length=20, choices=TipoAtividade.choices)
    titulo = models.CharField("Título", max_length=200, blank=True)
    status = models.CharField(
        "Status", max_length=10, choices=StatusAtividade.choices, default=StatusAtividade.CONCLUIDA, db_index=True
    )
    prioridade = models.CharField(
        "Prioridade", max_length=8, choices=PrioridadeAtividade.choices, default=PrioridadeAtividade.NORMAL
    )
    resultado = models.CharField("Resultado", max_length=20, choices=ResultadoAtividade.choices, blank=True)
    material_enviado = models.BooleanField("Material enviado", default=False)

    data_prevista = models.DateField("Data prevista", null=True, blank=True, db_index=True)
    hora_prevista = models.TimeField("Hora prevista", null=True, blank=True)
    data_hora = models.DateTimeField("Realizada em", null=True, blank=True, db_index=True)
    duracao_min = models.PositiveIntegerField("Duração (min)", null=True, blank=True)

    empresa = models.ForeignKey(
        Empresa, on_delete=models.CASCADE, null=True, blank=True, related_name="atividades_comerciais"
    )
    contato = models.ForeignKey(
        Contato, on_delete=models.SET_NULL, null=True, blank=True, related_name="atividades_comerciais"
    )
    oportunidade = models.ForeignKey(
        Oportunidade, on_delete=models.CASCADE, null=True, blank=True, related_name="atividades"
    )
    vendedor = models.ForeignKey(Funcionario, on_delete=models.PROTECT, related_name="atividades_comerciais")
    criado_por = models.ForeignKey(Funcionario, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    anotacao = models.TextField("Anotação", blank=True)
    origem_registro = models.CharField(
        "Origem do registro", max_length=16, choices=OrigemRegistro.choices, default=OrigemRegistro.MANUAL
    )
    id_externo = models.CharField("ID externo (Graph)", max_length=255, null=True, blank=True, unique=True)
    atividade_origem = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="atividades_geradas"
    )
    concluida_em = models.DateTimeField("Concluída em", null=True, blank=True)
    criado_em = models.DateTimeField("Criada em", default=timezone.now)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Atividade comercial"
        verbose_name_plural = "Atividades comerciais"
        ordering = ["-data_hora", "data_prevista", "-criado_em"]
        indexes = [
            models.Index(fields=["vendedor", "data_hora"], name="atv_vendedor_data_idx"),
            models.Index(fields=["vendedor", "status", "data_prevista"], name="atv_vendedor_fila_idx"),
            models.Index(fields=["oportunidade", "data_hora"], name="atv_opp_data_idx"),
            models.Index(fields=["empresa", "data_hora"], name="atv_empresa_data_idx"),
            models.Index(fields=["tipo", "data_hora"], name="atv_tipo_data_idx"),
        ]

    def __str__(self) -> str:
        return self.titulo or self.get_tipo_display()

    @property
    def conta_como_contato(self) -> bool:
        return self.tipo in TIPOS_CONTATO and self.status == StatusAtividade.CONCLUIDA

    def clean(self):
        erros = {}
        validos = RESULTADOS_POR_TIPO.get(self.tipo)
        if self.resultado and validos is not None and self.resultado not in validos:
            erros["resultado"] = "Resultado não combina com o tipo de atividade."
        if self.status == StatusAtividade.A_FAZER and not self.data_prevista:
            erros["data_prevista"] = "Atividade a fazer precisa de data prevista."
        if erros:
            raise ValidationError(erros)


class RegraMeta(models.TextChoices):
    E = "e", "Quantidade e valor"
    OU = "ou", "Quantidade ou valor"
    SO_VALOR = "valor", "Só valor"


class Meta(models.Model):
    """Meta anual de valor de venda (valor final fechado) por carteira/produto."""

    ano = models.PositiveSmallIntegerField("Ano", db_index=True)
    rotulo = models.CharField("Rótulo", max_length=120)
    carteira = models.ForeignKey(Carteira, on_delete=models.PROTECT, related_name="metas")
    produto = models.ForeignKey(
        Produto, on_delete=models.PROTECT, null=True, blank=True, related_name="metas",
        help_text="Vazio = a carteira inteira.",
    )
    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    valor = models.DecimalField("Valor da meta", max_digits=14, decimal_places=2)
    quantidade = models.PositiveIntegerField("Quantidade", null=True, blank=True)
    quantidade_rotulo = models.CharField("O que conta", max_length=60, blank=True)
    regra = models.CharField("Regra", max_length=5, choices=RegraMeta.choices, default=RegraMeta.SO_VALOR)
    ordem = models.PositiveSmallIntegerField("Ordem", default=0)
    history = HistoricalRecords()

    class Meta:
        ordering = ["ano", "ordem", "id"]
        verbose_name = "meta anual"
        verbose_name_plural = "metas anuais"

    def __str__(self):
        return f"{self.ano} · {self.rotulo}"


class DesdobramentoMeta(models.Model):
    """Parte (%) de cada vendedor numa meta anual. A soma por meta deve dar 100."""

    meta = models.ForeignKey(Meta, on_delete=models.CASCADE, related_name="partes")
    vendedor = models.ForeignKey(Funcionario, on_delete=models.CASCADE, related_name="partes_meta")
    percentual = models.DecimalField("Parte (%)", max_digits=5, decimal_places=2)
    history = HistoricalRecords()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["meta", "vendedor"], name="uniq_parte_meta_vendedor")]
        verbose_name = "desdobramento de meta"
        verbose_name_plural = "desdobramentos de meta"

    def __str__(self):
        return f"{self.meta} · {self.vendedor} · {self.percentual}%"


class StatusProposta(models.TextChoices):
    ELABORACAO = "elaboracao", "Em elaboração"
    EMITIDA = "emitida", "Emitida"
    APROVACAO = "aprovacao", "Aguardando aprovação"
    ENVIADA = "enviada", "Enviada"
    ACEITA = "aceita", "Aceita"
    RECUSADA = "recusada", "Recusada"
    CANCELADA = "cancelada", "Cancelada"


class ContadorProposta(models.Model):
    """Último sequencial usado em cada ano. Uma linha por ano, travada na hora de numerar."""

    ano = models.PositiveSmallIntegerField(primary_key=True)
    ultimo = models.PositiveIntegerField(default=0)


class Proposta(models.Model):
    """Proposta aberta na Central. O número nasce na abertura e nunca é reaproveitado."""

    oportunidade = models.ForeignKey(Oportunidade, on_delete=models.PROTECT, related_name="propostas")
    codigo = models.CharField("Código", max_length=20, unique=True, editable=False)
    tipo_proposta = models.CharField("Tipo", max_length=2, choices=TipoProposta.choices)
    ano = models.PositiveSmallIntegerField(editable=False)
    sequencial_ano = models.PositiveIntegerField(editable=False)
    servico = models.CharField("Serviço", max_length=160, blank=True)
    titulo = models.CharField("Título", max_length=300, editable=False)
    revisao = models.PositiveSmallIntegerField("Revisão", default=0)
    status = models.CharField("Status", max_length=12, choices=StatusProposta.choices, default=StatusProposta.ELABORACAO)
    moeda = models.CharField("Moeda", max_length=3, choices=Moeda.choices, default=Moeda.BRL)
    taxa_cambio = models.DecimalField("Taxa de câmbio usada (R$)", max_digits=8, decimal_places=4, null=True, blank=True, editable=False)
    aprovada_por = models.ForeignKey(Funcionario, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    aprovada_em = models.DateTimeField("Aprovada em", null=True, blank=True)
    nome_arquivo = models.CharField("Arquivo", max_length=200, blank=True)
    arquivo = models.BinaryField("Arquivo anexado", null=True, blank=True)
    emitida_por = models.ForeignKey(Funcionario, on_delete=models.SET_NULL, null=True, related_name="+")
    criada_em = models.DateTimeField(default=timezone.now)
    history = HistoricalRecords(excluded_fields=["arquivo"])

    class Meta:
        constraints = [models.UniqueConstraint(fields=["ano", "sequencial_ano"], name="uniq_proposta_ano_seq")]
        ordering = ["-ano", "-sequencial_ano"]

    def __str__(self):
        return self.titulo

    @property
    def pasta(self) -> str:
        """Caminho lógico para arquivar o PDF: Comercial/Propostas/ano/cliente/número."""
        e = self.oportunidade.empresa
        nome = re.sub(r'[\\/:*?"<>|]', "-", e.nome_curto or e.nome).strip()
        return f"Comercial/Propostas/{self.ano}/{nome}/{self.codigo}"


class StatusComissao(models.TextChoices):
    ACUMULADA = "acumulada", "Acumulada (a pagar)"
    PAGA = "paga", "Paga"


class Comissao(models.Model):
    """Nasce quando a venda está ganha E o fechamento confirmado. Paga ou acumulada, por vendedor e representada."""

    oportunidade = models.OneToOneField(Oportunidade, on_delete=models.PROTECT, related_name="comissao")
    vendedor = models.ForeignKey(Funcionario, on_delete=models.PROTECT, related_name="comissoes")
    representada = models.ForeignKey(Representada, on_delete=models.PROTECT, related_name="comissoes")
    base_brl = models.DecimalField("Base (valor fechado em R$)", max_digits=14, decimal_places=2)
    percentual = models.DecimalField("Comissão (%)", max_digits=5, decimal_places=2)
    valor_brl = models.DecimalField("Comissão (R$)", max_digits=14, decimal_places=2)
    status = models.CharField("Status", max_length=10, choices=StatusComissao.choices, default=StatusComissao.ACUMULADA)
    apurada_em = models.DateTimeField(default=timezone.now)
    paga_em = models.DateField("Paga em", null=True, blank=True)
    paga_por = models.ForeignKey(Funcionario, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Comissão"
        verbose_name_plural = "Comissões"
        ordering = ["-apurada_em"]

    def __str__(self) -> str:
        return f"{self.vendedor} · {self.oportunidade} · R$ {self.valor_brl}"


class StatusOS(models.TextChoices):
    ABERTA = "aberta", "Aberta"
    CONCLUIDA = "concluida", "Entrega concluída"


class OrdemServico(models.Model):
    """OS para a equipe técnica, aberta sozinha quando a venda é ganha."""

    oportunidade = models.OneToOneField(Oportunidade, on_delete=models.PROTECT, related_name="ordem_servico")
    numero = models.CharField("Número", max_length=30, unique=True, editable=False)
    descricao = models.CharField("Escopo", max_length=300, blank=True)
    status = models.CharField("Status", max_length=10, choices=StatusOS.choices, default=StatusOS.ABERTA)
    aberta_em = models.DateTimeField(default=timezone.now)
    concluida_em = models.DateTimeField(null=True, blank=True)
    history = HistoricalRecords()

    class Meta:
        verbose_name = "Ordem de serviço"
        verbose_name_plural = "Ordens de serviço"
        ordering = ["-aberta_em"]

    def __str__(self) -> str:
        return self.numero


class AvisoFaturamento(models.Model):
    """Aviso ao Financeiro de que a venda está liberada para faturar (o Financeiro só lê; nada é gravado nele)."""

    oportunidade = models.OneToOneField(Oportunidade, on_delete=models.PROTECT, related_name="aviso_faturamento")
    criado_em = models.DateTimeField(default=timezone.now)
    visto_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Aviso de faturamento"
        verbose_name_plural = "Avisos de faturamento"
        ordering = ["-criado_em"]
