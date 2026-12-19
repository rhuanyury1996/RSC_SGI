# Central Comercial — plano de implementação (Fase 0)

> Status: **aprovado em 19/12/2026, com os ajustes abaixo.** Fase 1 liberada.
> Base: especificação `PROMPT-Central-Comercial-SGI.md`, mapeamento em `MAPEAMENTO-ATUAL.md`, dúvidas em `DUVIDAS.md`.

## 0. Ajustes da revisão (19/12/2026) — prevalecem sobre o resto deste documento

| Item | Seu ajuste | Como fica |
|---|---|---|
| A1 | "Trazer tudo para a área comercial e separar as oportunidades por ano." | Empresas, contatos, listas, funis e orçamentos passam a viver dentro da Central (o `crm` vira só a camada de dados de Empresa/Contato). A oportunidade ganha `ano_referencia`, indexado: ano da previsão de fechamento enquanto aberta, ano em que foi ganha ou perdida depois. Carteira, Meu dia e painéis têm seletor de ano (padrão: ano corrente). |
| A2 | "Acesso só para rfloriano, Jmetzner e o novo usuário Boliveira." | Gestor: rfloriano. Vendedores: Jmetzner e Boliveira. A migração inclui quem já existe; o comando `configurar_acesso_comercial` inclui o Boliveira depois que ele for criado no admin. Mais ninguém entra, nem superusuário. |
| A3 | "Integração com o MS 365, pois migramos." | O Outlook/MS 365 substitui o Gmail. As rotas e o pop-up do Gmail continuam só até a Fase 7; na Fase 7 a prospecção por e-mail passa a ler o Outlook e o código do Gmail é desligado (substitui o padrão da D-13). |
| A7 (revisado) | "As atividades do comercial serão como as atividades do SGI" → esclarecido: **a aba Atividades é a mesma do SGI** (mesma tela e mesmos dados, `AtividadeDiaria`). | As tarefas comerciais (próxima ação, follow-up, passo de cadência, reunião a fazer) são `AtividadeDiaria` do SGI, com dois vínculos novos e opcionais: empresa e oportunidade (migração no app `atividades`, integração explícita). Status, prioridade, subtarefas, tempo e Eisenhower são os do SGI. A Central mostra a mesma lista filtrada pelo comercial, e a tarefa aparece igual na aba Atividades do SGI. O **registro do que aconteceu** (ligação atendida, reunião realizada, material enviado) continua em `AtividadeComercial`, só com atividades já realizadas, porque as metas e o funil precisam de resultado e a tarefa do SGI não tem esse campo; concluir uma tarefa comercial abre esse registro. Agendamentos automáticos rodam quando alguém abre a Central (no máximo a cada 10 min) e também por comando, sem cron. |
| A10 | "O valor final, pois sempre damos desconto." | Oportunidade ganha exige **valor final fechado**. Metas, vendas, CAC e ticket médio usam o valor final; o valor da proposta fica só como referência. Na migração, ganhas sem valor final usam o valor do cartão e entram em "Migradas a revisar". |
| D-02 | "Usamos AWS; o deploy ocorre a cada commit." | Todo o trabalho fica numa branch (`central-comercial/fase-N`) e só vai para a `main` com o seu ok, porque o merge publica e roda as migrações em produção. |


## 1. Decisões de arquitetura

### 1.1 Um app novo, `comercial`, ao lado do `crm`

- **Criar** o app `comercial` (Central Comercial) com os models novos, as telas, os serviços de KPI/metas e a integração Outlook.
- **Estender** (não duplicar) `crm.Empresa` e `crm.Contato`: eles continuam no app `crm` e ganham os campos novos. Orçamentos GEXCON e RAVEN continuam em `orcamentos` e ganham a FK para a oportunidade nova.
- **Manter em modo leitura** `crm.Funil`, `crm.EtapaFunil`, `crm.Oportunidade` e `crm.HistoricoOportunidade` até você validar (seção 5 da especificação). A oportunidade nova é `comercial.Oportunidade` (mesmo nome, outro app; sem conflito no Django).

Por que não evoluir o `crm.Oportunidade` no lugar: ele é preso a `Funil` (cliente × subfunil), mistura pós-venda como cartão filho (que duplica o valor) e carrega dezenas de campos de etapa do Pipefy. A especificação pede conversão com conferência antes/depois e tabelas antigas preservadas — isso só é seguro com tabelas novas.

### 1.2 Usuário: `Funcionario` nas FKs, `User` nos grupos

O SGI inteiro usa `Funcionario` como responsável/autor. Vou seguir isso (`vendedor`, `responsavel`, `dono` → FK `Funcionario`). Grupos e permissões ficam no `User` vinculado (`funcionario.usuario`).

### 1.3 Roteamento e feature flag

- Variável de ambiente `CENTRAL_COMERCIAL_ATIVA` (padrão `False`) lida em `settings.py`.
- **Flag desligada:** tudo como hoje. As rotas novas ficam disponíveis só em `/comercial/central/…` para o gestor testar em produção sem afetar ninguém.
- **Flag ligada:** `comercial.urls` passa a responder em `/comercial/` (incluído **antes** de `crm.urls`, então rotas iguais são assumidas pela Central) e:

| URL antiga | Com a flag ligada |
|---|---|
| `/comercial/` | Meu dia |
| `/comercial/funis/` e `/comercial/funis/<id>/` | redireciona para `/comercial/carteira/?carteira=<slug>` (com filtro de fase do subfunil) |
| `/comercial/empresas/`, `/comercial/empresas/<pk>/` | Empresas da Central (lista e ficha) |
| `/comercial/contatos/`, `/comercial/contatos/<pk>/` | Contatos da Central |
| `/comercial/listas/` | redireciona para Configurações › Segmentos (gestor) |
| `/orcamentos/` e `/orcamentos/raven/` | redirecionam para `/comercial/orcamentos/?modelo=gexcon` / `raven` |
| `/orcamentos/novo/`, `/raven/novo/` etc. | continuam funcionando (o montador da Central reaproveita as mesmas views, agora exigindo oportunidade) |
| `/comercial/api/*` e `/comercial/gmail/*` | **inalterados** (webhooks com token; ficam fora da checagem de grupo) |

- `name=` das rotas antigas é preservado, para nenhum `{% url %}` quebrar.
- Menu do SGI: com a flag ligada, o grupo "Área Comercial" vira um único link "Área Comercial" → `/comercial/`; a árvore de funis sai do menu.

### 1.4 Layout próprio

`templates/comercial/base_central.html` herda a identidade do SGI (mesmo `sgi.css`, mesma topbar em degradê) mas com sidebar própria: Meu dia, Carteira, Empresas, Contatos, Prospecção, Orçamentos, Metas, Painel do gestor*, Eventos, Automações, Configurações* (*só gestor) e "← Voltar ao SGI". No cabeçalho: botão "Registrar atividade" (modal) e seletor "Ver como" (só gestor). CSS em `static/css/comercial.css`, JS em `static/js/comercial/*.js`, sem framework. Página de erro própria (403/404/500) dentro do layout da Central.

**Sem HTMX hoje no projeto:** usarei `fetch` + fragmentos HTML renderizados no servidor (mesmo padrão do kanban atual). Não vou introduzir HTMX nem SPA. Gráficos: SVG gerado no template (leve) e Chart.js via CDN só onde já faz sentido (séries de 8 semanas), igual Apontamentos.

### 1.5 Permissões

- Grupos `Comercial – Gestor` e `Comercial – Vendedor`, criados por migração de dados (Rhuan → Gestor, Jordan → Vendedor).
- `comercial/permissoes.py`: `eh_gestor(user)`, `eh_vendedor(user)`, `pode_editar(user, obj)`; decorators `@central_required`, `@gestor_required` e mixin equivalente. **Toda** view e endpoint da Central usa um deles; fora dos grupos → 403 (página amigável).
- Vendedor: edita o que é dele (`responsavel`/`dono`/`vendedor`), lê o resto; vê só as próprias metas. Gestor: tudo.
- O middleware atual (`acesso_comercial`) continua valendo por cima; a checagem por grupo é adicional. Superusuário **não** ganha acesso automático (ver D-04).
- Teste automatizado percorre `get_resolver()` e garante 403 em **todas** as rotas `/comercial/` para usuário fora dos grupos (exceto webhooks com token).

### 1.6 Auditoria

Adicionar `django-simple-history` (nova dependência) em: Oportunidade, Meta, Orcamento (camada comum), ParametroComercial, VinculoVendedor, Carteira, Produto, EtapaFunil. Middleware `HistoryRequestMiddleware` para registrar o autor. Uma tela "Histórico" na ficha da oportunidade e em Configurações.

### 1.7 Tarefas agendadas

Sem fila no projeto. Proposta (mais simples para o ambiente atual):

- Um comando `python manage.py comercial_tarefas` idempotente que roda os jobs vencidos (sincronizar Outlook, gerar tarefas de cadência/evento, alertas de 30/90 dias, resumos 7h30/segunda 8h), controlando a última execução de cada job numa tabela `ExecucaoTarefa`.
- Disparado a cada 10 min por **cron/systemd timer** no servidor (se for EC2) ou **Render Cron Job** (se for Render; exige plano pago). Ver D-02.
- Sem dependência nova. Se no futuro houver volume, troca-se por django-q2 sem mudar a lógica (os jobs são funções puras).

### 1.8 Moeda e formatação

- `ParametroComercial` (singleton com histórico): `taxa_euro = 6.32`, metas padrão, semáforos 7/14, limite de desconto, custo-hora do CAC, dias de alerta 30/90.
- `valor_brl` **sempre calculado** (`valor × taxa vigente` para EUR) por anotação no ORM, nunca gravado — exceto `valor_brl_no_fechamento` ao ganhar.
- Filtros de template `brl` e `eur` (`R$ 1.234.567,89`, `€ 22.575,00`) num único lugar (`comercial/templatetags/comercial_fmt.py`), reaproveitando o que já existe em `crm_format`.

## 2. Models

### 2.1 Alterados (app `crm`)

**Empresa** (+ campos, todos opcionais/nulos — migração só de esquema, sem perder nada):
`dono` (FK Funcionario), `status` (prospect / cliente_ativo / inativo, padrão prospect), `potencial` (A/B/C), `regiao` (calculada da UF no `save`), `codigo_ibge_municipio`, `carteiras_interesse` (M2M comercial.Carteira), `conta_alvo` (bool), `trimestre_alvo` (ex.: `2027T1`), `atualizado_em`. `segmento` = o `nicho` existente (só rótulo novo na interface).

**Contato** (+): `papel_compra` (choices), `linkedin`. `email`, `principal` e telefones já existem. `ultimo_contato` calculado por anotação (`Max` das atividades), não gravado.

**Orcamento / OrcamentoRaven** (+): `oportunidade` (FK nula para os antigos; obrigatória no formulário novo), `dado_teste` (bool), `moeda` no GEXCON (padrão EUR).

### 2.2 Novos (app `comercial`)

| Fase | Model | Notas |
|---|---|---|
| 1 | `Carteira` | nome, slug, cor, moeda_padrao, ativa, `cliente_rsc` (FK opcional ao `ItemLista` antigo, para a migração e os redirecionamentos) |
| 1 | `Produto` | carteira, nome, tipo, moeda, unidade, preco_referencia, ativo |
| 1 | `VinculoVendedor` | vendedor, carteira?, produto?, regioes (JSON de UFs), inicio, fim |
| 1 | `ParametroComercial` | singleton |
| 1 | `EtapaFunil` | carteira? (nulo = padrão), nome, fase, ordem, probabilidade, tipo (aberta/ganha/perdida), descricao |
| 1 | `Oportunidade` | campos da seção 4.3 + `legado_card` (FK única ao `crm.Oportunidade`, para auditoria da migração) + `etapa_desde`, `etapa_legado_nome` |
| 1 | `ItemOportunidade` | oportunidade, produto, quantidade, valor_unitario, moeda |
| 1 | `AtividadeComercial` | seção 4.4; `id_externo` único (nulo permitido); índices (vendedor, data_hora), (oportunidade, data_hora), (empresa, data_hora), (tipo, data_hora) |
| 1 | `ExecucaoTarefa` | controle do agendador |
| 3 | `Meta`, `DesdobramentoMeta` | seção 4.7; histórico de redistribuição |
| 4 | `Proposta` (camada comum de orçamento), `ItemProposta`, `RevisaoProposta`, `SolicitacaoDesconto` | `Proposta` aponta para um `Orcamento` GEXCON, um `OrcamentoRaven` **ou** guarda o genérico; a lista unificada lê só dela |
| 6 | `InvestimentoMapeado`, `Cadencia`, `PassoCadencia`, `InscricaoCadencia`, `Evento`, `ParticipanteEvento`, `Entrega`, `PesquisaSatisfacao`, `AtestadoTecnico`, `Aditivo` | seções 4.5 e 4.8 |
| 7 | `ContaMicrosoft`, `PreferenciaAutomacao`, `ModeloEmail`, `MaterialComercial`, `LogIntegracao` | tokens com Fernet (`cryptography`), chave em `TOKEN_ENCRYPTION_KEY` |

Regras do servidor (seção 8) ficam em `Oportunidade.clean()` + serviços (`comercial/services/oportunidades.py`), chamados por todas as views e pela API — nunca só no formulário.

### 2.3 Abrir proposta e numeração automática

Um lugar único para **abrir uma proposta**: botão "Abrir proposta" em Orçamentos e na gaveta da oportunidade. O número é gerado e **reservado na abertura**, antes de o documento existir, para que a pasta e o arquivo já nasçam com o nome certo.

**Formato:** `AA.MM.DD` + `tipo` + `-` + `sequencial do ano` + ` - Empresa (Cidade-UF) - Serviço`

Exemplo: `26.12.19ST-042 - Brasilata (Curitiba-PR) - Classificação de áreas`

| Parte | De onde vem |
|---|---|
| `AA.MM.DD` | data da abertura (fuso America/Sao_Paulo) |
| tipo | **ST** Suporte Técnico · **SC** Suporte Comercial · **TC** Tecnologia · **RV** Software RAVEN. Sugerido pelo produto (configurável em Configurações › Produtos), editável na abertura |
| sequencial do ano | contador único por ano, reinicia em 1º de janeiro, 3 dígitos (`001`), nunca reaproveitado (proposta cancelada mantém o número) — ver D-17 |
| Empresa | `nome_curto` da empresa, senão o nome |
| Cidade-UF | cidade e UF da empresa; sem cidade, só a UF; sem os dois, a parte é omitida |
| Serviço | produto da oportunidade ou texto curto digitado na abertura |

Regras:

- O **código** (`26.12.19ST-042`) é único e não muda. O **título completo** é recalculado se a empresa ou o serviço forem corrigidos, mas o código fica.
- Revisões não mudam o código: aparecem como `Rev. 01`, `Rev. 02` no campo `revisao` (D-19).
- Contador em tabela própria (`ContadorProposta`, uma linha por ano) com `select_for_update`, para dois vendedores nunca receberem o mesmo número.
- O título vira o nome do arquivo e da pasta, com caracteres inválidos em nome de arquivo (`/ \ : * ? " < > |`) trocados por `-`.
- Abrir a proposta exige oportunidade (regra 7) e move a oportunidade para "Proposta solicitada" se ela estiver antes disso.
- Depois de aberta, a proposta pode ser **montada no SGI** (GEXCON, RAVEN ou montador genérico) **ou** receber um arquivo feito fora (Word/PDF anexado), caso comum em ST e SC (D-21).
- Status da proposta: em elaboração → emitida → enviada → aceita / recusada / cancelada.

Model: `Proposta` (camada comum da Fase 4) ganha `codigo`, `tipo_proposta`, `sequencial_ano`, `ano`, `titulo`, `servico`; `Produto` ganha `tipo_proposta_padrao`. A tela "Abrir proposta" mostra o número em pré-visualização antes de confirmar.

Entra na **Fase 4**, mas pode ser antecipada para a Fase 2 como entrega isolada (D-22).

## 3. Migração dos dados (Fase 1)

Ordem das migrações:

1. `crm` 0027 — campos novos de Empresa/Contato (esquema).
2. `comercial` 0001 — models da Fase 1 (esquema).
3. `comercial` 0002 — **dados**: grupos, 7 carteiras, etapas padrão, parâmetro, vínculos (Rhuan e Jordan em todas as carteiras, provisório — D-06).
4. `comercial` 0003 — **dados**: conversão dos cartões (função `migrar`, com `reverse` que apaga só o que tem `legado_card` preenchido).
5. `orcamentos` 0005 — FK oportunidade + `dado_teste`; dados: pareamento por empresa e marca do `261126-1` como teste.

Conversão de cartões (`crm.Oportunidade` → `comercial.Oportunidade`):

| Origem | Destino |
|---|---|
| Cliente RSC → carteira | CRITEQ→CRITEQ · DPR Engenharia→DPR · OTILINE→OTILINE · RAVEN→RAVEN · RSC→RSC Engenharia (Gexcon e BlendDyn nascem vazias) |
| Pré-vendas: Captura, 1º Contato, Retornar contato | Prospecção (5%) |
| Pré-vendas: Envio de material \| Reunião | Reunião agendada (15%) |
| Pré-vendas: Follow Up | Prospecção (5%) — ver D-07 |
| Pré-vendas: Sem oportunidade | Perdida, motivo "outro", detalhe = `motivo_sem_oportunidade`, marcada "descartada em pré-vendas" (fora da taxa de ganho) — ver D-07 |
| Negociações: Oportunidade confirmada, Elaborando proposta | Proposta solicitada (30%) |
| Negociações: Proposta enviada | Proposta enviada (45%) |
| Negociações: Follow Up | Follow-up (55%) |
| Negociações: Aguardando desfecho | Aguardando desfecho (70%) |
| Negociações: Proposta Ganha | Ganha (`ganha_em` = `etapa_desde`, `valor_brl_no_fechamento` = `valor_final_fechado`) |
| Negociações: Proposta Perdida | Perdida, motivo "outro" (não havia motivo) |
| **Pós-vendas** (cartão filho) | **não vira oportunidade** (duplicaria o valor): vira `Entrega` ligada à oportunidade ganha do pai na Fase 6; até lá fica só no `crm` antigo. Upsell/Renovação → D-08 |

Preservados: empresa, contato, valor (`valor_final_fechado` quando ganha), responsável, origem (mapeada), `etapa_desde` (dias na etapa), `criado_em`, próxima ação/datas. O nome original da etapa fica em `etapa_legado_nome`. O `HistoricoOportunidade` vira `AtividadeComercial` tipo "mudança de etapa"/"nota" (origem `sistema`).

Campos obrigatórios que os cartões antigos não têm (`previsao_fechamento`, `proxima_acao`, `proxima_acao_data`): preenchidos na migração com valores marcados como pendentes (`proxima_acao = "Revisar oportunidade migrada"`, data = hoje, previsão = fim do trimestre) e listados num filtro "Migradas a revisar". A regra de obrigatoriedade vale para qualquer gravação nova.

`python manage.py validar_migracao_comercial`: compara, por carteira e etapa mapeada, quantidade e soma de valores entre `crm` e `comercial` (excluindo pós-venda), e imprime diferenças. Faz parte dos testes.

Orçamentos: pareamento automático só quando a empresa tem **exatamente uma** oportunidade da carteira certa (GEXCON→Gexcon, RAVEN→RAVEN); o resto vai para `docs/central-comercial/migracao-pendencias.md`, gerado pelo comando `relatorio_pendencias_comercial`.

> **Antes de rodar em produção:** ensaiar a migração num dump da produção (D-01). Não há nada de produção na base local.

## 4. Fases (uma por commit/PR, sem juntar)

| Fase | Entrega | Aceite |
|---|---|---|
| **1 — Fundação** | app `comercial`, flag, layout da Central, grupos e permissões, Carteira/Produto/Vínculo/Parâmetro/Etapa/Oportunidade/Atividade, migração de dados + `validar_migracao_comercial`, redirecionamentos, campos novos de Empresa/Contato, simple-history | números batem; pipeline sem ganhas/perdidas; testes de 403 passam |
| **2 — Carteira e atividades** | kanban (com select de etapa para teclado) e lista com exportação Excel (openpyxl já existe), gaveta, modal "Registrar atividade", próxima ação obrigatória, modal de perda, Empresas e Contatos com lista/filtros/ação em lote/painel lateral, ficha da empresa com linha do tempo | ligação registrada em < 15 s; tudo aparece na linha do tempo |
| **3 — Metas e Meu dia** | Meta + desdobramento + seed 2027, cálculo de KPIs (`comercial/services/kpis.py`, só agregações no banco), ritmo com feriados, cores, Meu dia, metas do vendedor, grade do gestor | valores conferem; total 2027 = R$ 2.362.890,00 |
| **4 — Orçamentos** | "Abrir proposta" com numeração `AA.MM.DDtipo-seq - Empresa (Cidade-UF) - Serviço` (§2.3), anexo de arquivo externo, camada `Proposta`, lista única, vínculo obrigatório, status → funil, montador genérico (.docx com identidade RSC; PDF ver D-10), aprovação de desconto | GEXCON e RAVEN geram os mesmos arquivos (teste compara bytes/texto com o gerador atual) |
| **5 — Painel do gestor** | todos os blocos da 6.7, mapa em grade por UF, CAC, funil ligação→venda | números batem com consultas de conferência (teste com dados fixos) |
| **6 — Prospecção, eventos e pós-venda** | contas-alvo, investimentos, roteiro de descoberta, cadências, eventos com CSV e tarefas de 48 h, entregas/acompanhamentos/pesquisa por link com token/atestados/aditivos, migração dos cartões de pós-venda para `Entrega` | cadência gera tarefa no dia certo; evento gera tarefas de 48 h |
| **7 — Outlook** | `EmailProvider` + `MicrosoftGraphProvider` (MSAL), conexão por usuário, envio/rascunho, delta de e-mail e agenda, resumos e alertas, `OUTLOOK-SETUP.md`, LGPD (apagar importados) | testado com `rhuan.contato@rsccomercial.com`; nada duplica; desconectar apaga tokens |

Cada fase: migrações reversíveis (`migrate comercial <anterior>` testado), `manage.py test` verde, `CHANGELOG.md` atualizado, roteiro curto de teste manual.

## 5. Dependências novas

| Pacote | Fase | Motivo |
|---|---|---|
| `django-simple-history` | 1 | auditoria |
| `cryptography` | 7 | Fernet para tokens |
| `msal` | 7 | OAuth Microsoft |
| `requests` | 7 | chamadas ao Graph (provavelmente já vem como dependência transitiva) |

PDF do montador genérico: ver D-10 (evitar dependência pesada no Render free).

## 6. Riscos

| Risco | Mitigação |
|---|---|
| Base local vazia → migração nunca testada com dados reais | ensaiar com dump da produção antes de ligar (D-01) |
| Somar cartão filho de pós-venda duplica valores | pós-venda fora da conversão; teste específico |
| Usuários que hoje usam o comercial (Augusto, Denise, Eduard, Leonardo) perdem acesso ao ligar a flag | lista confirmada com você antes (D-03) |
| Quem emite GEXCON fora do comercial perde o acesso | D-05 |
| Sem agendador no servidor → cadências/alertas/Outlook não rodam sozinhos | comando único + cron/Render Cron (D-02); telas calculam pendências na hora, então Meu dia funciona mesmo sem o job |
| Disco efêmero (Render) | arquivos no banco, como já é feito |
| Webhooks do Gmail sob `/comercial/api/` | excluídos da checagem de grupo; teste garante |
| Desempenho (5.000 oportunidades / 100.000 atividades) | índices compostos, agregações no banco, cache de 60 s nos painéis; teste de carga com `seed_central_comercial --dev --volume` |
| Webhooks do Graph exigem HTTPS estável (nip.io não é ideal) | delta query por polling; webhooks ficam opcionais |

## 7. Sugestão fora do escopo

Login único com Microsoft (Entra ID) para o SGI inteiro, aproveitando o app registrado na Fase 7. Não será implementado agora.

## 8. O que preciso para começar a Fase 1

1. Sua aprovação deste plano (ou ajustes).
2. Respostas às dúvidas marcadas como **bloqueantes** em `DUVIDAS.md` (D-01, D-03 e D-07); D-17 e D-20 precisam de resposta antes da Fase 4 (ou antes, se a numeração for antecipada — D-22). As demais seguem com o padrão indicado.
3. O protótipo em `docs/prototipos/central-comercial-prototipo.html` (ainda não está no repositório).
