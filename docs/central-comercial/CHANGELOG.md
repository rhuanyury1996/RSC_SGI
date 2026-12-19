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
