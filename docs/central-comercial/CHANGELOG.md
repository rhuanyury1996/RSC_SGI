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
