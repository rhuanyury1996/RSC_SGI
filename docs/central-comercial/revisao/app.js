/* Revisão do plano da Central Comercial (Fase 0).
   Conteúdo espelha PLANO.md e DUVIDAS.md. Estado salvo em localStorage. */
(function () {
  "use strict";

  const CHAVE = "central-comercial-revisao-v1";

  // ------------------------------------------------------------------ dados

  const DECISOES = [
    {
      id: "A1", titulo: "App novo `comercial`, ao lado do `crm`",
      texto: "Oportunidades, etapas, atividades, metas e Outlook ficam no app novo. Empresa e Contato são estendidos no `crm`; orçamentos GEXCON/RAVEN ganham FK para a oportunidade. Funis e cartões antigos ficam só leitura até você validar.",
    },
    {
      id: "A2", titulo: "Responsável = Funcionario; grupos no usuário",
      texto: "Todas as FKs de vendedor/dono/responsável apontam para `Funcionario`, como no resto do SGI. Os grupos `Comercial – Gestor` e `Comercial – Vendedor` ficam no usuário vinculado.",
    },
    {
      id: "A3", titulo: "Feature flag e URLs antigas",
      lista: [
        "Flag desligada: tudo como hoje; Central disponível em /comercial/central/ para teste.",
        "Flag ligada: a Central assume /comercial/; /comercial/funis/<id>/ redireciona para a Carteira filtrada; /orcamentos/ e /orcamentos/raven/ vão para a lista unificada.",
        "Webhooks do Gmail (/comercial/api/, /comercial/gmail/) não mudam.",
      ],
    },
    {
      id: "A4", titulo: "Layout próprio sem framework SPA",
      texto: "Sidebar da Central com “Voltar ao SGI”, botão “Registrar atividade” sempre visível e seletor “Ver como” para o gestor. Interações por fetch + fragmentos HTML do servidor (o projeto não usa HTMX). Gráficos em SVG; Chart.js só nas séries semanais.",
    },
    {
      id: "A5", titulo: "Permissões no servidor",
      texto: "Decorators `@central_required` e `@gestor_required` em todas as views. Fora dos grupos → 403 amigável. Um teste percorre todas as rotas /comercial/ e garante o 403. O controle por módulo atual continua valendo por cima.",
    },
    {
      id: "A6", titulo: "Auditoria com django-simple-history",
      texto: "Nova dependência. Registra quem criou/alterou/excluiu oportunidades, metas, orçamentos, parâmetros, vínculos, carteiras, produtos e etapas, com antes/depois.",
    },
    {
      id: "A7", titulo: "Tarefas agendadas por comando + cron",
      texto: "O projeto não tem fila. Um comando `comercial_tarefas` idempotente roda a cada 10 min (cron/systemd ou Render Cron). Meu dia calcula pendências na hora, então funciona mesmo sem o job.",
    },
    {
      id: "A8", titulo: "Euro sempre convertido na hora",
      texto: "`valor_brl` é calculado pela taxa vigente do parâmetro (6,32), nunca gravado, exceto `valor_brl_no_fechamento` quando ganha. Formatação única: R$ 1.234.567,89 e € 22.575,00.",
    },
    {
      id: "A9", titulo: "Migração de dados reversível + conferência",
      texto: "Cartões viram oportunidades com `legado_card` apontando para o original; o reverso apaga só os migrados. `validar_migracao_comercial` compara quantidade e soma por carteira e etapa. Cartões sem próxima ação/previsão recebem valores provisórios e entram no filtro “Migradas a revisar”.",
    },
    {
      id: "A10", titulo: "Pós-venda fora da conversão",
      texto: "O cartão filho criado ao ganhar uma proposta repete o valor do pai. Ele não vira oportunidade: vira `Entrega` ligada à oportunidade ganha (Fase 6). Isso, junto com tirar ganhas/perdidas do pipeline, corrige a soma da CRITEQ (Brasilata).",
    },
    {
      id: "A11", titulo: "Abrir proposta com número automático",
      lista: [
        "Botão “Abrir proposta” em Orçamentos e na gaveta da oportunidade; o número é reservado na abertura.",
        "Formato: AA.MM.DD + tipo (ST, SC, TC, RV) + sequencial do ano + Empresa (Cidade-UF) + Serviço. Teste no simulador abaixo.",
        "Contador por ano com trava no banco: dois vendedores nunca recebem o mesmo número; número cancelado não é reaproveitado.",
        "Depois de aberta, a proposta é montada no SGI (GEXCON, RAVEN, genérico) ou recebe o arquivo feito fora.",
      ],
    },
  ];

  const TIPOS_PROPOSTA = [
    ["ST", "Suporte Técnico"], ["SC", "Suporte Comercial"], ["TC", "Tecnologia"], ["RV", "Software RAVEN"],
  ];

  const ETAPAS_NOVAS = [
    ["Prospecção", 5], ["Reunião agendada", 15], ["Proposta solicitada", 30],
    ["Proposta enviada", 45], ["Follow-up", 55], ["Aguardando desfecho", 70],
    ["Ganha", 100], ["Perdida", 0],
    ["Entrega (pós-venda, não vira oportunidade)", null],
    ["Oportunidade nova · cliente atual", 5],
  ];

  const MAPA_ETAPAS = [
    { sub: "Pré-vendas", de: "Captura", para: "Prospecção" },
    { sub: "Pré-vendas", de: "1º Contato", para: "Prospecção" },
    { sub: "Pré-vendas", de: "Retornar contato", para: "Prospecção" },
    { sub: "Pré-vendas", de: "Envio de material | Reunião", para: "Reunião agendada" },
    { sub: "Pré-vendas", de: "Follow Up", para: "Prospecção", obs: "D-07 (a)" },
    { sub: "Pré-vendas", de: "Sem oportunidade", para: "Perdida", obs: "Motivo “outro”, fora da taxa de ganho — D-07 (b)" },
    { sub: "Pré-vendas", de: "Concluído", para: "Proposta solicitada", obs: "Hoje o cartão já é movido para Negociações" },
    { sub: "Negociações", de: "Oportunidade confirmada", para: "Proposta solicitada" },
    { sub: "Negociações", de: "Elaborando proposta", para: "Proposta solicitada" },
    { sub: "Negociações", de: "Proposta enviada", para: "Proposta enviada" },
    { sub: "Negociações", de: "Follow Up", para: "Follow-up" },
    { sub: "Negociações", de: "Aguardando desfecho", para: "Aguardando desfecho" },
    { sub: "Negociações", de: "Proposta Ganha", para: "Ganha", obs: "ganha_em = data em que entrou na etapa" },
    { sub: "Negociações", de: "Proposta Perdida", para: "Perdida", obs: "Motivo “outro” (não havia motivo)" },
    { sub: "Pós-vendas", de: "Acompanhando serviço", para: "Entrega (pós-venda, não vira oportunidade)" },
    { sub: "Pós-vendas", de: "Serviço finalizado", para: "Entrega (pós-venda, não vira oportunidade)", obs: "ATC/PSC viram atestado e pesquisa" },
    { sub: "Pós-vendas", de: "Pós-venda finalizado", para: "Entrega (pós-venda, não vira oportunidade)" },
    { sub: "Pós-vendas", de: "Upsell", para: "Oportunidade nova · cliente atual", obs: "D-08" },
    { sub: "Pós-vendas", de: "Renovação", para: "Oportunidade nova · cliente atual", obs: "D-08" },
  ];

  const FASES = [
    { n: 1, titulo: "Fundação", escopo: "App `comercial`, flag, layout, grupos e permissões, Carteira, Produto, Vínculo, Parâmetro, Etapa, Oportunidade, Atividade, migração de dados, redirecionamentos, campos novos de Empresa/Contato, auditoria.", aceite: "Números antigos batem; pipeline sem ganhas/perdidas; vendedor não acessa o que não deve." },
    { n: 2, titulo: "Carteira e atividades", escopo: "Kanban (com select de etapa por teclado) e lista com Excel, gaveta da oportunidade, modal “Registrar atividade”, próxima ação obrigatória, modal de perda, Empresas/Contatos com filtros, lote e painel lateral, ficha com linha do tempo.", aceite: "Registrar uma ligação em menos de 15 s; tudo aparece na linha do tempo." },
    { n: 3, titulo: "Metas e Meu dia", escopo: "Meta e desdobramento, seed 2027, KPIs por agregação no banco, ritmo com feriados, cores, Meu dia, metas do vendedor e grade do gestor.", aceite: "Valores conferem com os registros; total 2027 = R$ 2.362.890,00." },
    { n: 4, titulo: "Orçamentos unificados", escopo: "Camada comum `Proposta`, lista única, vínculo obrigatório à oportunidade, status movendo o funil, montador genérico (.docx RSC), aprovação de desconto.", aceite: "GEXCON e RAVEN geram os mesmos arquivos de antes." },
    { n: 5, titulo: "Painel do gestor", escopo: "Todos os blocos da 6.7: pipeline, previsão, cobertura, críticas, mapa por UF com “Por que essa região?”, produto × vendedor, ligações × meta, funil ligação→venda, ganhos/perdas, origem e eventos, CAC.", aceite: "Números batem com consultas manuais de conferência." },
    { n: 6, titulo: "Prospecção, eventos e pós-venda", escopo: "Contas-alvo, investimentos mapeados, roteiro de descoberta, cadências, eventos com CSV e tarefas de 48 h, entregas, acompanhamentos, pesquisa por link, atestados, aditivos.", aceite: "Cadência gera tarefa no dia certo; evento gera as tarefas de 48 h." },
    { n: 7, titulo: "Outlook", escopo: "Conexão por usuário (MSAL), envio e rascunho, delta de e-mail e agenda, resumos e alertas, OUTLOOK-SETUP.md, apagar dados importados.", aceite: "Testado com rhuan.contato@rsccomercial.com; nada duplica; desconectar apaga tokens." },
  ];

  const RISCOS = [
    ["Base local vazia: migração nunca testada com dados reais", "Ensaiar com dump da produção antes de ligar a flag (D-01)"],
    ["Cartão filho de pós-venda duplica valores", "Pós-venda fora da conversão; teste específico"],
    ["Augusto, Denise, Eduard e Leonardo perdem acesso ao ligar a flag", "Confirmar a lista antes (D-03)"],
    ["Quem emite GEXCON fora do comercial perde acesso", "D-05"],
    ["Sem agendador: cadências, alertas e Outlook não rodam sozinhos", "Comando único + cron/Render Cron; Meu dia calcula na hora"],
    ["Disco efêmero no Render", "Arquivos gravados no banco, como já é feito"],
    ["Webhooks do Gmail sob /comercial/api/", "Excluídos da checagem de grupo; teste garante"],
    ["Desempenho com 5.000 oportunidades e 100.000 atividades", "Índices compostos, agregações no banco, cache de 60 s, seed de volume"],
    ["Webhooks do Graph exigem HTTPS estável", "Delta por polling; webhooks opcionais"],
  ];

  const DUVIDAS = [
    { id: "D-01", bloq: true, titulo: "Dump da produção para ensaiar a migração", texto: "A base local tem 1 empresa e 2 cartões; a produção tem os funis 1–19. Pode gerar um pg_dump (fora do repositório) para eu testar a migração e o validar_migracao_comercial com os dados reais?", padrao: "Sem dump, testo só com dados sintéticos e a migração não vai para produção." },
    { id: "D-02", fase: 6, titulo: "Onde o SGI roda hoje?", texto: "O repositório tem render.yaml (Render free), mas 3-128-90-127.nip.io é um IP da AWS. Se for EC2: há cron/systemd e quem faz o deploy?", padrao: "Comando comercial_tarefas a cada 10 min por cron/systemd, documentado para os dois cenários." },
    { id: "D-03", bloq: true, titulo: "Quem perde acesso ao Comercial", texto: "Hoje Augusto, Denise, Eduard e Leonardo também editam o Comercial. Com a Central, só Rhuan (gestor) e Jordan (vendedor) entram. Alguém deve ter leitura?", padrao: "Só Rhuan e Jordan." },
    { id: "D-04", titulo: "Superusuário fora dos grupos", texto: "A especificação diz 403 para todos fora dos grupos. Vale para superusuário?", padrao: "403; o superusuário se inclui no grupo pelo admin se precisar." },
    { id: "D-05", titulo: "Emissão de GEXCON/RAVEN fora do comercial", texto: "Hoje qualquer funcionário ativo emite. Alguém fora do comercial (ex.: Setor Técnico) emite proposta?", padrao: "Com a flag ligada, só os grupos comerciais emitem." },
    { id: "D-06", titulo: "Vínculos vendedor × carteira/produto/região", texto: "Quem atende cada carteira? Isso divide as metas anuais.", padrao: "Rhuan e Jordan em todas as carteiras → cada meta anual dividida por 2 (editável em Configurações)." },
    { id: "D-07", bloq: true, titulo: "Mapeamento das etapas", texto: "(a) Follow Up de pré-vendas vai para Prospecção ou Reunião agendada? (b) “Sem oportunidade” vira Perdida dentro ou fora da taxa de ganho? (c) Etapas padrão unificadas para todas as carteiras, ou manter as atuais por carteira?", padrao: "(a) Prospecção; (b) Perdida, fora da taxa de ganho; (c) etapas unificadas, guardando o nome original. Ajuste fino na tabela “Mapeamento de etapas”." },
    { id: "D-08", titulo: "Upsell e Renovação no pós-venda", texto: "Viram oportunidades novas ou ficam só como acompanhamento?", padrao: "Oportunidades abertas novas, origem “cliente atual”, na Fase 6." },
    { id: "D-09", titulo: "Moeda dos GEXCON já emitidos", texto: "O total_servicos está em euro? Não há campo de moeda.", padrao: "Euro." },
    { id: "D-10", titulo: "RAVEN em HTML e PDF do montador genérico", texto: "A RAVEN gera HTML, não .docx. PDF no servidor exige LibreOffice ou WeasyPrint (pesado para o Render free).", padrao: "RAVEN continua HTML; genérico gera .docx; PDF pela impressão do navegador." },
    { id: "D-11", titulo: "Número do orçamento de teste", texto: "A especificação cita 261126-1; na base local o GEXCON para a própria RSC é 261106-1.", padrao: "Marcar como teste todo orçamento da própria RSC e listar quais foram marcados." },
    { id: "D-12", titulo: "Outros produtos Gexcon", texto: "Treinamentos e dongles contam na meta?", padrao: "Só EFFECTS e RISKCURVES + EFFECTS têm meta; treinamentos somam no valor do orçamento." },
    { id: "D-13", titulo: "Integração Gmail atual", texto: "A prospecção automática por assunto e o pop-up de conexão continuam depois do Outlook?", padrao: "Continuam; o pop-up some para quem conectar a conta Microsoft." },
    { id: "D-14", titulo: "Feriados no ritmo", texto: "Há feriados estaduais/municipais a considerar?", padrao: "Nacionais + eventos tipo Feriado do calendário do vendedor." },
    { id: "D-15", titulo: "Comissão, bônus e custos do projeto", texto: "Os campos da “Proposta Ganha” atual vão para a Central?", padrao: "Copiados para um bloco “Fechamento” só leitura na oportunidade ganha." },
    { id: "D-17", fase: 4, titulo: "Sequencial do ano: único ou por tipo?", texto: "Um contador para ST, SC, TC e RV juntos, ou um contador para cada tipo? Quantos dígitos?", padrao: "Contador único por ano, 3 dígitos (26.12.19ST-042, depois 26.12.19RV-043)." },
    { id: "D-18", titulo: "Tipo das propostas Gexcon", texto: "A Gexcon (EFFECTS, RISKCURVES) não está na lista de tipos. Usa TC ou um tipo novo (ex.: GX)?", padrao: "TC (Tecnologia)." },
    { id: "D-19", titulo: "Revisão muda o código?", texto: "Revisão vira 26.12.19ST-042-R1 ou mantém o código e só registra “Rev. 01”?", padrao: "Mantém o código; o título do arquivo ganha “ - Rev. 01”." },
    { id: "D-20", fase: 4, titulo: "Numeração nova dentro dos documentos GEXCON e RAVEN", texto: "Hoje GEXCON e RAVEN numeram AAMMDD-n e esse número sai no .docx/HTML. A numeração nova substitui a antiga nesses documentos? Isso muda o arquivo gerado.", padrao: "Sim, toda proposta nova usa o formato novo; os números antigos ficam no histórico." },
    { id: "D-21", titulo: "Propostas ST e SC feitas fora do SGI", texto: "Essas propostas são montadas no Word?", padrao: "“Abrir proposta” reserva o número e permite anexar o arquivo pronto; o montador genérico é opcional." },
    { id: "D-22", titulo: "Antecipar a numeração", texto: "Entregar “Abrir proposta” logo depois da Fase 1, antes de metas e painéis?", padrao: "Fica na Fase 4, salvo pedido seu." },
    { id: "D-16", titulo: "Protótipo navegável", texto: "docs/prototipos/central-comercial-prototipo.html ainda não está no repositório.", padrao: "Sigo a especificação e a identidade do SGI até ele chegar." },
  ];

  // ------------------------------------------------------------------ estado

  function vazio() {
    return { decisoes: {}, fases: {}, duvidas: {}, etapas: {}, comentario: "" };
  }
  let estado = vazio();
  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE) || "null");
    if (salvo) estado = Object.assign(vazio(), salvo);
  } catch (e) { /* armazenamento indisponível: segue em memória */ }

  function salvar() {
    try { localStorage.setItem(CHAVE, JSON.stringify(estado)); } catch (e) { /* ignora */ }
    atualizarProgresso();
  }

  // ------------------------------------------------------------------ util

  function el(tag, attrs, filhos) {
    const n = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v);
    });
    (filhos || []).forEach((f) => f && n.append(f));
    return n;
  }

  // `código` em crase vira <code>
  function comCodigo(texto) {
    const frag = document.createDocumentFragment();
    texto.split(/(`[^`]+`)/).forEach((parte) => {
      if (parte.startsWith("`") && parte.endsWith("`")) frag.append(el("code", { text: parte.slice(1, -1) }));
      else if (parte) frag.append(document.createTextNode(parte));
    });
    return frag;
  }

  // Bloco Aprovado / Ajustar com campo de observação
  function blocoEscolha(grupo, id) {
    const atual = estado[grupo][id] || {};
    const obs = el("textarea", { rows: "2", placeholder: "O que você quer mudar?", "aria-label": "Observação" });
    obs.value = atual.obs || "";
    obs.addEventListener("input", () => {
      estado[grupo][id] = Object.assign({}, estado[grupo][id], { obs: obs.value });
      salvar();
    });

    const bOk = el("button", { type: "button", class: "b-ok", text: "Aprovado" });
    const bAj = el("button", { type: "button", class: "b-ajustar", text: "Ajustar" });
    const escolha = el("div", { class: "escolha" }, [bOk, bAj]);

    function aplicar(cartao) {
      const s = (estado[grupo][id] || {}).status;
      bOk.setAttribute("aria-pressed", String(s === "ok"));
      bAj.setAttribute("aria-pressed", String(s === "ajustar"));
      if (cartao) cartao.dataset.estado = s || "";
    }
    function marcar(status) {
      const ant = estado[grupo][id] || {};
      estado[grupo][id] = Object.assign({}, ant, { status: ant.status === status ? undefined : status });
      aplicar(escolha.closest(".item"));
      salvar();
      if (estado[grupo][id].status === "ajustar") obs.focus();
    }
    bOk.addEventListener("click", () => marcar("ok"));
    bAj.addEventListener("click", () => marcar("ajustar"));

    return { escolha, obs: el("div", { class: "obs" }, [obs]), aplicar };
  }

  // ------------------------------------------------------------------ render

  function renderDecisoes() {
    const alvo = document.getElementById("lista-decisoes");
    DECISOES.forEach((d) => {
      const b = blocoEscolha("decisoes", d.id);
      const corpo = d.lista
        ? el("ul", {}, d.lista.map((t) => el("li", {}, [comCodigo(t)])))
        : el("p", {}, [comCodigo(d.texto)]);
      const cartao = el("article", { class: "item" }, [
        el("h3", {}, [document.createTextNode(d.id + " · "), comCodigo(d.titulo)]),
        corpo, b.escolha, b.obs,
      ]);
      alvo.append(cartao);
      b.aplicar(cartao);
    });
  }

  function probDe(nome) {
    const e = ETAPAS_NOVAS.find(([n]) => n === nome);
    return e && e[1] !== null ? e[1] + "%" : "—";
  }

  function renderEtapas() {
    const corpo = document.getElementById("tabela-etapas");
    MAPA_ETAPAS.forEach((m, i) => {
      const chave = m.sub + "|" + m.de;
      const sel = el("select", { "aria-label": "Etapa nova para " + m.sub + " · " + m.de });
      ETAPAS_NOVAS.forEach(([nome]) => sel.append(el("option", { value: nome, text: nome })));
      sel.value = estado.etapas[chave] || m.para;
      const prob = el("td", { class: "prob", text: probDe(sel.value) });
      const linha = el("tr", {}, [
        el("td", { class: "subfunil", text: m.sub }),
        el("td", { text: m.de }),
        el("td", {}, [sel]),
        prob,
        el("td", { class: "nota", text: m.obs || "" }),
      ]);
      function marcarAlterada() {
        linha.classList.toggle("alterada", sel.value !== m.para);
        prob.textContent = probDe(sel.value);
      }
      sel.addEventListener("change", () => {
        if (sel.value === m.para) delete estado.etapas[chave];
        else estado.etapas[chave] = sel.value;
        marcarAlterada();
        salvar();
      });
      marcarAlterada();
      corpo.append(linha);
    });
  }

  function renderFases() {
    const alvo = document.getElementById("lista-fases");
    FASES.forEach((f) => {
      const id = "F" + f.n;
      const b = blocoEscolha("fases", id);
      const cartao = el("li", { class: "item" }, [
        el("div", { class: "fase-num", text: String(f.n), "aria-hidden": "true" }),
        el("div", { class: "fase-corpo" }, [
          el("h3", { text: "Fase " + f.n + " — " + f.titulo }),
          el("p", {}, [comCodigo(f.escopo)]),
          el("div", { class: "aceite", text: "Aceite: " + f.aceite }),
          b.escolha, b.obs,
        ]),
      ]);
      alvo.append(cartao);
      b.aplicar(cartao);
    });
  }

  function renderRiscos() {
    const corpo = document.getElementById("tabela-riscos");
    RISCOS.forEach(([r, m]) => corpo.append(el("tr", {}, [el("td", { text: r }), el("td", { text: m })])));
  }

  function renderDuvidas() {
    const alvo = document.getElementById("lista-duvidas");
    DUVIDAS.forEach((d) => {
      const atual = estado.duvidas[d.id] || {};
      const nome = "resp-" + d.id;
      const rPadrao = el("input", { type: "radio", name: nome, value: "padrao" });
      const rOutra = el("input", { type: "radio", name: nome, value: "outra" });
      if (atual.status === "padrao") rPadrao.checked = true;
      if (atual.status === "outra") rOutra.checked = true;

      const resp = el("textarea", { rows: "2", placeholder: "Sua resposta", "aria-label": "Resposta para " + d.id });
      resp.value = atual.resposta || "";

      const cartao = el("article", { class: "duvida", "data-id": d.id, "data-bloq": d.bloq ? "1" : "0" }, [
        el("div", { class: "duvida-topo" }, [
          el("span", { class: "duvida-id", text: d.id }),
          el("h3", { text: d.titulo }),
          d.bloq ? el("span", { class: "selo selo-bloq", text: "Bloqueante" }) : null,
          d.fase ? el("span", { class: "selo selo-fase", text: "Só para a Fase " + d.fase }) : null,
        ]),
        el("p", { text: d.texto }),
        el("div", { class: "padrao" }, [el("b", { text: "Padrão: " }), document.createTextNode(d.padrao)]),
        el("div", { class: "escolha", role: "radiogroup", "aria-label": "Resposta para " + d.id }, [
          el("label", {}, [rPadrao, document.createTextNode(" Aceito o padrão")]),
          el("label", {}, [rOutra, document.createTextNode(" Outra resposta")]),
        ]),
        el("div", { class: "obs" }, [resp]),
      ]);
      cartao.dataset.estado = atual.status || "";

      function mudar(status) {
        estado.duvidas[d.id] = Object.assign({}, estado.duvidas[d.id], { status });
        cartao.dataset.estado = status;
        salvar();
        aplicarFiltro();
        if (status === "outra") resp.focus();
      }
      rPadrao.addEventListener("change", () => mudar("padrao"));
      rOutra.addEventListener("change", () => mudar("outra"));
      resp.addEventListener("input", () => {
        estado.duvidas[d.id] = Object.assign({}, estado.duvidas[d.id], { resposta: resp.value });
        salvar();
      });
      alvo.append(cartao);
    });
  }

  // ------------------------------------------------------------------ simulador de numeração

  // Mesma regra que vai para o servidor (PLANO.md §2.3)
  function montarNumero(d) {
    const [ano, mes, dia] = (d.data || "").split("-");
    const data = ano ? ano.slice(2) + "." + mes + "." + dia : "AA.MM.DD";
    const seq = String(Math.max(1, parseInt(d.seq, 10) || 1)).padStart(3, "0");
    const codigo = data + d.tipo + "-" + seq;
    const cidade = (d.cidade || "").trim();
    const uf = (d.uf || "").trim().toUpperCase();
    const local = cidade && uf ? cidade + "-" + uf : cidade || uf;
    const empresa = (d.empresa || "").trim() || "Empresa";
    const partes = [codigo, local ? empresa + " (" + local + ")" : empresa];
    if ((d.servico || "").trim()) partes.push(d.servico.trim());
    const titulo = partes.join(" - ");
    return { codigo, titulo, arquivo: titulo.replace(/[\/\\:*?"<>|]/g, "-") };
  }

  function renderSimulador() {
    const f = document.getElementById("form-numero");
    const sel = f.elements.tipo;
    TIPOS_PROPOSTA.forEach(([sigla, nome]) => sel.append(el("option", { value: sigla, text: sigla + " — " + nome })));
    const hoje = new Date();
    f.elements.data.value = new Date(hoje.getTime() - hoje.getTimezoneOffset() * 60000).toISOString().slice(0, 10);

    function atualizar() {
      const dados = Object.fromEntries(new FormData(f).entries());
      const r = montarNumero(dados);
      document.getElementById("num-codigo").textContent = r.codigo;
      document.getElementById("num-titulo").textContent = r.titulo;
      document.getElementById("num-arquivo").textContent = r.arquivo + ".docx";
    }
    f.addEventListener("input", atualizar);
    atualizar();
  }

  // ------------------------------------------------------------------ filtros

  let filtro = "todas";
  function aplicarFiltro() {
    document.querySelectorAll(".duvida").forEach((c) => {
      const st = (estado.duvidas[c.dataset.id] || {}).status;
      let mostra = true;
      if (filtro === "bloqueantes") mostra = c.dataset.bloq === "1";
      if (filtro === "pendentes") mostra = !st;
      c.hidden = !mostra;
    });
  }
  document.querySelectorAll(".filtro").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll(".filtro").forEach((x) => x.classList.remove("ativo"));
      b.classList.add("ativo");
      filtro = b.dataset.filtro;
      aplicarFiltro();
    });
  });

  // ------------------------------------------------------------------ progresso

  function contar() {
    const dec = DECISOES.filter((d) => (estado.decisoes[d.id] || {}).status).length;
    const fas = FASES.filter((f) => (estado.fases["F" + f.n] || {}).status).length;
    const duv = DUVIDAS.filter((d) => (estado.duvidas[d.id] || {}).status).length;
    const bloqOk = DUVIDAS.filter((d) => d.bloq && (estado.duvidas[d.id] || {}).status).length;
    const bloqTotal = DUVIDAS.filter((d) => d.bloq).length;
    return { dec, fas, duv, bloqOk, bloqTotal, etapasAlt: Object.keys(estado.etapas).length };
  }

  function atualizarProgresso() {
    const c = contar();
    const total = DECISOES.length + FASES.length + DUVIDAS.length;
    const feitos = c.dec + c.fas + c.duv;
    document.getElementById("progresso-texto").textContent = feitos + " de " + total + " itens revisados";
    document.getElementById("progresso-barra").style.width = Math.round((feitos / total) * 100) + "%";

    const rotulos = {
      decisoes: c.dec + "/" + DECISOES.length,
      fases: c.fas + "/" + FASES.length,
      duvidas: c.duv + "/" + DUVIDAS.length,
      etapas: c.etapasAlt ? c.etapasAlt + " alt." : "",
    };
    document.querySelectorAll("[data-conta]").forEach((s) => { s.textContent = rotulos[s.dataset.conta]; });

    const fase1 = (estado.fases.F1 || {}).status;
    const itens = [
      [c.bloqOk === c.bloqTotal, "Dúvidas bloqueantes respondidas (" + c.bloqOk + "/" + c.bloqTotal + ")", true],
      [fase1 === "ok", "Fase 1 aprovada", true],
      [c.dec === DECISOES.length, "Decisões de arquitetura revisadas (" + c.dec + "/" + DECISOES.length + ")", false],
      [c.fas === FASES.length, "Fases revisadas (" + c.fas + "/" + FASES.length + ")", false],
      [c.duv === DUVIDAS.length, "Todas as dúvidas respondidas (" + c.duv + "/" + DUVIDAS.length + ")", false],
    ];
    const ul = document.getElementById("checagem");
    ul.innerHTML = "";
    itens.forEach(([ok, texto, obrigatorio]) => {
      ul.append(el("li", { class: ok ? "feito" : obrigatorio ? "falta" : "", text: texto + (obrigatorio && !ok ? " — obrigatório para liberar" : "") }));
    });
  }

  // ------------------------------------------------------------------ resposta

  function gerarTexto() {
    const c = contar();
    const fase1 = (estado.fases.F1 || {}).status;
    const liberada = c.bloqOk === c.bloqTotal && fase1 === "ok";
    const L = [];
    L.push("REVISÃO DO PLANO — CENTRAL COMERCIAL (Fase 0)");
    L.push("");
    L.push(liberada ? "Resultado: FASE 1 LIBERADA." : "Resultado: Fase 1 AINDA NÃO liberada (faltam itens obrigatórios).");

    function secao(titulo, lista, grupo, chaveDe, nomeDe) {
      const linhas = [];
      lista.forEach((x) => {
        const s = estado[grupo][chaveDe(x)] || {};
        if (s.status === "ajustar") linhas.push("- " + nomeDe(x) + ": AJUSTAR" + (s.obs ? " — " + s.obs.trim() : ""));
        else if (!s.status) linhas.push("- " + nomeDe(x) + ": não revisado");
      });
      const aprovados = lista.filter((x) => (estado[grupo][chaveDe(x)] || {}).status === "ok").map(chaveDe);
      L.push("");
      L.push(titulo);
      if (aprovados.length) L.push("Aprovados: " + aprovados.join(", "));
      linhas.forEach((l) => L.push(l));
    }
    secao("DECISÕES", DECISOES, "decisoes", (d) => d.id, (d) => d.id + " " + d.titulo.replace(/`/g, ""));
    secao("FASES", FASES, "fases", (f) => "F" + f.n, (f) => "Fase " + f.n + " (" + f.titulo + ")");

    L.push("");
    L.push("MAPEAMENTO DE ETAPAS");
    const alts = Object.entries(estado.etapas);
    if (!alts.length) L.push("Aprovado como proposto.");
    alts.forEach(([k, v]) => L.push("- " + k.replace("|", " · ") + " → " + v));

    L.push("");
    L.push("DÚVIDAS");
    DUVIDAS.forEach((d) => {
      const s = estado.duvidas[d.id] || {};
      let r = "sem resposta";
      if (s.status === "padrao") r = "aceito o padrão";
      if (s.status === "outra") r = (s.resposta || "").trim() || "outra resposta (não preenchida)";
      L.push("- " + d.id + (d.bloq ? " [bloqueante]" : "") + ": " + r);
    });

    const geral = (estado.comentario || "").trim();
    if (geral) { L.push(""); L.push("COMENTÁRIO GERAL"); L.push(geral); }
    return L.join("\n");
  }

  const comentario = document.getElementById("comentario-geral");
  comentario.value = estado.comentario || "";
  comentario.addEventListener("input", () => { estado.comentario = comentario.value; salvar(); });

  document.getElementById("btn-gerar").addEventListener("click", () => {
    document.getElementById("saida").textContent = gerarTexto();
    const bloco = document.getElementById("saida-bloco");
    bloco.hidden = false;
    bloco.scrollIntoView({ behavior: "smooth", block: "nearest" });
  });

  document.getElementById("btn-copiar").addEventListener("click", async (ev) => {
    const texto = document.getElementById("saida").textContent;
    const btn = ev.currentTarget;
    try {
      await navigator.clipboard.writeText(texto);
      btn.textContent = "Copiado";
    } catch (e) {
      const r = document.createRange();
      r.selectNodeContents(document.getElementById("saida"));
      const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      btn.textContent = "Selecionado — use Ctrl+C";
    }
    setTimeout(() => { btn.textContent = "Copiar"; }, 2000);
  });

  document.getElementById("btn-limpar").addEventListener("click", () => {
    if (!confirm("Apagar todas as marcações e respostas desta revisão?")) return;
    estado = vazio();
    try { localStorage.removeItem(CHAVE); } catch (e) { /* ignora */ }
    location.reload();
  });

  // ------------------------------------------------------------------ início

  renderDecisoes();
  renderEtapas();
  renderFases();
  renderRiscos();
  renderSimulador();
  renderDuvidas();
  aplicarFiltro();
  atualizarProgresso();
})();
