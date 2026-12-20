# Central Comercial — dúvidas em aberto

Cada dúvida tem um **padrão** que será usado se não houver resposta. As marcadas como **bloqueante** precisam de resposta antes da Fase 1.

| # | Dúvida | Padrão adotado | Bloqueante? |
|---|---|---|---|
| D-01 | A base local tem só 1 empresa e 2 cartões; a produção tem os funis 1–19 com CRITEQ, DPR, OTILINE, RAVEN e RSC. Pode me passar um dump da produção (ou rodar `pg_dump` e colocar fora do repositório) para eu ensaiar a migração e o `validar_migracao_comercial` com os dados reais? | Sem dump, a migração é testada só com dados sintéticos e **não** deve ir para produção | **Sim** |
| D-02 | Onde o SGI roda hoje? O repositório tem `render.yaml` (Render, plano free), mas o endereço `3-128-90-127.nip.io` é um IP da AWS. Se for EC2: há systemd/cron disponível e quem faz o deploy? | Comando `comercial_tarefas` a cada 10 min por cron/systemd timer; documentado para os dois cenários | Não (só para a Fase 6/7) |
| D-03 | Hoje Augusto, Denise, Eduard e Leonardo também têm acesso de edição ao Comercial. Ao ligar a Central, só Rhuan (gestor) e Jordan (vendedor) entram. Confirma que os outros quatro perdem o acesso? Alguém deve ter leitura? | Só Rhuan e Jordan | **Sim** |
| D-04 | Superusuário fora dos grupos deve entrar na Central? A especificação diz 403 para todos fora dos grupos. | 403 (o superusuário se inclui no grupo pelo admin se precisar) | Não |
| D-05 | Os orçamentos GEXCON/RAVEN hoje podem ser emitidos por qualquer funcionário ativo. Alguém fora do comercial (ex.: Setor Técnico) emite proposta? | Ao ligar a flag, só os grupos comerciais emitem | Não |
| D-06 | Quem atende cada carteira/produto/região (`VinculoVendedor`)? Isso define a divisão das metas anuais. | Rhuan e Jordan vinculados a todas as carteiras → cada meta anual dividida por 2 | Não (editável em Configurações) |
| D-07 | Mapeamento de etapas: (a) "Follow Up" de **pré-vendas** vai para "Prospecção" ou "Reunião agendada"? (b) Cartões em "Sem oportunidade" (pré-vendas) devem virar **Perdida** (entram na taxa de ganho) ou ficar fora dos indicadores? (c) Prefere as 8 etapas padrão unificadas para todas as carteiras (tabela em PLANO.md §3) ou manter as etapas atuais por carteira, só com fase/probabilidade? | (a) Prospecção; (b) Perdida com motivo "outro", mas **fora** da taxa de ganho (marcada como "descartada em pré-vendas"); (c) etapas padrão unificadas, guardando o nome original | **Sim** |
| D-08 | Cartões de pós-venda em "Upsell" e "Renovação": viram oportunidades novas (origem "cliente atual") ou continuam só como acompanhamento? | Viram oportunidades abertas novas, origem "cliente atual", na Fase 6 | Não |
| D-09 | Moeda dos orçamentos GEXCON já emitidos: o campo `total_servicos` está em euro? (não há campo de moeda) | Euro | Não |
| D-10 | O RAVEN gera proposta em **HTML**, não .docx. Mantenho HTML (aceite da Fase 4 = "mesmos arquivos de antes")? E para o montador genérico, PDF é obrigatório? Gerar PDF no servidor exige LibreOffice ou WeasyPrint (pesado para o Render free). | RAVEN continua HTML; genérico gera .docx; PDF pela impressão do navegador a partir da pré-visualização | Não |
| D-11 | O orçamento de teste citado é `261126-1`; na base local o GEXCON emitido para a própria RSC é `261106-1`. Qual é o certo? | Marcar como teste **todo** orçamento cuja empresa seja a própria RSC, e listar quais foram marcados | Não |
| D-12 | Gexcon tem produtos além de EFFECTS e RISKCURVES + EFFECTS (ex.: treinamentos, dongles)? Contam na meta? | Só os dois produtos da tabela de metas; treinamentos somam no valor do orçamento, sem meta própria | Não |
| D-13 | A integração Gmail atual (prospecção automática por assunto, pop-up de conexão) continua depois do Outlook? | Continua funcionando sem mudanças; o pop-up do Gmail some para quem conectar a conta Microsoft | Não |
| D-14 | "Feriados já cadastrados no SGI": hoje só os nacionais são calculados. Há feriados estaduais/municipais (ex.: Curitiba) a considerar no ritmo? | Só nacionais + eventos tipo Feriado do calendário do próprio vendedor | Não |
| D-15 | Comissão, bônus e custos do projeto (campos da "Proposta Ganha" atual) devem ir para a Central? A especificação não fala deles e o Financeiro está fora de escopo. | Copiados para um bloco "Fechamento" da oportunidade ganha, só leitura, para não perder o dado | Não |
| D-17 | Numeração de propostas: o "sequencial do ano" é **um contador único** para ST, SC, TC e RV, ou **um contador por tipo**? Quantos dígitos? | Contador único por ano, 3 dígitos (`26.12.19ST-042`, depois `26.12.19RV-043`) | Antes da Fase 4 |
| D-18 | A Gexcon não está na lista de tipos. As propostas Gexcon (EFFECTS, RISKCURVES) usam qual tipo: TC? Ou um tipo novo (ex.: GX)? | TC (Tecnologia) | Não |
| D-19 | Revisão de proposta muda o código (ex.: `26.12.19ST-042-R1`) ou mantém o código e só registra "Rev. 01"? | Mantém o código; a revisão aparece no título do arquivo como ` - Rev. 01` | Não |
| D-20 | GEXCON e RAVEN hoje numeram `AAMMDD-n` (ex.: `261130-1`), e esse número sai dentro do .docx/HTML. A numeração nova substitui a antiga nesses documentos? (Muda o arquivo gerado, que o aceite da Fase 4 pedia igual ao de antes.) | Sim, toda proposta nova usa o formato novo, inclusive GEXCON e RAVEN; os números antigos ficam como estão no histórico | Antes da Fase 4 |
| D-21 | Propostas ST e SC são montadas fora do SGI (Word)? | "Abrir proposta" reserva o número e permite anexar o arquivo pronto; o montador genérico é opcional | Não |
| D-22 | Antecipar "Abrir proposta" com numeração para logo depois da Fase 1 (antes de metas e painéis)? | Fica na Fase 4, salvo pedido seu | Não |
| D-16 | O protótipo `docs/prototipos/central-comercial-prototipo.html` ainda não está no repositório. | Sigo a especificação e a identidade atual do SGI até ele chegar | Não |

## Respostas da revisão (19/12/2026)

Todas as dúvidas D-01 a D-22 ficaram com o padrão, exceto:

- **D-02:** produção na AWS, com deploy automático a cada commit na `main`. Por isso o trabalho fica em branch até o seu ok.
- **D-13:** substituída pelo ajuste A3 — o MS 365 substitui o Gmail na Fase 7.

## Dúvidas novas (Fase 1)

| # | Dúvida | Padrão adotado | Bloqueante? |
|---|---|---|---|
| D-23 | O Boliveira será gestor ou vendedor? | Vendedor | Não |
| D-24 | Que produtos a BlendDyn e a CRITEQ vendem? | Sem produto cadastrado; as metas dessas carteiras são por carteira | Não |
| D-25 | Tipo de proposta padrão dos produtos DPR e OTILINE (ST, SC ou TC)? | Em branco: o vendedor escolhe ao abrir a proposta | Não |
| D-26 | Qual percentual de desconto exige aprovação do gestor? | 10% (editável em Configurações) | Não |
| D-27 | Cartão antigo sem responsável: quem assume? | O gestor (rfloriano), marcado para revisão | Não |

## Fase 3 — decisões tomadas sem resposta (confirmar)
- **Limite do amarelo no no-show** (indicador "menor é melhor"): usei verde até o máximo, amarelo até 125% do máximo, vermelho acima. A spec manda só "inverter".
- **Reunião agendada:** conta ligações com resultado "agendou reunião" mais reuniões criadas à mão; a reunião que o sistema cria a partir da ligação não conta de novo.
- **Follow-up:** contato concluído em oportunidade que está hoje numa etapa de negociação (usa a etapa atual, não a da data do contato).
- **Divisão inicial das metas:** igual entre vendedores existentes na migração; o gestor ajusta em Gestão de metas.
- **Meta mensal do painel:** usei a meta anual ÷ 12, sem sazonalidade.

- **Comissão (P1):** a regra é por faixa de valor de cada venda, sobre o valor fechado em R$. Se a RSC paga por faixa do acumulado do ano ou sobre o valor líquido de impostos, é só dizer; hoje é configurável apenas por representada e produto. Quem recebe: o responsável pela oportunidade.
- **Confirmação do fechamento:** sem pedido de compra, e-mail ou contrato a venda conta nas metas, mas não gera comissão.
