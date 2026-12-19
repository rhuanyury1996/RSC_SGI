# Central Comercial — mapeamento do que existe hoje (Fase 0)

Levantado em 19/12/2026 a partir do código em `main` (commit `4cbb6da`) e da base local.
A base local **não** reflete a produção (tem 1 empresa, 2 cartões e funis só de DPR e OTILINE);
os números de produção precisam ser conferidos num dump (ver DUVIDAS.md, D-01).

## 1. Stack e ambiente

| Item | Situação |
|---|---|
| Framework | Django 6.1, Python 3.13 |
| Banco | PostgreSQL (local: Postgres 18 em `.pgdata`, porta 5433; produção: `DATABASE_URL`) |
| Deploy declarado no repositório | Render (`render.yaml`, `build.sh`, plano free, disco efêmero) |
| Deploy observado | `https://3-128-90-127.nip.io/` (IP da AWS, us-east-2) — **não há** arquivo de EC2/systemd/nginx no repositório |
| Fila / agendador | **Nenhum** (sem Celery, django-q, APScheduler ou cron no repositório). Tarefas hoje são comandos de gestão disparados manualmente ou por webhook (Apps Script do Gmail) |
| Front-end | Templates Django + CSS próprio (`static/css/sgi.css`) + JS puro. **Sem HTMX.** Chart.js 4 via CDN só em Apontamentos |
| Auditoria | Nenhuma biblioteca. Há históricos próprios em JSON (`historico_status`, `historico_edicoes`) e `HistoricoOportunidade` |
| Arquivos | Propostas gravadas no banco (`BinaryField`) por causa do disco efêmero — padrão a seguir |
| Testes | Runner do Django (`manage.py test`). `crm/tests.py` vazio; `orcamentos/tests.py` e `tests_raven.py` têm cobertura |
| Grupos Django | Nenhum cadastrado |

## 2. Permissões atuais

- `funcionarios/acessos.py` → `AcessoModuloMiddleware`: cada `Funcionario` tem `acesso_<modulo>` (editar / ver / nenhum) por prefixo de URL.
  - `comercial` = `/comercial/`, `orcamentos` = `/orcamentos/`.
  - Superusuário passa direto (exceto Financeiro). CEO = `CEO_USERNAME` (rfloriano).
  - Hoje **todos os 6 funcionários** têm `acesso_comercial = editar` (Augusto, Denise, Eduard, Jordan, Leonardo, Rhuan).
- `orcamentos/permissions.py`: qualquer funcionário ativo emite; gerente/sócio/supervisor/staff editam tabelas de preço.
- Os models usam **`Funcionario`** (não `User`) como responsável/autor em todo o SGI.

## 3. Models do comercial (`crm`)

| Model | Papel hoje | Observações |
|---|---|---|
| `ItemLista` (tipo `nicho_mercadologico` / `clientes_rsc`) | Nichos e "clientes RSC" (CRITEQ, DPR Engenharia, OTILINE, RAVEN, RSC) | O "cliente RSC" é o que a especificação chama de **carteira** |
| `Empresa` | Conta | Já tem `nicho`, `cidade`, `estado` (UF), CNPJ, endereço, `nome_curto`, `clientes_rsc` (M2M de visibilidade) |
| `Contato` | Pessoa | Já tem `email`, telefones, `cargo`, `principal`, `responsavel` (Funcionario) |
| `Funil` | Um por cliente RSC × subfunil (`pre_vendas`, `negociacoes`, `pos_vendas`) | Constraint única cliente+tipo. IDs 1–19 em produção |
| `EtapaFunil` | Etapas por funil (nome + ordem) | Nomes fixos por tipo em `crm/services.py:ETAPAS_POR_TIPO` |
| `Oportunidade` (cartão) | Cartão do kanban | `valor`, `valor_final_fechado`, `responsavel`, `origem`, `proxima_acao`, `data_retorno`, `data_contato_follow_up`, `etapa_desde`, comissão, custos, ATC/PSC… |
| `HistoricoOportunidade` | Linha do tempo do cartão | criado / etapa / nota / atualizado, com autor |
| `GmailVinculo` | OAuth Gmail por usuário | Usado pela prospecção automática por e-mail |

Etapas atuais por subfunil:

- **Pré-vendas:** Captura → 1º Contato → Retornar contato → Envio de material | Reunião → Follow Up → Sem oportunidade / Concluído
- **Negociações:** Oportunidade confirmada → Elaborando proposta → Proposta enviada → Follow Up → Aguardando desfecho → Proposta Perdida / Proposta Ganha
- **Pós-vendas:** Acompanhando serviço → Serviço finalizado → Pós-venda finalizado → Upsell → Renovação

Comportamentos que importam para a migração:

- "Concluído" em pré-vendas **move o mesmo cartão** para Negociações (não duplica).
- "Proposta Ganha" **cria um cartão filho** em Pós-vendas (`oportunidade_pai`) com o mesmo valor. Somar todos os cartões conta o negócio duas vezes.
- O pipeline atual (`soma_pipeline_qs`, `funis_com_contagens`) soma **todos** os cartões, inclusive ganhos e perdidos — é a origem do problema da Brasilata na CRITEQ.

## 4. Orçamentos (`orcamentos`)

| Model | Arquivo gerado | Moeda | Ligação com o CRM |
|---|---|---|---|
| `Orcamento` (GEXCON) | `.docx` (python-docx, modelo oficial) | euro (implícito; não há campo `moeda`) | FK `empresa`, `contato` |
| `OrcamentoRaven` | **`.html`** (não .docx) | real | FK `empresa`, `contato` |

- Numeração `AAMMDD-n` **compartilhada** entre GEXCON e RAVEN (`proximo_sequencial`).
- Status: emitida, enviada, aceita, recusada; histórico em JSON.
- Nenhum dos dois tem FK para oportunidade.
- Tabelas de preço por ano (`TabelaParametros`, `TabelaRaven`) com seed no `build.sh`.

## 5. Rotas atuais do comercial

`/comercial/` (crm.urls): `''` hub · `empresas/` · `empresas/cnpj/` · `empresas/<pk>/` · `contatos/` · `contatos/<pk>/` · `importar/` · `funis/` · `funis/<pk>/` · `funis/<pk>/mover/` · `listas/` · `api/prospeccao-email/` (webhook com token) · `api/sincronizar-gmail/` (webhook) · `gmail/conectar|callback|adiar|desconectar/`

`/orcamentos/` (orcamentos.urls): `''` · `novo/` · `<pk>/download/` · `<pk>/status/` · `parametros/` · `parametros/<ano>/` · `empresas/<id>/contatos/` · `raven/…` (mesma estrutura + `raven/<pk>/login/`)

## 6. Layout

- `templates/base.html`: topbar azul com atalhos, sidebar branca em grupos `<details class="nav-group">`. Grupo "Área Comercial" lista Visão geral, Empresas, Contatos, Listas, Orçamentos GEXCON/RAVEN e a árvore de funis por cliente (`crm.context_processors.funis_nav`).
- Context processors globais: `colaborador` (expõe `pode_ver`/`pode_editar`), `funis_nav`, `gmail_vinculo` (pop-up do Gmail), `topbar`.

## 7. Recursos reaproveitáveis

- Busca de CNPJ na Receita: `crm/cnpj.py` + `templates/crm/_empresa_cnpj_js.html`.
- Feriados: `apontamentos.services.feriados_nacionais / feriados_no_periodo` (nacionais calculados) e eventos `FERIADO` no calendário.
- Formatação em pt-BR: `crm/templatetags/crm_format.py`.
- Kanban com arrastar e soltar: `templates/crm/_kanban_board_js.html`.
- Importação de empresas/contatos por planilha: `crm/importacao.py`.
- OAuth por usuário com tokens no banco: `GmailVinculo` / `GoogleCalendarConta` (modelo para a `ContaMicrosoft`, mas hoje os tokens **não** são criptografados).
