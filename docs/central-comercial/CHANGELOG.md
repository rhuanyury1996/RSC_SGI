# Central Comercial — Changelog

## Fase 1 — Fundação (branch `central-comercial/fase-1`, não mesclada)

**Novo**
- App `comercial`: carteiras, produtos, vínculos de vendedor, parâmetros do gestor (taxa do euro, metas, semáforo, probabilidades), etapas do funil, oportunidades (com `ano_referencia`, valor final e valor em reais congelado ao ganhar), itens e atividades comerciais. Histórico de alterações em todos os cadastros (django-simple-history).
- `crm`: campos novos em Empresa (dono, status, potencial, região, conta-alvo…) e Contato (papel na compra, LinkedIn).
- `orcamentos`: `oportunidade` e `dado_teste` nos orçamentos GEXCON e RAVEN; `moeda` no GEXCON (padrão EUR).
- Acesso só para os grupos `Comercial – Gestor` (rfloriano) e `Comercial – Vendedor` (jmetzner, boliveira); superusuário fora dos grupos recebe 403. Verificado no servidor (`central_required`, `gestor_required`).
- Telas: Meu dia (follow-ups de hoje/atrasados e resumo) e Carteira (lista com filtro de ano, carteira, etapa e vendedor). Componentes no padrão shadcn/ui (`static/css/central.css`, escopado em `.central`).
- Flag `CENTRAL_COMERCIAL_ATIVA`: desligada, a Central fica em `/comercial/central/`; ligada, assume `/comercial/`. As rotas antigas do CRM continuam funcionando.
- Comandos: `configurar_acesso_comercial`, `validar_migracao_comercial`, `relatorio_pendencias_comercial`.
- Migração dos cartões antigos (pré-vendas e negociações) para oportunidades, com revisão marcada onde faltou dado. Pós-venda não vira oportunidade (evita contar o valor duas vezes). **Tabelas antigas continuam intactas e só leitura.**

**Reversão:** `migrate comercial zero` desfaz a conversão e os cadastros; os campos novos de `crm` e `orcamentos` saem com `migrate crm 0026` e `migrate orcamentos 0004`.

**Fica para depois:** registro de atividades e placar (Fase 2), integração das Atividades do SGI com empresa/oportunidade (Fase 2), propostas numeradas (Fase 4), Outlook (Fase 7).

**Teste manual rápido**
1. Rode `python manage.py configurar_acesso_comercial` (depois de criar o usuário `boliveira`).
2. Entre como rfloriano e abra `/comercial/central/`: Meu dia e Carteira carregam.
3. Entre com um usuário fora dos grupos: `/comercial/central/` responde "Acesso negado" (403).
4. Confira `/comercial/`, `/comercial/funis/`, `/comercial/empresas/` e `/orcamentos/`: seguem como antes.
5. `python manage.py validar_migracao_comercial` e `relatorio_pendencias_comercial` mostram o que foi convertido e o que revisar.

## Fase 2 — Carteira e atividades (branch `central-comercial/fase-2`, a partir da fase-1; não mesclada)

**Novo**
- **Carteira:** quadro (kanban) com arrastar e soltar **e** select de etapa em cada cartão (teclado), lista, busca, filtros de ano/carteira/etapa/vendedor, **exportação para Excel** (respeita os filtros) e **+ Nova oportunidade** (responsável sugerido pelo servidor).
- **Gaveta da oportunidade:** dados, etapa, próxima ação editável, botões rápidos (ligação, e-mail, reunião), orçamentos vinculados e linha do tempo. Oportunidade de outro vendedor abre em **somente leitura**.
- **Registrar atividade** (botão em todas as telas): os campos mudam conforme tipo, situação e resultado; próximo passo e data obrigatórios em oportunidade aberta; "agendou reunião" pede a data e cria a reunião a fazer; cronômetro na tela.
- **Perda, ganho e reabertura:** perda exige motivo; ganho exige o **valor final fechado** (aceita `1.234,56`); reabrir exige nova próxima ação (reabrir também limpa motivo de perda e valor final).
- **Empresas** e **Contatos:** lista com filtros (UF, dono, status, conta-alvo, papel na compra), marcação e **ação em lote** (dono — só gestor —, status, conta-alvo, papel). Vendedor só altera conta que é dele; as outras são ignoradas e o aviso diz quantas.
- **Ficha da empresa:** dados, contatos, oportunidades (abrem a gaveta) e linha do tempo com tudo registrado.
- Todas as ações são validadas no servidor (403 fora dos grupos ou em oportunidade alheia; 400 com a mensagem do campo).
- Sem migração nova nesta fase: nada a reverter no banco.

**Fica para depois**
- **Painel lateral de criar/editar empresa e contato:** por ora, "Editar cadastro" abre a tela do CRM atual.
- **Aba Atividades igual à do SGI** (vínculo de empresa/oportunidade em `AtividadeDiaria`, ajuste A7): precisa de migração no app Atividades; deixei de fora para não misturar com esta fase.
- Placar da semana e KPIs (Fase 3); "Abrir proposta" (Fase 4).

**Teste manual rápido**
1. Em Carteira, **+ Nova oportunidade** sem próxima ação: o diálogo recusa. Com ela: o cartão aparece em Prospecção.
2. Clique no cartão: gaveta abre. **Registrar ligação** sem próximo passo: recusa; com ele: aparece na linha do tempo.
3. No select do cartão escolha **Perdida**: pede o motivo. **Ganha**: pede o valor final.
4. Entre como vendedor e escolha "Todas (leitura)": cartões de outros não têm select nem arrastam, e a gaveta avisa "Somente leitura".
5. **Exportar Excel** abre o .xlsx só com o que está filtrado.

## Fase 3 — Metas e Meu dia (branch `central-comercial/fase-3`, a partir da fase-2; não mesclada)

**Novo**
- **Models** `Meta` e `DesdobramentoMeta` (migração `0005`, com histórico) e **seed das metas 2027** (`0006`): 9 metas, total **R$ 2.362.890,00** com € a 6,32. A divisão inicial é igual entre os vendedores que já existem; quem entrar depois começa em 0% até o gestor ajustar.
- **Indicadores** (`comercial/services/kpis.py`, só agregações no banco): semana (ligações, materiais %, reuniões agendadas, follow-ups, propostas), mês (propostas, no-show, solicitação de proposta) e metas anuais pelo **valor final** das ganhas, com a parte de cada vendedor.
- **Ritmo e cores:** semana = dias úteis ÷ 5; mês = dias úteis ÷ dias úteis do mês, descontando feriados nacionais do SGI; ano = dias ÷ dias do ano. Verde ≥ ritmo, amarelo ≥ 80% dele, vermelho abaixo; no-show é invertido. Ano que ainda não começou fica cinza.
- **Meu dia** do vendedor ganha o placar da semana (5 cartões com barra e marca do ritmo esperado).
- **Metas:** vendedor vê só as dele (semana, mês, ano); gestor vê a grade equipe × metas e clica numa pessoa para ver como ela vê.
- **Gestão de metas** (só gestor): metas de semana e mês, semáforo, limite de desconto, taxa do euro, probabilidade por etapa, valor/quantidade de cada meta anual e a divisão por vendedor (precisa somar 100%). Cada alteração fica no histórico.
- Migração reversível (testado: voltar a `0004` e avançar de novo).

**Fica para depois**
- Histórico das últimas 8 semanas / 6 meses e "falta por dia útil" em cada cartão.
- Propostas emitidas contam só atividades "proposta emitida"; os orçamentos emitidos entram na Fase 4.
- KPIs de pós-venda e gestão (CAC, cobertura de pipeline): Fases 5 e 6.
- Travar meta e redistribuir com aviso (editor completo do gestor).
- Uma tela de histórico própria: por ora o histórico está no admin.

**Teste manual rápido**
1. Como gestor, **Metas**: grade da equipe e tabela 2027 com total R$ 2.362.890,00.
2. **Gestão de metas**: mude uma divisão para somar 90%: recusa. Com 100%: salva e a Metas reflete.
3. Como vendedor, **Meu dia**: placar da semana; registre uma ligação e o cartão "Ligações" sobe.
4. Como vendedor, `/comercial/central/metas/gestao/` dá 403.

## Fase 4 — Orçamentos: abrir proposta e numeração (branch `central-comercial/fase-4`, a partir da fase-3; não mesclada)

**Novo**
- **Abrir proposta** (aba Orçamentos e botão na gaveta): escolhe a oportunidade, o tipo (ST, SC, TC, RV; sugerido pelo produto) e o serviço, e vê o número **antes** de reservar. Formato `26.12.19ST-042 - Empresa (Cidade-UF) - Serviço`.
- **Numeração:** um contador por ano (tabela `ContadorProposta`, travada na hora de numerar), 3 dígitos, reinicia em 1º de janeiro, nunca reaproveitado (proposta cancelada guarda o número). Código único; título e nome de arquivo trocam `\ / : * ? " < > |` por `-`.
- Abrir exige oportunidade aberta e a leva a "Proposta solicitada" se ela estava antes (nunca volta etapa).
- **Status:** em elaboração → emitida → enviada → aceita / recusada / cancelada. Enviada leva a oportunidade a "Proposta enviada"; **aceita pede o valor final** e vai a Ganha; **recusada pede o motivo** e vai a Perdida.
- **Anexo** de arquivo feito fora (PDF, Word, Excel, até 10 MB) e download. Vendedor só altera proposta de oportunidade dele; lê as demais.
- Lista com busca e filtros (ano, status, tipo) e as propostas aparecem na gaveta da oportunidade.
- Migração `0007` só cria tabelas novas (reversível, sem tocar nos orçamentos antigos).

**Fica para depois (decisões suas)**
- **Lista única com os orçamentos GEXCON e RAVEN de antes:** hoje eles continuam em `/orcamentos/` e `/orcamentos/raven/`, com links na tela. Unificar exige migrar histórico.
- **Numeração nova nos documentos GEXCON e RAVEN (D-20):** não mexi neles; seguem `AAMMDD-n`.
- **Montador genérico em .docx** (DPR, RSC, CRITEQ, OTILINE, BlendDyn) e **aprovação de desconto**: não entram aqui.
- Revisões (`Rev. 01`) existem no título, mas ainda não há botão para criá-las.

**Teste manual rápido**
1. **Orçamentos › + Abrir proposta**: escolha a oportunidade; o tipo é sugerido e o número aparece. Mude o serviço: o título muda. Reserve.
2. A oportunidade foi a "Proposta solicitada". Mude o status até **→ Enviada**: vai a "Proposta enviada".
3. **→ Aceita** pede o valor final; **→ Recusada** pede o motivo.
4. **Anexar** um PDF e baixar de volta.

## Fase 5 — Painel do gestor (branch `central-comercial/fase-5`, a partir da fase-4)

**Novo** (`/comercial/central/gestor/`, só gestor; vendedor recebe 403)
- Filtro por vendedor e período. Indicadores: pipeline em aberto, ponderado, previsão do mês contra a meta mensal, vendas no ano contra a meta e **cobertura** (ponderado ÷ meta restante, alerta abaixo de 3×).
- **Negócios mais críticos** (risco = dias de ação vencida + dias sem contato), 10 ou todos.
- **Mapa em grade por UF** com métrica alternável (atividades, oportunidades, pipeline) e o painel **Por que essa região?** (segmentos, pipeline por produto, origens, empresas mais trabalhadas, frase-resumo).
- Pipeline por produto × vendedor (aberto ou ponderado) e maiores em aberto; ligações das últimas 8 semanas contra a meta; funil ligação → venda com a taxa entre etapas; ganhos e perdas com motivos; desempenho por origem.
- Só leitura e agregações; sem migração. Testes com dados fixos e contas feitas à mão.

**Fica de fora:** CAC por canal e investimentos mapeados (não há horas nem gastos por canal no sistema), desempenho por evento (Fase 6). A meta mensal é a anual ÷ 12 (DUVIDAS).

## Ajustes pós-Fase 5 — menu e metas por mês (branch `central-comercial/metas-vigencia`)

**Novo**
- Menu lateral: item **Central Comercial** na seção Operação, só para os grupos comerciais.
- **Metas de atividade com vigência por mês** (`MetaAtividade`): ao salvar, a meta vale do mês escolhido em diante; meses anteriores continuam com a meta da época. Placar semanal e mensal e o painel do gestor usam a meta em vigor no período.
- **Gestão de metas** refeita em painéis (por semana, por mês, parâmetros gerais, probabilidade por etapa e metas anuais), cada meta numa linha com explicação e unidade, e histórico de vigências.

**Migração:** `0008_metas_por_vigencia` copia as metas atuais dos parâmetros para uma vigência inicial (01/2020) e remove esses campos de `ParametroComercial`. **Reversão:** `migrate comercial 0007` devolve a vigência mais recente para os parâmetros.

**Teste manual rápido**
1. Entre como rfloriano e abra Gestão de metas: aparece "Em vigor: a meta de 01/2020".
2. Escolha um mês futuro (ex.: 04/2027), mude Ligações para 60 e salve: o histórico de vigências mostra 01/2020 = 40 e 04/2027 = 60.
3. Volte para 03/2027: o formulário mostra 40.
4. Entre como vendedor: o item Central Comercial aparece em Operação; um usuário fora dos grupos não vê o item.

## Menu próprio da Central, Carteira no padrão do SGI e Metas mais claras (branch `central-comercial/menu-e-carteira`)

**Novo**
- **Menu lateral da Central:** ao entrar na Central (ou em Empresas, Contatos, Listas e Orçamentos GEXCON/RAVEN, quando aberto por quem tem acesso à Central) o menu lateral troca para o dela: Meu dia, Carteira (uma entrada por carteira), Orçamentos, Empresas, Contatos, Listas, Metas e, para o gestor, Painel do gestor e Gestão de metas. Link "Menu principal do SGI" no topo.
- O grupo **Área Comercial** some do menu principal para quem tem acesso à Central; quem não tem continua vendo o grupo antigo. A barra de abas da Central saiu (o menu lateral a substitui).
- **Carteira** com o quadro no estilo dos funis do SGI (colunas com borda colorida, etapa numerada, cartão com valor em destaque), mantendo arrastar, seletor de etapa e gaveta.
- **Metas:** um cartão por vendedor (semana e mês) com barra de progresso e frase de apoio ("Faltam 40 · ritmo de hoje: 16", "Meta batida", "Limite de 20%"); metas anuais em um cartão por meta, com realizado, meta, percentual e equivalente em reais.

**Teste manual rápido**
1. Entre como gestor: o menu principal tem só "Central Comercial" (em Operação) e não tem "Área Comercial".
2. Clique nele: o menu lateral troca; Carteira > DPR Engenharia abre o quadro daquela carteira.
3. Abra Listas e Orçamentos GEXCON: o menu da Central continua.
4. Abra Metas: cartões por vendedor e por meta anual.

## Correções de tela P0 (branch `central-comercial/p0-ajustes-de-tela`)

- **Cartão da coluna Ganha quebrado:** o cartão não encolhia dentro da coluna (a grade interna crescia com o conteúdo) e a linha do responsável saía quase invisível, porque na Central `--muted` é cinza de fundo e o quadro do SGI a usa como cor de texto. Cartão agora sempre dentro da coluna, com a mesma estrutura em todas as etapas.
- **Títulos longos:** título em até 2 linhas com reticências, próxima ação em até 2 linhas, responsável e etiquetas em 1 linha; nome completo ao passar o mouse e na gaveta. A altura do cartão fica limitada.
- **Plural pt-BR:** novo filtro `conta` (disponível em todos os templates) e `config.ptbr.plural` para Python. 0 e 1 no singular. Aplicado nos contadores da Central, dos funis do CRM (inclusive a contagem que muda ao arrastar), Apontamentos, Organograma, Calendário e nas mensagens de lote. Fica de fora: a calculadora do Setor Técnico e o contador de seleção do Financeiro (fora do escopo).
- **Lista:** tabela usa toda a largura; "Empresa" e "Próxima ação" quebram linha; Carteira, Previsão e Responsável somem abaixo de 1100 px.

## P1 visual (branch `central-comercial/p1-visual`)

- **Temperatura da oportunidade** (campo novo, migração `0009`, padrão "Morno"): muito quente (contato a cada 3 dias), quente (7), morno (20), frio (35), muito frio (60). Vendedor define na gaveta e ao criar. Cartão com faixa e etiqueta na cor da temperatura; paleta derivada do gradiente da marca (#003F86 → #0092BF); Ganha em verde da marca (#008376) e Perdida em cinza, iguais no quadro, na Lista, na ficha da empresa e no painel.
- **Alerta de follow-up:** quando passa do prazo da faixa sem contato, o cartão ganha borda vermelha e o aviso "Follow-up atrasado há N dias" (na Lista, um "!" ao lado da temperatura).
- **Botões:** "+ Nova oportunidade" é o único botão primário (gradiente da marca); "Registrar atividade" e "Exportar Excel" passam a secundários.
- **Menu lateral:** item ativo com fundo azul e barra lateral; cada carteira com inicial colorida (cor da carteira). "Orçamentos" da Central virou **Propostas**; o grupo de baixo é **Orçamentos de produto** (GEXCON e RAVEN).
- **Topo:** atalho do módulo atual marcado (Comercial fica ativo em qualquer tela da Central), divisores entre timer, produtividade, notificações, perfil e Planner.

**Reversão da migração:** `migrate comercial 0008`.

## P1 dados — Representada (branch `central-comercial/p1-representada`)

**Novo**
- **Representada** (uma por carteira, criada automaticamente): segmento, moeda de venda, regra de câmbio (taxa fixa ou cotação de mercado), comissão padrão, contrato (início, fim e aviso de renovação), território/exclusividade, meta anual (valor e unidades). O catálogo é o dos produtos da carteira.
- **Faixas de comissão** por valor de venda e, se quiser, por produto. **Territórios** (UFs e critério) e **vínculo vendedor × representada × território** (encerrar o vínculo preserva o histórico).
- **Câmbio auditável:** tabela de cotações com histórico; ordem de uso: taxa fixa da representada → cotação mais recente → taxa geral dos parâmetros. A taxa usada fica gravada em cada venda ganha (`taxa_euro_no_fechamento`) e em cada proposta (`Proposta.taxa_cambio` e `moeda`). Mudar a taxa do euro na Gestão de metas também registra uma cotação.
- Tela **Representadas** (só gestor) no menu da Central; tudo também no admin, com histórico.

**Migrações:** `0010` (estrutura) e `0011` (cria uma representada para cada carteira e preenche a moeda das propostas já emitidas). Nenhuma carteira, oportunidade ou histórico é alterado ou apagado. **Reversão:** `migrate comercial 0009` (testada no banco local). Não foi rodado em produção.

## P1 comissão, metas em cascata e painel (branch `central-comercial/p1-comissao`)

- **Comissão:** nasce quando a venda está **ganha e com fechamento confirmado** (pedido de compra, e-mail formal ou contrato). A confirmação pode ser dada no diálogo "Marcar como ganha" ou depois, na gaveta da oportunidade. Percentual: faixa do produto → faixa geral → comissão padrão da representada (vale a maior faixa cujo piso a venda atinge). Reabrir a venda cancela a comissão ainda não paga; a já paga não muda sozinha.
- **Tela Comissões** (menu "Metas e gestão"): acumulada × paga, por vendedor e por representada, vendas ganhas sem confirmação, marcar como paga (só gestor). O vendedor vê só as dele.
- **Metas em cascata** na tela Metas: representada → vendedor → território, com barra, % do ano decorrido e projeção do ano (realizado ÷ fração do ano). O vendedor vê só a sua parte.
- **Painel do gestor:** pipeline por cliente, atividade por oportunidade (as menos trabalhadas) e pós-venda com o que já é registrado.
- Migração `0012` (campos de confirmação em `Oportunidade` e modelo `Comissao`). Reversão: `migrate comercial 0011`. Não rodada em produção.
- **Decisão assumida (DUVIDAS):** base da comissão = valor fechado em R$; faixas por valor da venda (não acumulado do ano); só uma comissão por oportunidade.

## P2 fluxo (branch `central-comercial/p2-fluxo`)

- **Pasta da proposta:** caminho lógico `Comercial/Propostas/ano/cliente/número` (`Proposta.pasta`). A numeração automática já existia. Não cria pastas em disco: o PDF fica anexado à proposta.
- **Aprovação do gestor:** novo status "Aguardando aprovação". Com a opção `exige_aprovacao_proposta` ligada (admin, Parâmetros comerciais; padrão desligada), o vendedor pede aprovação e só o gestor libera o envio. Fica gravado quem aprovou e quando.
- **Prefixos:** ao ganhar, as propostas da oportunidade ganham "F - " no título; ao perder, "P - "; ao reabrir, o prefixo sai.
- **OS automática:** ao ganhar abre uma Ordem de serviço (`OS-ano-número`) para a equipe técnica.
- **Entrega concluída** (botão na gaveta): cria o aviso de faturamento liberado (`AvisoFaturamento`) e três tarefas ao vendedor: pesquisa de satisfação (3 dias), certificado de conclusão técnica (7 dias) e prospecção de adicional/novo negócio (30 dias).
- Migração `0013`. Reversão: `migrate comercial 0012`.
- **Pendências:** o aviso ao Financeiro é um registro na Central (o módulo Financeiro não foi tocado); falta uma tela de leitura dele no Financeiro. Vendas ganhas antes desta versão não têm OS.
