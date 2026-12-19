/* Central Comercial — protótipo navegável (dados fictícios).
   Reproduz as regras aprovadas no PLANO.md: próxima ação obrigatória, motivo de perda,
   valor final ao ganhar (A10), oportunidades por ano (A1), permissões de gestor/vendedor (A2),
   atividades a fazer como no SGI (A7) e número automático de proposta (A11). */
(function () {
  "use strict";

  const CHAVE = "central-comercial-prototipo-v1";

  // ------------------------------------------------------------------ datas
  const HOJE = new Date(); HOJE.setHours(12, 0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  const isoData = (d) => d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  const HOJE_ISO = isoData(HOJE);
  function diaRel(n) { const d = new Date(HOJE); d.setDate(d.getDate() + n); return isoData(d); }
  function dtRel(n, h = 10, m = 0) { const d = new Date(HOJE); d.setDate(d.getDate() + n); d.setHours(h, m, 0, 0); return d.toISOString(); }
  const paraData = (iso) => { const [a, m, d] = iso.slice(0, 10).split("-").map(Number); return new Date(a, m - 1, d, 12); };
  const fmtData = (iso) => { if (!iso) return "—"; const d = iso.length > 10 ? new Date(iso) : paraData(iso); return pad(d.getDate()) + "/" + pad(d.getMonth() + 1) + "/" + d.getFullYear(); };
  const fmtCurta = (iso) => { if (!iso) return "—"; const d = iso.length > 10 ? new Date(iso) : paraData(iso); return pad(d.getDate()) + "/" + pad(d.getMonth() + 1); };
  const fmtHora = (iso) => { const d = new Date(iso); return pad(d.getHours()) + ":" + pad(d.getMinutes()); };
  const diasEntre = (a, b) => Math.round((paraData(b) - paraData(a)) / 86400000);
  const ano = (iso) => Number(iso.slice(0, 4));
  const SEG = (() => { const d = new Date(HOJE); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; })();
  const SEG_ISO = isoData(SEG);
  const DOM_ISO = (() => { const d = new Date(SEG); d.setDate(d.getDate() + 6); return isoData(d); })();
  const naSemana = (iso, deslocSemanas = 0) => {
    const ini = new Date(SEG); ini.setDate(ini.getDate() + 7 * deslocSemanas);
    const fim = new Date(ini); fim.setDate(fim.getDate() + 6);
    const d = iso.slice(0, 10); return d >= isoData(ini) && d <= isoData(fim);
  };
  function ritmoSemana() { const dow = (HOJE.getDay() + 6) % 7; return Math.min(5, dow + 1) / 5; }
  function ritmoMes() {
    const a = HOJE.getFullYear(), m = HOJE.getMonth(); let uteis = 0, passados = 0;
    for (let d = 1; d <= new Date(a, m + 1, 0).getDate(); d++) {
      const dt = new Date(a, m, d, 12); const w = dt.getDay();
      if (w === 0 || w === 6 || FERIADOS.includes(isoData(dt))) continue;
      uteis++; if (dt <= HOJE) passados++;
    }
    return uteis ? passados / uteis : 0;
  }
  const FERIADOS = [HOJE.getFullYear() + "-12-25", HOJE.getFullYear() + "-11-20", HOJE.getFullYear() + "-11-15"];

  // ------------------------------------------------------------------ formatação
  const fmtNum = (v, c = 2) => Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
  const brl = (v) => "R$ " + fmtNum(v);
  const eur = (v) => "€ " + fmtNum(v);
  const pctF = (v, c = 0) => fmtNum(v * 100, c) + "%";
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // ------------------------------------------------------------------ catálogo fixo
  const ETAPAS = [
    { id: 1, nome: "Prospecção", fase: "Pré-vendas", prob: 0.05, tipo: "aberta" },
    { id: 2, nome: "Reunião agendada", fase: "Pré-vendas", prob: 0.15, tipo: "aberta" },
    { id: 3, nome: "Proposta solicitada", fase: "Negociação", prob: 0.30, tipo: "aberta" },
    { id: 4, nome: "Proposta enviada", fase: "Negociação", prob: 0.45, tipo: "aberta" },
    { id: 5, nome: "Follow-up", fase: "Negociação", prob: 0.55, tipo: "aberta" },
    { id: 6, nome: "Aguardando desfecho", fase: "Negociação", prob: 0.70, tipo: "aberta" },
    { id: 7, nome: "Ganha", fase: "Fechamento", prob: 1, tipo: "ganha" },
    { id: 8, nome: "Perdida", fase: "Fechamento", prob: 0, tipo: "perdida" },
  ];
  const etapa = (id) => ETAPAS.find((e) => e.id === id);
  const CARTEIRAS = [
    { id: "dpr", nome: "DPR Engenharia", cor: "#003F86", moeda: "BRL" },
    { id: "gexcon", nome: "Gexcon", cor: "#C8102E", moeda: "EUR" },
    { id: "raven", nome: "RAVEN", cor: "#6D28D9", moeda: "BRL" },
    { id: "otiline", nome: "OTILINE", cor: "#0092BF", moeda: "BRL" },
    { id: "rsc", nome: "RSC Engenharia", cor: "#008376", moeda: "BRL" },
    { id: "blenddyn", nome: "BlendDyn", cor: "#D97706", moeda: "BRL" },
    { id: "criteq", nome: "CRITEQ", cor: "#475569", moeda: "BRL" },
  ];
  const carteira = (id) => CARTEIRAS.find((c) => c.id === id);
  const PRODUTOS = [
    { id: "dpr-proj", cart: "dpr", nome: "Projetos", tipoProp: "" },
    { id: "gx-e", cart: "gexcon", nome: "EFFECTS", tipoProp: "TC" },
    { id: "gx-re", cart: "gexcon", nome: "RISKCURVES + EFFECTS", tipoProp: "TC" },
    { id: "rv-ind", cart: "raven", nome: "RAVEN Indústria", tipoProp: "RV" },
    { id: "rv-cons", cart: "raven", nome: "RAVEN Consultoria", tipoProp: "RV" },
    { id: "oti", cart: "otiline", nome: "OTILINE software", tipoProp: "" },
    { id: "rsc-ca", cart: "rsc", nome: "Classificação de áreas", tipoProp: "ST" },
  ];
  const produto = (id) => PRODUTOS.find((p) => p.id === id);
  const TIPOS_PROPOSTA = { ST: "Suporte Técnico", SC: "Suporte Comercial", TC: "Tecnologia", RV: "Software RAVEN" };
  const MOTIVOS = { preco: "Preço", prazo: "Prazo", concorrente: "Concorrente", sem_orcamento: "Sem orçamento", sem_resposta: "Sem resposta", escopo: "Escopo não atendido", outro: "Outro" };
  const ORIGENS = { ligacao: "Ligação", email: "E-mail", linkedin: "LinkedIn", webinar: "Webinar", workshop: "Workshop", evento: "Evento", indicacao: "Indicação", parceiro: "Parceiro", site: "Site", cliente_atual: "Cliente atual", lista: "Lista", gexcon: "Gexcon", live_raven: "Live RAVEN", outro: "Outro" };
  const TIPOS_ATV = { ligacao: "Ligação", email: "E-mail", whatsapp: "WhatsApp", reuniao: "Reunião", visita: "Visita técnica", follow_up: "Follow-up", tarefa: "Tarefa", proposta: "Proposta emitida", pediu_proposta: "Cliente pediu proposta", mudanca_etapa: "Mudança de etapa", nota: "Anotação" };
  const RESULTADOS = {
    ligacao: { atendeu: "Atendeu e conversou", nao_atendeu: "Não atendeu", caixa_postal: "Caixa postal", agendou_reuniao: "Agendou reunião", sem_interesse: "Sem interesse" },
    reuniao: { realizada: "Realizada", remarcada: "Remarcada", nao_compareceu: "Não compareceu" },
    visita: { realizada: "Realizada", remarcada: "Remarcada" },
    email: { enviado: "Enviado", respondido: "Respondido" },
    whatsapp: { enviado: "Enviado", respondido: "Respondido" },
  };
  const TIPOS_CONTATO = ["ligacao", "email", "whatsapp", "reuniao", "visita", "follow_up", "proposta", "pediu_proposta"];

  // Metas 2027 (seção 7.3)
  const METAS_ANO = [
    { cart: "dpr", prod: "dpr-proj", rotulo: "DPR — projetos", qtd: 12, valor: 750000, moeda: "BRL", regra: "ou", qtdRotulo: "projetos novos" },
    { cart: "gexcon", prod: "gx-re", rotulo: "Gexcon — RISKCURVES + EFFECTS", qtd: 2, valor: 64500, moeda: "EUR", regra: "e", qtdRotulo: "clientes novos" },
    { cart: "gexcon", prod: "gx-e", rotulo: "Gexcon — EFFECTS", qtd: 6, valor: 45000, moeda: "EUR", regra: "e", qtdRotulo: "5 novos + 1 renovação" },
    { cart: "rsc", prod: null, rotulo: "RSC Engenharia", qtd: null, valor: 260000, moeda: "BRL", regra: "—" },
    { cart: "otiline", prod: "oti", rotulo: "OTILINE — software", qtd: 15, valor: 187500, moeda: "BRL", regra: "e", qtdRotulo: "unidades industriais" },
    { cart: "raven", prod: "rv-cons", rotulo: "RAVEN — consultorias", qtd: 8, valor: 124000, moeda: "BRL", regra: "e", qtdRotulo: "consultorias" },
    { cart: "blenddyn", prod: null, rotulo: "BlendDyn", qtd: null, valor: 120000, moeda: "BRL", regra: "—" },
    { cart: "criteq", prod: null, rotulo: "CRITEQ", qtd: null, valor: 120000, moeda: "BRL", regra: "—" },
    { cart: "raven", prod: "rv-ind", rotulo: "RAVEN — indústrias", qtd: 3, valor: 109350, moeda: "BRL", regra: "e", qtdRotulo: "indústrias" },
  ];

  // ------------------------------------------------------------------ dados fictícios
  function rng(seed) { return function () { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  function seed() {
    const vendedores = [
      { id: 1, nome: "Rhuan Floriano", ini: "RF", gestor: true },
      { id: 2, nome: "Jordan C. Metzner", ini: "JM", gestor: false },
      { id: 3, nome: "Boliveira", ini: "BO", gestor: false },
    ];
    const E = [
      ["Usina Vale Verde", "Sertãozinho", "SP", "Biocombustíveis", "cliente_ativo", 1, true],
      ["Terminal Porto Sul", "Paranaguá", "PR", "Terminais de combustíveis", "prospect", 2, true],
      ["Agroindustrial Campos Gerais", "Ponta Grossa", "PR", "Agro / poeiras", "prospect", 3, true],
      ["Petroquímica Litoral", "Camaçari", "BA", "Química", "cliente_ativo", 1, false],
      ["Biogás Cerrado", "Rio Verde", "GO", "Biocombustíveis", "prospect", 2, true],
      ["Etanol de Milho Centro-Oeste", "Sorriso", "MT", "Biocombustíveis", "prospect", 1, true],
      ["Moinho Planalto", "Cascavel", "PR", "Agro / poeiras", "prospect", 3, true],
      ["Delta Risco Consultoria", "São Paulo", "SP", "Consultorias", "cliente_ativo", 2, false],
      ["Refinaria Atlântica", "Duque de Caxias", "RJ", "Óleo e gás", "prospect", 1, true],
      ["Fertilizantes Serra", "Uberaba", "MG", "Química", "prospect", 3, false],
      ["Terminal Norte Granéis", "São Luís", "MA", "Terminais de combustíveis", "prospect", 2, false],
      ["Cervejaria Montanha", "Juiz de Fora", "MG", "Alimentos", "cliente_ativo", 1, false],
      ["Celulose Rio Claro", "Três Lagoas", "MS", "Papel e celulose", "prospect", 2, true],
      ["Horizonte EPC Engenharia", "Curitiba", "PR", "Consultorias", "prospect", 3, true],
      ["Laticínios Serra Azul", "Chapecó", "SC", "Alimentos", "prospect", 3, true],
      ["Grãos do Oeste", "Toledo", "PR", "Agro / poeiras", "prospect", 2, true],
    ];
    const empresas = E.map((e, i) => ({ id: i + 1, nome: e[0], cidade: e[1], uf: e[2], segmento: e[3], status: e[4], dono: e[5], contaAlvo: e[6] }));
    const N = ["Carla Mendes", "Paulo Furtado", "Juliana Prado", "Marcos Teixeira", "Renata Lobo", "Ricardo Nunes", "Fernanda Kuhn", "André Sales", "Beatriz Lima", "Thiago Rocha", "Luana Pires", "Eduardo Moraes", "Sofia Arruda", "Gustavo Reis", "Helena Duarte", "Rafael Cunha"];
    const P = ["Gerente de HSE", "Engenheiro de processos", "Coordenadora de manutenção", "Diretor industrial", "Compras", "Gerente de engenharia"];
    const contatos = empresas.map((e, i) => ({ id: i + 1, empresa: e.id, nome: N[i], cargo: P[i % P.length], papel: ["decisor", "tecnico", "hse", "processos"][i % 4] }));

    // [empresa, carteira, produto, resp, etapa, moeda, valor, previsão (dias), próxima ação, data (dias), último contato (dias), extra]
    const O = [
      [1, "rsc", "rsc-ca", 1, 5, "BRL", 48000, 20, "Ligar para confirmar escopo", -2, -9],
      [2, "dpr", "dpr-proj", 2, 3, "BRL", 95000, 45, "Enviar proposta técnica", 0, -3],
      [3, "rsc", "rsc-ca", 3, 2, "BRL", 36000, 60, "Reunião de descoberta", 2, -1],
      [4, "gexcon", "gx-re", 1, 6, "EUR", 32250, 12, "Cobrar decisão do comitê", 1, -16],
      [5, "raven", "rv-ind", 2, 4, "BRL", 36450, 30, "Follow-up da proposta", -1, -6],
      [6, "raven", "rv-ind", 1, 1, "BRL", 36450, 85, "Primeira ligação", 0, null],
      [7, "rsc", "rsc-ca", 3, 5, "BRL", 28000, 25, "Retomar contato com manutenção", 3, -11],
      [8, "gexcon", "gx-e", 2, 7, "EUR", 9000, -40, "", null, -40, { final: 8550, ganha: -40 }],
      [9, "dpr", "dpr-proj", 1, 4, "BRL", 180000, 70, "Apresentar escopo revisado", 5, -4],
      [10, "otiline", "oti", 3, 3, "BRL", 37500, 40, "Enviar questionário técnico", -3, -20],
      [11, "dpr", "dpr-proj", 2, 8, "BRL", 120000, -25, "", null, -26, { motivo: "preco", perdida: -25 }],
      [12, "criteq", null, 1, 7, "BRL", 45000, -70, "", null, -70, { final: 41000, ganha: -70 }],
      [13, "blenddyn", null, 2, 2, "BRL", 60000, 95, "Visita técnica à planta", 1, -2],
      [14, "raven", "rv-cons", 3, 4, "BRL", 15500, 15, "Ligar sobre a proposta", 0, -8],
      [1, "gexcon", "gx-e", 1, 5, "EUR", 9000, 35, "Confirmar renovação da licença", 4, -5],
      [4, "rsc", "rsc-ca", 1, 7, "BRL", 85000, -10, "", null, -10, { final: 79000, ganha: -10 }],
      [5, "dpr", "dpr-proj", 2, 1, "BRL", 75000, 190, "Mapear projeto de ampliação", 7, null],
      [7, "criteq", null, 3, 8, "BRL", 22000, -50, "", null, -52, { motivo: "sem_resposta", perdida: -50 }],
      [6, "otiline", "oti", 1, 3, "BRL", 12500, 58, "Agendar demonstração", 2, -12],
      [9, "gexcon", "gx-re", 1, 2, "EUR", 33000, 130, "Reunião com a engenharia", 6, -3],
      [15, "rsc", "rsc-ca", 3, 1, "BRL", 32000, 75, "Ligar para o gerente de HSE", -1, null],
      [16, "dpr", "dpr-proj", 2, 2, "BRL", 64000, 110, "Preparar reunião de escopo", 3, -4],
    ];
    const oportunidades = O.map((o, i) => {
      const extra = o[11] || {};
      const emp = empresas.find((e) => e.id === o[0]);
      return {
        id: i + 1, empresa: o[0], contato: o[0], carteira: o[1], produto: o[2], resp: o[3], etapa: o[4],
        titulo: (o[2] ? produto(o[2]).nome : carteira(o[1]).nome) + " — " + emp.nome,
        moeda: o[5], valor: o[6], valorFinal: extra.final ?? null, prob: null, previsao: diaRel(o[7]),
        origem: ["ligacao", "indicacao", "webinar", "cliente_atual", "lista", "gexcon"][i % 6],
        proxAcao: o[8], proxData: o[9] === null ? null : diaRel(o[9]), ultimoContato: o[10] === null ? null : dtRel(o[10], 15),
        motivoPerda: extra.motivo || "", detalhePerda: "", ganhaEm: extra.ganha != null ? dtRel(extra.ganha) : null,
        perdidaEm: extra.perdida != null ? dtRel(extra.perdida) : null, criada: dtRel(-60 + i), etapaDesde: dtRel(Math.min(-1, o[10] ?? -3)),
      };
    });

    // Atividades concluídas: 8 semanas de histórico por vendedor + semana atual
    const r = rng(7); const atividades = []; let aid = 1;
    const perfil = { 1: [0.78, 0.84], 2: [0.95, 0.88], 3: [0.55, 0.7] };
    const dowHoje = (HOJE.getDay() + 6) % 7;
    for (const v of vendedores) {
      for (let s = -8; s <= 0; s++) {
        const diasNaSemana = s === 0 ? Math.min(5, dowHoje + 1) : 5;
        const total = Math.round(40 * perfil[v.id][0] * (0.8 + r() * 0.4) * (diasNaSemana / 5));
        for (let k = 0; k < total; k++) {
          const d = new Date(SEG); d.setDate(d.getDate() + 7 * s + Math.floor(r() * diasNaSemana)); d.setHours(8 + Math.floor(r() * 9), Math.floor(r() * 60));
          if (d > new Date()) d.setTime(Date.now() - 3600000);
          const empId = 1 + Math.floor(r() * empresas.length);
          const res = r(); const resultado = res < 0.45 ? "atendeu" : res < 0.7 ? "nao_atendeu" : res < 0.8 ? "caixa_postal" : res < 0.88 ? "agendou_reuniao" : "sem_interesse";
          atividades.push({ id: aid++, tipo: "ligacao", status: "concluida", resultado, material: r() < perfil[v.id][1], dataHora: d.toISOString(), vendedor: v.id, empresa: empId, oportunidade: null, titulo: "", anotacao: "", origem: "manual" });
        }
        const fups = Math.round((v.id === 3 ? 5 : 9) * (0.7 + r() * 0.5) * (diasNaSemana / 5));
        const minhasNeg = oportunidades.filter((o) => o.resp === v.id && [3, 4, 5, 6].includes(o.etapa));
        for (let k = 0; k < fups && minhasNeg.length; k++) {
          const o = minhasNeg[k % minhasNeg.length];
          const d = new Date(SEG); d.setDate(d.getDate() + 7 * s + Math.floor(r() * diasNaSemana)); d.setHours(9 + Math.floor(r() * 8));
          if (d > new Date()) d.setTime(Date.now() - 7200000);
          atividades.push({ id: aid++, tipo: ["email", "follow_up", "whatsapp"][k % 3], status: "concluida", resultado: "enviado", material: false, dataHora: d.toISOString(), vendedor: v.id, empresa: o.empresa, oportunidade: o.id, titulo: "", anotacao: "", origem: "manual" });
        }
        const reun = Math.round((v.id === 3 ? 1 : 3) * (0.6 + r() * 0.8) * (diasNaSemana / 5));
        for (let k = 0; k < reun; k++) {
          const d = new Date(SEG); d.setDate(d.getDate() + 7 * s + Math.floor(r() * diasNaSemana)); d.setHours(10 + k);
          if (d > new Date()) d.setTime(Date.now() - 10800000);
          atividades.push({ id: aid++, tipo: "reuniao", status: "concluida", resultado: r() < 0.82 ? "realizada" : "nao_compareceu", material: false, dataHora: d.toISOString(), vendedor: v.id, empresa: 1 + Math.floor(r() * empresas.length), oportunidade: null, titulo: "", anotacao: "", origem: "manual" });
          if (r() < 0.4) atividades.push({ id: aid++, tipo: "pediu_proposta", status: "concluida", resultado: "", material: false, dataHora: d.toISOString(), vendedor: v.id, empresa: 1, oportunidade: null, titulo: "", anotacao: "", origem: "manual" });
        }
      }
    }
    // Reuniões agendadas por ligação nesta semana (placar representativo)
    [[1, 3], [2, 4], [3, 1]].forEach(([vid, n]) => {
      for (let k = 0; k < n; k++) {
        const d = new Date(SEG); d.setDate(d.getDate() + Math.min(k, dowHoje)); d.setHours(11 + k, 15);
        if (d > new Date()) d.setTime(Date.now() - 1800000 * (k + 1));
        atividades.push({ id: aid++, tipo: "ligacao", status: "concluida", resultado: "agendou_reuniao", material: true, dataHora: d.toISOString(), vendedor: vid, empresa: 1 + ((vid * 5 + k) % empresas.length), oportunidade: null, titulo: "", anotacao: "", origem: "manual" });
      }
    });
    // Próximas ações viram atividades a fazer (ajuste A7)
    oportunidades.filter((o) => etapa(o.etapa).tipo === "aberta" && o.proxData).forEach((o) => {
      atividades.push({ id: aid++, tipo: o.etapa <= 2 ? "ligacao" : "follow_up", status: "a_fazer", prioridade: o.proxData < HOJE_ISO ? "alta" : "normal", dataPrevista: o.proxData, titulo: o.proxAcao, vendedor: o.resp, empresa: o.empresa, oportunidade: o.id, anotacao: "", origem: "sistema", proxAcaoDe: o.id });
    });
    // Reuniões a fazer
    [[3, 3, 2, 10], [13, 2, 1, 14], [9, 1, 6, 9], [16, 2, 3, 15]].forEach(([emp, vend, dias, hora]) => {
      atividades.push({ id: aid++, tipo: "reuniao", status: "a_fazer", resultado: "agendada", prioridade: "normal", dataPrevista: diaRel(dias), horaPrevista: pad(hora) + ":00", titulo: "Reunião com " + contatos[emp - 1].nome, vendedor: vend, empresa: emp, oportunidade: oportunidades.find((o) => o.empresa === emp && etapa(o.etapa).tipo === "aberta")?.id || null, anotacao: "", origem: "manual" });
    });
    // Histórico das oportunidades (para a linha do tempo)
    oportunidades.forEach((o) => {
      atividades.push({ id: aid++, tipo: "mudanca_etapa", status: "concluida", titulo: "Etapa: → " + etapa(o.etapa).nome, dataHora: o.etapaDesde, vendedor: o.resp, empresa: o.empresa, oportunidade: o.id, anotacao: "", origem: "sistema" });
    });

    const a = HOJE.getFullYear() % 100;
    const propostas = [
      { id: 1, codigo: `${a}.11.03TC-038`, servico: "RISKCURVES + EFFECTS", tipo: "TC", seq: 38, ano: HOJE.getFullYear(), oportunidade: 4, status: "enviada", valor: 32250, moeda: "EUR", criada: dtRel(-46), resp: 1 },
      { id: 2, codigo: `${a}.11.20RV-040`, servico: "RAVEN Indústria", tipo: "RV", seq: 40, ano: HOJE.getFullYear(), oportunidade: 5, status: "enviada", valor: 36450, moeda: "BRL", criada: dtRel(-29), resp: 2 },
      { id: 3, codigo: `${a}.12.02RV-041`, servico: "RAVEN Consultoria", tipo: "RV", seq: 41, ano: HOJE.getFullYear(), oportunidade: 14, status: "emitida", valor: 15500, moeda: "BRL", criada: dtRel(-17), resp: 3 },
    ];
    // Propostas desta semana para o placar
    propostas.push({ id: 4, codigo: `${a}.${pad(paraData(diaRel(-1)).getMonth() + 1)}.${pad(paraData(diaRel(-1)).getDate())}ST-042`, servico: "Classificação de áreas", tipo: "ST", seq: 42, ano: HOJE.getFullYear(), oportunidade: 1, status: "emitida", valor: 48000, moeda: "BRL", criada: dtRel(-1), resp: 1 });

    return { versao: 1, config: configPadrao(vendedores), vendedores, empresas, contatos, oportunidades, atividades, propostas, contador: { [HOJE.getFullYear()]: 42 }, taxaEuro: 6.32, proxId: { opp: 100, atv: aid + 1, prop: 10 } };
  }

  // Metas e percentuais editáveis pelo gestor (tela Gestão de metas)
  function configPadrao(vendedores) {
    const n = vendedores.length; const base = Math.floor(10000 / n) / 100;
    const partes = Object.fromEntries(vendedores.map((v, i) => [v.id, i === n - 1 ? Math.round((100 - base * (n - 1)) * 100) / 100 : base]));
    return {
      semana: { ligacoes: 40, materiaisPct: 85, reunioes: 4, followups: 10, propostas: 2 },
      mes: { propostas: 8, noshowMax: 20, solicitacaoMin: 35 },
      semaforo: { verde: 7, amarelo: 14 }, descontoAprov: 10,
      prob: Object.fromEntries(ETAPAS.filter((e) => e.tipo === "aberta").map((e) => [e.id, Math.round(e.prob * 100)])),
      anoMetas: 2027, metasAno: METAS_ANO.map((m) => ({ ...m, partes: { ...partes } })), log: [],
    };
  }

  // ------------------------------------------------------------------ estado
  let D;
  try { D = JSON.parse(localStorage.getItem(CHAVE) || "null"); } catch (e) { D = null; }
  if (!D || D.versao !== 1) D = seed();
  if (!D.config) D.config = configPadrao(D.vendedores);
  const C = () => D.config;
  const ui = { usuario: 1, verComo: 1, pagina: "meu-dia", visao: "quadro", filtros: { ano: String(HOJE.getFullYear()), carteira: "", resp: "", busca: "", etapa: "", escopo: "minhas" }, ordem: { campo: "proxData", dir: 1 } };
  try { Object.assign(ui, JSON.parse(sessionStorage.getItem(CHAVE + "-ui") || "{}")); } catch (e) { /* ignora */ }
  function salvar() {
    try { localStorage.setItem(CHAVE, JSON.stringify(D)); sessionStorage.setItem(CHAVE + "-ui", JSON.stringify(ui)); } catch (e) { /* sem armazenamento */ }
  }

  const eu = () => D.vendedores.find((v) => v.id === ui.usuario);
  const souGestor = () => eu().gestor;
  const visto = () => (souGestor() ? ui.verComo : ui.usuario);
  const vend = (id) => D.vendedores.find((v) => v.id === id);
  const emp = (id) => D.empresas.find((e) => e.id === id);
  const opp = (id) => D.oportunidades.find((o) => o.id === id);
  const podeEditar = (o) => souGestor() || o.resp === ui.usuario;

  // ------------------------------------------------------------------ cálculos
  const valorNegocio = (o) => (etapa(o.etapa).tipo === "ganha" && o.valorFinal != null ? o.valorFinal : o.valor);
  const valorBRL = (o) => (o.moeda === "EUR" ? valorNegocio(o) * D.taxaEuro : valorNegocio(o));
  const prob = (o) => (o.prob != null ? o.prob : C().prob[o.etapa] != null ? C().prob[o.etapa] / 100 : etapa(o.etapa).prob);
  const anoRef = (o) => { const t = etapa(o.etapa).tipo; if (t === "ganha" && o.ganhaEm) return ano(o.ganhaEm); if (t === "perdida" && o.perdidaEm) return ano(o.perdidaEm); return ano(o.previsao); };
  const aberta = (o) => etapa(o.etapa).tipo === "aberta";
  function diasSemContato(o) { return o.ultimoContato ? diasEntre(o.ultimoContato.slice(0, 10), HOJE_ISO) : null; }
  function semaforo(o) {
    if (o.proxData && o.proxData < HOJE_ISO) return "vermelho";
    const d = diasSemContato(o); if (d === null || d > C().semaforo.amarelo) return "vermelho"; return d <= C().semaforo.verde ? "verde" : "amarelo";
  }
  const corRitmo = (real, ritmo, menorMelhor = false) => {
    if (menorMelhor) return real <= ritmo ? "verde" : real <= ritmo * 1.25 ? "amarelo" : "vermelho";
    if (ritmo <= 0) return "verde"; return real >= ritmo ? "verde" : real >= ritmo * 0.8 ? "amarelo" : "vermelho";
  };
  function valorDuplo(o) {
    const v = valorNegocio(o);
    return o.moeda === "EUR" ? `${eur(v)} <span class="muted">· ${brl(v * D.taxaEuro)}</span>` : brl(v);
  }

  function kpisSemana(vid, desloc = 0) {
    const atv = D.atividades.filter((a) => a.vendedor === vid && a.status === "concluida" && a.dataHora && naSemana(a.dataHora, desloc));
    const lig = atv.filter((a) => a.tipo === "ligacao");
    const mat = lig.filter((a) => a.material).length;
    const reun = lig.filter((a) => a.resultado === "agendou_reuniao").length
      + D.atividades.filter((a) => a.vendedor === vid && a.tipo === "reuniao" && a.origem === "manual" && a.status === "a_fazer" && a.criadaEm && naSemana(a.criadaEm, desloc)).length;
    const fup = atv.filter((a) => a.oportunidade && TIPOS_CONTATO.includes(a.tipo) && a.tipo !== "ligacao" && [3, 4, 5, 6].includes(opp(a.oportunidade)?.etapa)).length;
    const prop = D.propostas.filter((p) => p.resp === vid && ["emitida", "enviada", "aceita", "recusada"].includes(p.status) && naSemana(p.emitidaEm || p.criada, desloc)).length;
    return { ligacoes: lig.length, materiaisPct: lig.length ? mat / lig.length : 0, reunioes: reun, followups: fup, propostas: prop };
  }
  function kpisMes(vid) {
    const m = HOJE_ISO.slice(0, 7);
    const doMes = D.atividades.filter((a) => a.vendedor === vid && a.status === "concluida" && a.dataHora && a.dataHora.slice(0, 7) === m);
    const realizadas = doMes.filter((a) => a.tipo === "reuniao" && a.resultado === "realizada").length;
    const noshow = doMes.filter((a) => a.tipo === "reuniao" && a.resultado === "nao_compareceu").length;
    const pediu = doMes.filter((a) => a.tipo === "pediu_proposta").length;
    const props = D.propostas.filter((p) => p.resp === vid && p.status !== "em_elaboracao" && p.status !== "cancelada" && (p.emitidaEm || p.criada).slice(0, 7) === m).length;
    return { propostas: props, noshow: realizadas + noshow ? noshow / (realizadas + noshow) : 0, solicitacao: realizadas ? pediu / realizadas : 0 };
  }

  // ------------------------------------------------------------------ menu e roteamento
  const PAGINAS = [
    { id: "meu-dia", nome: "Meu dia" },
    { id: "carteira", nome: "Carteira" },
    { id: "atividades", nome: "Atividades" },
    { id: "empresas", nome: "Empresas", fase: 2 },
    { id: "contatos", nome: "Contatos", fase: 2 },
    { id: "prospeccao", nome: "Prospecção", fase: 6 },
    { id: "orcamentos", nome: "Orçamentos" },
    { id: "metas", nome: "Metas" },
    { id: "gestor", nome: "Painel do gestor", fase: 5, soGestor: true },
    { id: "eventos", nome: "Eventos", fase: 6 },
    { id: "automacoes", nome: "Automações", fase: 7 },
    { id: "gestao", nome: "Gestão de metas", soGestor: true },
    { id: "configuracoes", nome: "Configurações", soGestor: true },
  ];
  function renderMenu() {
    const itens = PAGINAS.filter((p) => !p.soGestor || souGestor());
    document.getElementById("menu").innerHTML = itens.map((p) =>
      `<a href="#/${p.id}" class="menu-item${ui.pagina === p.id ? " ativo" : ""}"${ui.pagina === p.id ? ' aria-current="page"' : ""}>${esc(p.nome)}${p.fase ? `<span class="tag">Fase ${p.fase}</span>` : ""}</a>`).join("");
  }
  function rota() {
    const id = (location.hash.replace(/^#\/?/, "") || "meu-dia").split("?")[0];
    const pag = PAGINAS.find((p) => p.id === id) || PAGINAS[0];
    ui.pagina = pag.soGestor && !souGestor() ? "negado" : pag.id;
    renderMenu();
    const c = document.getElementById("conteudo");
    const f = { "meu-dia": pgMeuDia, carteira: pgCarteira, atividades: pgAtividades, orcamentos: pgOrcamentos, metas: pgMetas, gestao: pgGestao, configuracoes: pgConfig, negado: pgNegado }[ui.pagina];
    c.innerHTML = f ? f() : pgFutura(pag);
    if (ui.pagina === "carteira") ligarCarteira();
    if (ui.pagina === "gestao") somarPartes();
    document.getElementById("lateral").classList.remove("aberta");
    salvar();
  }
  function rerender() { rota(); }

  // ------------------------------------------------------------------ páginas
  function pgNegado() {
    return `<div class="card placeholder"><h1>Acesso negado</h1><p class="muted">Esta área é só do gestor comercial. No sistema real, o servidor responde 403 mesmo que alguém digite o endereço direto.</p></div>`;
  }
  function pgFutura(p) {
    const textos = {
      empresas: "Lista com filtros (segmento, UF, dono, status, potencial, conta-alvo), ação em lote e ficha da empresa com linha do tempo. Criar e editar em painel lateral.",
      contatos: "Contatos com papel na compra, último contato e ação em lote.",
      prospeccao: "Contas-alvo por vendedor e trimestre, investimentos mapeados, cadências e roteiro de descoberta.",
      gestor: "Pipeline, previsão do mês, cobertura, oportunidades críticas, mapa por UF, funil da ligação à venda, ganhos e perdas, CAC por canal.",
      eventos: "Webinars e workshops com inscritos, presença e tarefas de follow-up em 48 h.",
      automacoes: "Conexão com o Microsoft 365 (Outlook): e-mails, agenda, rascunhos de cadência, resumos e alertas.",
    };
    return `<div class="card placeholder"><span class="badge info">Fase ${p.fase}</span><h1 style="margin-top:10px">${esc(p.nome)}</h1><p class="muted">${esc(textos[p.id] || "")}</p><p class="muted">Fora deste protótipo, que mostra Meu dia, Carteira, Atividades, Orçamentos e Metas.</p></div>`;
  }

  // ----- Meu dia
  function cartaoKpi(rotulo, real, alvo, ritmo, fmt, extra = "") {
    const frac = alvo ? real / alvo : 0; const cor = corRitmo(frac, ritmo);
    return `<div class="kpi ${cor}"><div class="rotulo">${rotulo}</div><div class="valor num">${fmt(real)} <small>/ ${fmt(alvo)}</small></div>
      <div class="barra" title="Marca preta: ritmo esperado hoje"><div class="cheio" style="width:${Math.min(100, frac * 100)}%"></div><div class="ritmo" style="left:${ritmo * 100}%"></div></div>
      <div class="rodape">${pctF(frac)} do alvo · ritmo ${pctF(ritmo)}${extra}</div></div>`;
  }
  function placar(vid) {
    const k = kpisSemana(vid); const r = ritmoSemana(); const i = (n) => String(n); const s = C().semana;
    return `<div class="placar">
      ${cartaoKpi("Ligações", k.ligacoes, s.ligacoes, r, i)}
      ${cartaoKpi("Materiais enviados", k.materiaisPct, s.materiaisPct / 100, 1, (v) => pctF(v), " · % das ligações")}
      ${cartaoKpi("Reuniões agendadas", k.reunioes, s.reunioes, r, i)}
      ${cartaoKpi("Follow-ups", k.followups, s.followups, r, i)}
      ${cartaoKpi("Propostas emitidas", k.propostas, s.propostas, r, i)}
    </div>`;
  }
  function itemOpp(o, extra = "") {
    const e = emp(o.empresa);
    return `<li class="clicavel" data-abrir="${o.id}" tabindex="0"><span class="ponto ${semaforo(o)}" title="Semáforo de contato"></span>
      <div class="corpo"><div class="titulo">${esc(e.nome)} <span class="muted">· ${esc(carteira(o.carteira).nome)}</span></div>
      <div class="sub">${esc(o.proxAcao || "—")} · ${o.proxData ? (o.proxData < HOJE_ISO ? `<b style="color:var(--danger)">vencida em ${fmtCurta(o.proxData)}</b>` : fmtCurta(o.proxData)) : ""}${extra}</div></div>
      <button type="button" class="btn btn-sec btn-mini" data-registrar-opp="${o.id}">Registrar</button></li>`;
  }
  function pgMeuDia() {
    const vid = visto(); const v = vend(vid);
    const minhas = D.oportunidades.filter((o) => o.resp === vid && aberta(o));
    const follow = minhas.filter((o) => o.proxData && o.proxData <= HOJE_ISO).sort((a, b) => a.proxData.localeCompare(b.proxData));
    const esfriando = minhas.filter((o) => { const d = diasSemContato(o); return d === null || d > C().semaforo.amarelo; });
    const comOpp = new Set(D.oportunidades.filter(aberta).map((o) => o.empresa));
    const fila = D.empresas.filter((e) => e.dono === vid && e.contaAlvo && !comOpp.has(e.id));
    const reunioes = D.atividades.filter((a) => a.vendedor === vid && a.tipo === "reuniao" && a.status === "a_fazer" && a.dataPrevista >= HOJE_ISO).sort((a, b) => (a.dataPrevista + (a.horaPrevista || "")).localeCompare(b.dataPrevista + (b.horaPrevista || "")));
    const hora = new Date().getHours(); const saud = hora < 12 ? "Bom dia" : hora < 18 ? "Boa tarde" : "Boa noite";
    const dataLonga = HOJE.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    return `<div class="cabecalho"><div><h1>${saud}, ${esc(v.nome.split(" ")[0])}</h1><p class="muted">${esc(dataLonga)} · semana de ${fmtCurta(SEG_ISO)} a ${fmtCurta(DOM_ISO)}${vid !== ui.usuario ? ` · <b>vendo como ${esc(v.nome)}</b>` : ""}</p></div></div>
      ${placar(vid)}
      <div class="grade-2">
        <section class="card"><h2>Follow-ups de hoje e atrasados <span class="conta">${follow.length}</span></h2>
          ${follow.length ? `<ul class="lista">${follow.map((o) => itemOpp(o)).join("")}</ul>` : `<p class="vazio">Nenhum follow-up hoje — veja a fila de prospecção.</p>`}</section>
        <section class="card"><h2>Próximas reuniões <span class="conta">${reunioes.length}</span></h2>
          ${reunioes.length ? `<ul class="lista">${reunioes.map((a) => `<li><div class="corpo"><div class="titulo">${esc(a.titulo)}</div><div class="sub">${fmtData(a.dataPrevista)} ${a.horaPrevista || ""} · ${esc(emp(a.empresa).nome)}</div></div><span class="badge info">SGI</span></li>`).join("")}</ul>` : `<p class="vazio">Sem reuniões agendadas. Uma ligação com "agendou reunião" cria a reunião aqui.</p>`}</section>
        <section class="card"><h2>Fila de prospecção <span class="conta">${fila.length}</span></h2>
          ${fila.length ? `<ul class="lista">${fila.map((e) => `<li><div class="corpo"><div class="titulo">${esc(e.nome)}</div><div class="sub">${esc(e.segmento)} · ${esc(e.cidade)}-${e.uf} · conta-alvo sem oportunidade aberta</div></div><button type="button" class="btn btn-sec btn-mini" data-registrar-emp="${e.id}">Ligar</button></li>`).join("")}</ul>` : `<p class="vazio">Todas as suas contas-alvo têm oportunidade aberta.</p>`}</section>
        <section class="card"><h2>Esfriando · mais de ${C().semaforo.amarelo} dias sem contato <span class="conta">${esfriando.length}</span></h2>
          ${esfriando.length ? `<ul class="lista">${esfriando.map((o) => itemOpp(o, ` · ${diasSemContato(o) === null ? "nunca contatada" : diasSemContato(o) + " dias sem contato"}`)).join("")}</ul>` : `<p class="vazio">Nenhuma oportunidade esfriando. Bom trabalho.</p>`}</section>
        <section class="card"><h2>Cadências do dia <span class="badge info">Fase 6</span></h2><p class="vazio">Os passos de cadência programados para hoje aparecem aqui.</p></section>
        <section class="card"><h2>Follow-ups de evento (48 h) <span class="badge info">Fase 6</span></h2><p class="vazio">Ligações para inscritos e participantes de webinars e workshops.</p></section>
      </div>`;
  }

  // ----- Carteira
  function oppsFiltradas() {
    const f = ui.filtros; const termo = f.busca.trim().toLowerCase();
    return D.oportunidades.filter((o) => {
      if (f.ano && anoRef(o) !== Number(f.ano)) return false;
      if (f.carteira && o.carteira !== f.carteira) return false;
      if (souGestor() && f.resp && o.resp !== Number(f.resp)) return false;
      if (!souGestor() && f.escopo === "minhas" && o.resp !== ui.usuario) return false;
      if (f.etapa && o.etapa !== Number(f.etapa)) return false;
      if (termo && !emp(o.empresa).nome.toLowerCase().includes(termo) && !o.titulo.toLowerCase().includes(termo)) return false;
      return true;
    });
  }
  function pgCarteira() {
    const f = ui.filtros; const lista = oppsFiltradas(); const abertas = lista.filter(aberta);
    const aberto = abertas.reduce((s, o) => s + valorBRL(o), 0);
    const ponderado = abertas.reduce((s, o) => s + valorBRL(o) * prob(o), 0);
    const atrasadas = abertas.filter((o) => o.proxData && o.proxData < HOJE_ISO).length;
    const frias = abertas.filter((o) => { const d = diasSemContato(o); return d === null || d > C().semaforo.amarelo; }).length;
    const anos = [...new Set(D.oportunidades.map(anoRef))].sort();
    const contaAno = (a) => D.oportunidades.filter((o) => anoRef(o) === a).length;
    return `<div class="cabecalho"><div><h1>Carteira</h1><p class="muted">Pipeline unificado de todas as carteiras, separado por ano.</p></div>
        <div class="botoes"><button type="button" class="btn" data-acao="nova-opp">+ Nova oportunidade</button></div></div>
      <div class="filtros" role="search">
        <input type="search" id="f-busca" placeholder="Buscar empresa" value="${esc(f.busca)}" aria-label="Buscar empresa">
        <select id="f-ano" aria-label="Ano"><option value="">Todos os anos</option>${anos.map((a) => `<option value="${a}"${String(a) === f.ano ? " selected" : ""}>${a} (${contaAno(a)})</option>`).join("")}</select>
        <select id="f-carteira" aria-label="Carteira"><option value="">Todas as carteiras</option>${CARTEIRAS.map((c) => `<option value="${c.id}"${c.id === f.carteira ? " selected" : ""}>${esc(c.nome)}</option>`).join("")}</select>
        ${souGestor() ? `<select id="f-resp" aria-label="Vendedor"><option value="">Todos os vendedores</option>${D.vendedores.map((v) => `<option value="${v.id}"${String(v.id) === f.resp ? " selected" : ""}>${esc(v.nome)}</option>`).join("")}</select>`
          : `<div class="alternar" role="group" aria-label="Escopo"><button type="button" data-escopo="minhas" aria-pressed="${f.escopo === "minhas"}">Minhas</button><button type="button" data-escopo="todas" aria-pressed="${f.escopo === "todas"}">Todas (leitura)</button></div>`}
        <select id="f-etapa" aria-label="Etapa"><option value="">Todas as etapas</option>${ETAPAS.map((e) => `<option value="${e.id}"${String(e.id) === f.etapa ? " selected" : ""}>${esc(e.nome)}</option>`).join("")}</select>
        <div class="alternar" role="group" aria-label="Visão" style="margin-left:auto"><button type="button" data-visao="quadro" aria-pressed="${ui.visao === "quadro"}">Quadro</button><button type="button" data-visao="lista" aria-pressed="${ui.visao === "lista"}">Lista</button></div>
      </div>
      <div class="resumo">
        <div class="card"><div class="rotulo">Pipeline em aberto</div><div class="valor num">${brl(aberto)}</div><div class="muted">${abertas.length} oportunidades · sem ganhas e perdidas</div></div>
        <div class="card"><div class="rotulo">Pipeline ponderado</div><div class="valor num">${brl(ponderado)}</div><div class="muted">valor × probabilidade · € a ${fmtNum(D.taxaEuro)}</div></div>
        <div class="card"><div class="rotulo">Próximas ações atrasadas</div><div class="valor num" style="color:${atrasadas ? "var(--danger)" : "inherit"}">${atrasadas}</div></div>
        <div class="card"><div class="rotulo">Sem contato há mais de ${C().semaforo.amarelo} dias</div><div class="valor num" style="color:${frias ? "var(--warn)" : "inherit"}">${frias}</div></div>
      </div>
      ${ui.visao === "quadro" ? quadro(lista) : tabela(lista)}`;
  }
  function cartaoOpp(o) {
    const e = emp(o.empresa); const c = carteira(o.carteira); const ed = podeEditar(o); const t = etapa(o.etapa).tipo;
    const vencida = o.proxData && o.proxData < HOJE_ISO && t === "aberta";
    return `<article class="cartao${ed ? "" : " leitura"}" draggable="${ed}" data-id="${o.id}" tabindex="0" aria-label="${esc(e.nome)}">
      <div class="linha1"><span class="chip-cart" style="background:${c.cor}">${esc(c.nome)}</span>${t === "aberta" ? `<span class="ponto ${semaforo(o)}" title="${diasSemContato(o) === null ? "Nunca contatada" : diasSemContato(o) + " dias sem contato"}"></span>` : ""}</div>
      <div class="empresa">${esc(e.nome)}</div>
      <div class="meta">${esc(o.produto ? produto(o.produto).nome : "—")} · ${esc(e.cidade)}-${e.uf}</div>
      <div class="valor num">${valorDuplo(o)}</div>
      ${t === "aberta" ? `<div class="acao${vencida ? " vencida" : ""}">${esc(o.proxAcao)} · ${fmtCurta(o.proxData)}</div>` : t === "perdida" ? `<div class="acao">Motivo: ${esc(MOTIVOS[o.motivoPerda] || "—")}</div>` : `<div class="acao">Valor final fechado</div>`}
      <div class="rodape"><span class="avatar" title="${esc(vend(o.resp).nome)}">${vend(o.resp).ini}</span><span>${pctF(prob(o))} · prev. ${fmtCurta(o.previsao)}</span></div>
      ${ed ? `<select data-mudar-etapa="${o.id}" aria-label="Mudar etapa de ${esc(e.nome)}">${ETAPAS.map((x) => `<option value="${x.id}"${x.id === o.etapa ? " selected" : ""}>${esc(x.nome)}</option>`).join("")}</select>` : ""}
    </article>`;
  }
  function quadro(lista) {
    return `<div class="kanban">${ETAPAS.map((e) => {
      const ops = lista.filter((o) => o.etapa === e.id);
      const soma = ops.reduce((s, o) => s + valorBRL(o), 0);
      return `<section class="coluna ${e.tipo}" data-etapa="${e.id}" aria-label="${esc(e.nome)}"><div class="coluna-topo"><strong>${esc(e.nome)}</strong><span class="muted">${ops.length}</span></div>
        <div class="coluna-fase">${esc(e.fase)} · ${pctF(e.prob)}</div><div class="coluna-soma num">${brl(soma)}</div>
        ${ops.map(cartaoOpp).join("") || `<p class="vazio">Arraste uma oportunidade para cá.</p>`}</section>`;
    }).join("")}</div>`;
  }
  function tabela(lista) {
    const cols = [["empresa", "Empresa"], ["carteira", "Carteira"], ["etapa", "Etapa"], ["valor", "Valor (R$)"], ["prob", "Prob."], ["previsao", "Previsão"], ["proxData", "Próxima ação"], ["resp", "Responsável"], ["contato", "Contato"]];
    const chave = { empresa: (o) => emp(o.empresa).nome, carteira: (o) => carteira(o.carteira).nome, etapa: (o) => o.etapa, valor: valorBRL, prob, previsao: (o) => o.previsao, proxData: (o) => o.proxData || "9", resp: (o) => vend(o.resp).nome, contato: (o) => diasSemContato(o) ?? 999 }[ui.ordem.campo];
    const ord = [...lista].sort((a, b) => { const x = chave(a), y = chave(b); return (x > y ? 1 : x < y ? -1 : 0) * ui.ordem.dir; });
    return `<div class="card" style="padding:0"><div style="display:flex;justify-content:flex-end;padding:10px"><button type="button" class="btn btn-sec btn-mini" data-acao="exportar">Exportar Excel</button></div>
      <div class="tabela-rolagem"><table class="tabela"><thead><tr>${cols.map(([k, r]) => `<th class="${k === "valor" ? "dir" : ""}" aria-sort="${ui.ordem.campo === k ? (ui.ordem.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" data-ordem="${k}">${r}${ui.ordem.campo === k ? (ui.ordem.dir > 0 ? " ▲" : " ▼") : ""}</button></th>`).join("")}</tr></thead>
      <tbody>${ord.map((o) => `<tr class="clicavel" data-abrir="${o.id}" tabindex="0"><td><b>${esc(emp(o.empresa).nome)}</b><div class="muted">${esc(emp(o.empresa).cidade)}-${emp(o.empresa).uf}</div></td><td>${esc(carteira(o.carteira).nome)}</td><td>${esc(etapa(o.etapa).nome)}</td><td class="dir num">${valorDuplo(o)}</td><td class="num">${pctF(prob(o))}</td><td>${fmtData(o.previsao)}</td><td>${aberta(o) ? `${esc(o.proxAcao)}<div class="muted">${fmtData(o.proxData)}</div>` : "—"}</td><td>${esc(vend(o.resp).nome)}</td><td>${aberta(o) ? `<span class="ponto ${semaforo(o)}"></span> ${diasSemContato(o) ?? "—"} d` : "—"}</td></tr>`).join("") || `<tr><td colspan="9" class="vazio">Nenhuma oportunidade com esses filtros.</td></tr>`}</tbody></table></div></div>`;
  }
  function ligarCarteira() {
    const f = ui.filtros;
    const on = (id, ev, fn) => { const n = document.getElementById(id); if (n) n.addEventListener(ev, fn); };
    on("f-busca", "input", (e) => { f.busca = e.target.value; const pos = e.target.selectionStart; rerender(); const n = document.getElementById("f-busca"); n.focus(); n.setSelectionRange(pos, pos); });
    ["ano", "carteira", "resp", "etapa"].forEach((k) => on("f-" + k, "change", (e) => { f[k] = e.target.value; rerender(); }));
    // arrastar e soltar
    document.querySelectorAll(".cartao[draggable=true]").forEach((c) => {
      c.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", c.dataset.id); c.classList.add("arrastando"); });
      c.addEventListener("dragend", () => c.classList.remove("arrastando"));
    });
    document.querySelectorAll(".coluna").forEach((col) => {
      col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("sobre"); });
      col.addEventListener("dragleave", () => col.classList.remove("sobre"));
      col.addEventListener("drop", (e) => { e.preventDefault(); col.classList.remove("sobre"); pedirMudancaEtapa(opp(Number(e.dataTransfer.getData("text/plain"))), Number(col.dataset.etapa)); });
    });
  }

  // ----- mudança de etapa com as regras
  function pedirMudancaEtapa(o, novaId, depois) {
    if (!o || o.etapa === novaId) return;
    if (!podeEditar(o)) return toast("Só leitura: esta oportunidade é de " + vend(o.resp).nome + ".");
    const nova = etapa(novaId);
    if (nova.tipo === "perdida") return modalPerda(o, depois);
    if (nova.tipo === "ganha") return modalGanha(o, depois);
    if (!aberta(o)) return modalReabrir(o, novaId, depois);
    aplicarEtapa(o, novaId); toast(`${emp(o.empresa).nome} → ${nova.nome}`); (depois || rerender)();
  }
  function aplicarEtapa(o, novaId, extra = {}) {
    const de = etapa(o.etapa).nome; Object.assign(o, extra); o.etapa = novaId; o.etapaDesde = new Date().toISOString(); o.prob = null;
    const t = etapa(novaId).tipo;
    if (t === "ganha") { o.ganhaEm = new Date().toISOString(); o.perdidaEm = null; }
    else if (t === "perdida") { o.perdidaEm = new Date().toISOString(); o.ganhaEm = null; }
    else { o.ganhaEm = null; o.perdidaEm = null; }
    D.atividades.push({ id: D.proxId.atv++, tipo: "mudanca_etapa", status: "concluida", titulo: `Etapa: ${de} → ${etapa(novaId).nome}`, dataHora: new Date().toISOString(), vendedor: o.resp, empresa: o.empresa, oportunidade: o.id, anotacao: "", origem: "sistema" });
    salvar();
  }
  function modalPerda(o, depois) {
    abrirModal(`<h2>Marcar como perdida</h2><p class="muted">${esc(emp(o.empresa).nome)} · ${esc(o.titulo)}</p>
      <label class="campo">Motivo da perda (obrigatório)<select name="motivo" required><option value="">Escolha…</option>${Object.entries(MOTIVOS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label>
      <label class="campo">Detalhe<textarea name="detalhe" rows="2" placeholder="O que aconteceu?"></textarea></label>
      <div class="modal-acoes"><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn btn-perigo">Marcar como perdida</button></div>`,
    (fd) => { if (!fd.get("motivo")) return "Informe o motivo da perda."; aplicarEtapa(o, 8, { motivoPerda: fd.get("motivo"), detalhePerda: fd.get("detalhe") }); toast("Oportunidade perdida · " + MOTIVOS[fd.get("motivo")]); (depois || rerender)(); });
  }
  function modalGanha(o, depois) {
    const simb = o.moeda === "EUR" ? "€" : "R$";
    abrirModal(`<h2>Marcar como ganha</h2><p class="muted">${esc(emp(o.empresa).nome)} · proposta de ${o.moeda === "EUR" ? eur(o.valor) : brl(o.valor)}</p>
      <label class="campo">Valor final fechado em ${simb}, já com desconto (obrigatório)<input name="final" inputmode="decimal" required placeholder="${fmtNum(o.valor)}"></label>
      <p class="muted" style="margin:0">É este valor que conta nas metas e nas vendas do ano.</p>
      <div class="modal-acoes"><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn">Marcar como ganha</button></div>`,
    (fd) => { const v = parseValor(fd.get("final")); if (!(v > 0)) return "Informe o valor final fechado."; aplicarEtapa(o, 7, { valorFinal: v }); const desc = o.valor ? 1 - v / o.valor : 0; toast(`Ganha! ${o.moeda === "EUR" ? eur(v) : brl(v)}${desc > 0 ? ` (desconto de ${pctF(desc, 1)})` : ""}${desc * 100 > C().descontoAprov ? ` · acima de ${C().descontoAprov}%: precisa de aprovação do gestor` : ""}`); (depois || rerender)(); });
  }
  function modalReabrir(o, novaId, depois) {
    abrirModal(`<h2>Reabrir oportunidade</h2><p class="muted">Oportunidade aberta precisa de próxima ação e data.</p>
      <div class="campos"><label class="campo largo">Próxima ação<input name="acao" required></label><label class="campo">Data<input type="date" name="data" required min="${HOJE_ISO}"></label></div>
      <div class="modal-acoes"><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn">Reabrir</button></div>`,
    (fd) => { if (!fd.get("acao") || !fd.get("data")) return "Informe a próxima ação e a data."; aplicarEtapa(o, novaId, { proxAcao: fd.get("acao"), proxData: fd.get("data"), valorFinal: null, motivoPerda: "" }); (depois || rerender)(); });
  }
  const parseValor = (s) => Number(String(s || "").replace(/\./g, "").replace(",", "."));

  // ----- gaveta
  function abrirGaveta(id) {
    const o = opp(id); const e = emp(o.empresa); const c = carteira(o.carteira); const ed = podeEditar(o);
    const timeline = [
      ...D.atividades.filter((a) => a.oportunidade === id && a.status === "concluida").map((a) => ({ quando: a.dataHora, sistema: a.origem === "sistema", html: `<b>${esc(TIPOS_ATV[a.tipo] || a.tipo)}</b>${a.resultado && RESULTADOS[a.tipo] ? " · " + esc(RESULTADOS[a.tipo][a.resultado] || "") : ""}${a.material ? " · material enviado" : ""}${a.titulo ? `<div>${esc(a.titulo)}</div>` : ""}${a.anotacao ? `<div class="muted">${esc(a.anotacao)}</div>` : ""}<div class="quando">${fmtData(a.dataHora)} ${fmtHora(a.dataHora)} · ${esc(vend(a.vendedor).nome)}</div>` })),
      ...D.propostas.filter((p) => p.oportunidade === id).map((p) => ({ quando: p.criada, html: `<b>Proposta ${esc(p.codigo)}</b> · ${esc(rotuloStatusProp(p.status))}<div class="quando">${fmtData(p.criada)}</div>` })),
    ].sort((a, b) => b.quando.localeCompare(a.quando));
    const afazer = D.atividades.filter((a) => a.oportunidade === id && a.status === "a_fazer");
    const g = document.getElementById("gaveta");
    g.innerHTML = `<div class="gaveta-topo"><button type="button" class="fechar" data-fechar-gaveta aria-label="Fechar">×</button>
        <span class="chip-cart" style="background:${c.cor}">${esc(c.nome)}</span>
        <h2 id="gaveta-titulo" style="margin-top:8px">${esc(e.nome)}</h2><div class="muted">${esc(o.titulo)}</div></div>
      <div class="gaveta-corpo">
        ${ed ? "" : `<div class="aviso leitura">Somente leitura: esta oportunidade é de ${esc(vend(o.resp).nome)}. Você pode ver para evitar abordagem dupla.</div>`}
        ${o.revisar ? `<div class="aviso info">Migrada do CRM antigo: revise a próxima ação e a previsão.</div>` : ""}
        <div class="dados">
          <div><span>Valor</span><b class="num">${valorDuplo(o)}</b>${etapa(o.etapa).tipo === "ganha" ? `<div class="muted">proposta: ${o.moeda === "EUR" ? eur(o.valor) : brl(o.valor)}</div>` : ""}</div>
          <div><span>Probabilidade</span>${pctF(prob(o))}</div>
          <div><span>Previsão</span>${fmtData(o.previsao)} <span class="muted">(ano ${anoRef(o)})</span></div>
          <div><span>Responsável</span>${esc(vend(o.resp).nome)}</div>
          <div><span>Origem</span>${esc(ORIGENS[o.origem])}</div>
          <div><span>Local</span>${esc(e.cidade)}-${e.uf} · ${esc(e.segmento)}</div>
          <div><span>Último contato</span>${o.ultimoContato ? fmtData(o.ultimoContato) + ` (${diasSemContato(o)} d)` : "nunca"}</div>
          <div><span>Produto</span>${esc(o.produto ? produto(o.produto).nome : "—")}</div>
        </div>
        <label class="campo">Etapa<select id="g-etapa" ${ed ? "" : "disabled"}>${ETAPAS.map((x) => `<option value="${x.id}"${x.id === o.etapa ? " selected" : ""}>${esc(x.fase)} · ${esc(x.nome)}</option>`).join("")}</select></label>
        ${aberta(o) ? `<form id="g-prox" class="campos"><label class="campo largo">Próxima ação<input name="acao" value="${esc(o.proxAcao)}" ${ed ? "" : "disabled"} required></label>
          <label class="campo">Data<input type="date" name="data" value="${o.proxData || ""}" ${ed ? "" : "disabled"} required></label>
          <div class="campo" style="justify-content:flex-end">${ed ? `<button class="btn btn-sec">Salvar próxima ação</button>` : ""}</div></form>` : ""}
        ${ed ? `<div class="botoes">
          <button type="button" class="btn btn-mini" data-reg="ligacao">Registrar ligação</button>
          <button type="button" class="btn btn-sec btn-mini" data-reg="email">E-mail</button>
          <button type="button" class="btn btn-sec btn-mini" data-reg="reuniao">Reunião</button>
          <button type="button" class="btn btn-sec btn-mini" data-acao="abrir-proposta" data-opp="${id}">Abrir proposta</button>
          <button type="button" class="btn btn-sec btn-mini" disabled title="Fase 7 — Microsoft 365">Enviar pelo Outlook</button></div>` : ""}
        ${afazer.length ? `<section><h3 style="font-size:13px;margin-bottom:6px">A fazer</h3>${afazer.map((a) => `<div class="tarefa"><span class="prio ${a.prioridade}">${esc(a.prioridade || "")}</span><div class="corpo"><div class="titulo">${esc(a.titulo || TIPOS_ATV[a.tipo])}</div><div class="muted">${fmtData(a.dataPrevista)} ${a.horaPrevista || ""}</div></div></div>`).join("")}</section>` : ""}
        <section><h3 style="font-size:13px;margin-bottom:8px">Linha do tempo</h3>${timeline.length ? `<ul class="tempo">${timeline.map((t) => `<li class="${t.sistema ? "sistema" : ""}">${t.html}</li>`).join("")}</ul>` : `<p class="vazio">Nada registrado ainda.</p>`}</section>
        <section><h3 style="font-size:13px;margin-bottom:6px">Contatos da conta</h3>${D.contatos.filter((x) => x.empresa === e.id).map((x) => `<div>${esc(x.nome)} <span class="muted">· ${esc(x.cargo)}</span></div>`).join("")}</section>
      </div>`;
    g.dataset.opp = id;
    g.classList.add("aberta"); g.setAttribute("aria-hidden", "false"); document.getElementById("veu").hidden = false;
    g.querySelector(".fechar").focus();
    const sel = g.querySelector("#g-etapa");
    sel.addEventListener("change", () => pedirMudancaEtapa(o, Number(sel.value), () => { rerender(); abrirGaveta(id); }));
    const fp = g.querySelector("#g-prox");
    if (fp) fp.addEventListener("submit", (ev) => { ev.preventDefault(); const fd = new FormData(fp); o.proxAcao = fd.get("acao"); o.proxData = fd.get("data"); salvar(); toast("Próxima ação salva."); rerender(); abrirGaveta(id); });
    g.querySelectorAll("[data-reg]").forEach((b) => b.addEventListener("click", () => modalRegistrar({ tipo: b.dataset.reg, oportunidade: id })));
  }
  function fecharGaveta() {
    const g = document.getElementById("gaveta"); g.classList.remove("aberta"); g.setAttribute("aria-hidden", "true"); document.getElementById("veu").hidden = true; delete g.dataset.opp;
  }

  // ----- Registrar atividade (modal curto, meta < 15 s)
  function modalRegistrar(pre = {}) {
    const vid = souGestor() ? visto() : ui.usuario;
    const minhasAbertas = D.oportunidades.filter((o) => aberta(o) && (souGestor() || o.resp === ui.usuario));
    const o0 = pre.oportunidade ? opp(pre.oportunidade) : null;
    const tipo0 = pre.tipo || "ligacao";
    abrirModal(`<h2>Registrar atividade</h2>
      <div class="chips" role="radiogroup" aria-label="Tipo">${["ligacao", "email", "whatsapp", "reuniao", "visita", "tarefa"].map((t) => `<label><input type="radio" name="tipo" value="${t}"${t === tipo0 ? " checked" : ""}>${TIPOS_ATV[t]}</label>`).join("")}</div>
      <div class="campos">
        <label class="campo largo">Oportunidade<select name="opp"><option value="">Sem oportunidade (só a empresa)</option>${minhasAbertas.map((o) => `<option value="${o.id}"${o0 && o0.id === o.id ? " selected" : ""}>${esc(emp(o.empresa).nome)} · ${esc(carteira(o.carteira).nome)}</option>`).join("")}</select></label>
        <label class="campo largo" data-so-sem-opp>Empresa<select name="empresa">${D.empresas.map((e) => `<option value="${e.id}"${pre.empresa === e.id ? " selected" : ""}>${esc(e.nome)}</option>`).join("")}</select></label>
      </div>
      <div class="chips" role="radiogroup" aria-label="Situação"><label><input type="radio" name="status" value="concluida" checked>Já feita</label><label><input type="radio" name="status" value="a_fazer">Agendar (a fazer)</label></div>
      <div data-bloco="resultado"><div class="campo">Resultado</div><div class="chips" data-resultados></div></div>
      <label class="campo check" data-bloco="material"><input type="checkbox" name="material"> Material enviado</label>
      <label class="campo" data-bloco="reuniao" hidden>Data e hora da reunião agendada<input type="datetime-local" name="reuniao"></label>
      <div class="campos" data-bloco="afazer" hidden><label class="campo largo">O que fazer<input name="titulo" placeholder="Ex.: ligar para confirmar escopo"></label><label class="campo">Data prevista<input type="date" name="prevista" value="${HOJE_ISO}"></label><label class="campo">Prioridade<select name="prioridade"><option value="normal">Normal</option><option value="alta">Alta</option><option value="urgente">Urgente</option><option value="baixa">Baixa</option></select></label></div>
      <label class="campo">Anotação<textarea name="anotacao" rows="2"></textarea></label>
      <div class="campos" data-bloco="proximo"><label class="campo">Próximo passo<input name="prox" placeholder="Obrigatório em oportunidade aberta"></label><label class="campo">Data<input type="date" name="proxData" min="${HOJE_ISO}"></label></div>
      <div class="modal-acoes"><span class="cronometro" id="cron"></span><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn">Registrar</button></div>`,
    (fd) => salvarRegistro(fd, vid, pre), (form) => {
      const t0 = Date.now(); const cron = form.querySelector("#cron");
      const tick = setInterval(() => { if (!document.body.contains(cron)) return clearInterval(tick); cron.textContent = "⏱ " + Math.floor((Date.now() - t0) / 1000) + " s"; }, 500);
      form.dataset.t0 = t0;
      const atualizar = () => {
        const tipo = form.tipo.value; const st = form.status.value; const temOpp = !!form.opp.value;
        const res = RESULTADOS[tipo]; const box = form.querySelector("[data-resultados]"); const atual = form.querySelector("input[name=resultado]:checked")?.value;
        box.innerHTML = res ? Object.entries(res).map(([k, v]) => `<label><input type="radio" name="resultado" value="${k}"${k === atual ? " checked" : ""}>${v}</label>`).join("") : "";
        form.querySelector("[data-bloco=resultado]").hidden = !res || st === "a_fazer";
        form.querySelector("[data-bloco=material]").hidden = tipo !== "ligacao" || st === "a_fazer";
        form.querySelector("[data-bloco=reuniao]").hidden = !(tipo === "ligacao" && atual === "agendou_reuniao" && st === "concluida");
        form.querySelector("[data-bloco=afazer]").hidden = st !== "a_fazer";
        form.querySelector("[data-bloco=proximo]").hidden = st === "a_fazer" || !temOpp;
        form.querySelector("[data-so-sem-opp]").hidden = temOpp;
        if (temOpp && !form.prox.value) { const o = opp(Number(form.opp.value)); form.prox.placeholder = "Atual: " + (o.proxAcao || "—"); }
      };
      form.addEventListener("change", atualizar); atualizar();
    });
  }
  function salvarRegistro(fd, vid, pre) {
    const tipo = fd.get("tipo"); const st = fd.get("status"); const oppId = Number(fd.get("opp")) || null; const o = oppId ? opp(oppId) : null;
    const empresa = o ? o.empresa : Number(fd.get("empresa")); const resultado = fd.get("resultado") || "";
    if (st === "a_fazer") {
      if (!fd.get("prevista")) return "Informe a data prevista.";
      D.atividades.push({ id: D.proxId.atv++, tipo, status: "a_fazer", prioridade: fd.get("prioridade"), dataPrevista: fd.get("prevista"), titulo: fd.get("titulo") || TIPOS_ATV[tipo], vendedor: o ? o.resp : vid, empresa, oportunidade: oppId, anotacao: fd.get("anotacao"), origem: "manual", criadaEm: new Date().toISOString() });
      salvar(); toast("Atividade agendada para " + fmtData(fd.get("prevista"))); rerender(); return;
    }
    if (RESULTADOS[tipo] && !resultado) return "Escolha o resultado.";
    if (tipo === "ligacao" && resultado === "agendou_reuniao" && !fd.get("reuniao")) return "Informe a data e a hora da reunião.";
    if (o && (!fd.get("prox") || !fd.get("proxData"))) return "Oportunidade aberta: informe o próximo passo e a data.";
    const agora = new Date().toISOString();
    D.atividades.push({ id: D.proxId.atv++, tipo, status: "concluida", resultado, material: fd.get("material") === "on", dataHora: agora, vendedor: o ? o.resp : vid, empresa, oportunidade: oppId, titulo: "", anotacao: fd.get("anotacao"), origem: "manual" });
    if (pre.concluirId) { const t = D.atividades.find((a) => a.id === pre.concluirId); if (t) { t.status = "concluida"; t.dataHora = agora; } }
    if (tipo === "ligacao" && resultado === "agendou_reuniao") {
      const r = new Date(fd.get("reuniao"));
      D.atividades.push({ id: D.proxId.atv++, tipo: "reuniao", status: "a_fazer", resultado: "agendada", prioridade: "normal", dataPrevista: isoData(r), horaPrevista: pad(r.getHours()) + ":" + pad(r.getMinutes()), titulo: "Reunião com " + (D.contatos.find((c) => c.empresa === empresa)?.nome || emp(empresa).nome), vendedor: o ? o.resp : vid, empresa, oportunidade: oppId, anotacao: "", origem: "sistema", criadaEm: agora });
    }
    if (o) {
      o.ultimoContato = agora; o.proxAcao = fd.get("prox"); o.proxData = fd.get("proxData");
      D.atividades.filter((a) => a.proxAcaoDe === o.id && a.status === "a_fazer").forEach((a) => { a.status = "concluida"; a.dataHora = agora; });
      D.atividades.push({ id: D.proxId.atv++, tipo: "follow_up", status: "a_fazer", prioridade: "normal", dataPrevista: o.proxData, titulo: o.proxAcao, vendedor: o.resp, empresa: o.empresa, oportunidade: o.id, anotacao: "", origem: "sistema", proxAcaoDe: o.id });
    }
    salvar();
    const seg = Math.round((Date.now() - Number(document.querySelector("#modal form")?.dataset.t0 || Date.now())) / 1000);
    toast(`${TIPOS_ATV[tipo]} registrada em ${seg} s${tipo === "ligacao" && resultado === "agendou_reuniao" ? " · reunião criada" : ""}`);
    rerender(); const g = document.getElementById("gaveta"); if (g.dataset.opp) abrirGaveta(Number(g.dataset.opp));
  }

  // ----- Atividades (como no SGI)
  function pgAtividades() {
    const vid = visto();
    const todas = D.atividades.filter((a) => a.vendedor === vid && a.tipo !== "mudanca_etapa");
    const afazer = todas.filter((a) => a.status === "a_fazer").sort((a, b) => (a.dataPrevista + (a.horaPrevista || "")).localeCompare(b.dataPrevista + (b.horaPrevista || "")));
    const grupos = [
      ["Atrasadas", afazer.filter((a) => a.dataPrevista < HOJE_ISO)],
      ["Hoje", afazer.filter((a) => a.dataPrevista === HOJE_ISO)],
      ["Próximos 7 dias", afazer.filter((a) => a.dataPrevista > HOJE_ISO && a.dataPrevista <= diaRel(7))],
      ["Depois", afazer.filter((a) => a.dataPrevista > diaRel(7))],
    ];
    const feitas = todas.filter((a) => a.status === "concluida" && a.dataHora && a.dataHora.slice(0, 10) >= diaRel(-2)).sort((a, b) => b.dataHora.localeCompare(a.dataHora)).slice(0, 15);
    const linha = (a, feita) => `<div class="tarefa${feita ? " feita" : ""}">
        <button type="button" class="check" ${feita ? "disabled" : `data-concluir="${a.id}"`} aria-label="${feita ? "Concluída" : "Concluir"}">${feita ? "✓" : ""}</button>
        <div class="corpo" style="flex:1;min-width:0"><div class="titulo">${esc(a.titulo || TIPOS_ATV[a.tipo])}</div>
        <div class="muted" style="font-size:12px">${esc(TIPOS_ATV[a.tipo])} · ${esc(emp(a.empresa)?.nome || "")}${a.oportunidade ? ` · <a href="#" data-abrir="${a.oportunidade}">oportunidade</a>` : ""}${feita && a.resultado && RESULTADOS[a.tipo] ? " · " + esc(RESULTADOS[a.tipo][a.resultado] || "") : ""}</div></div>
        <span class="badge ${feita ? "ok" : ""}" title="Status no SGI">${feita ? "Realizado" : "Não iniciado"}</span>${feita ? `<span class="muted">${fmtCurta(a.dataHora)} ${fmtHora(a.dataHora)}</span>` : `<span class="prio ${a.prioridade}">${a.prioridade === "normal" ? "Normal" : esc(a.prioridade)}</span><span class="muted">${fmtCurta(a.dataPrevista)} ${a.horaPrevista || ""}</span>`}</div>`;
    return `<div class="cabecalho"><div><h1>Atividades</h1><p class="muted">É a mesma aba de Atividades do SGI, filtrada pelo comercial: a tarefa criada aqui aparece lá e vice-versa. Ao concluir uma tarefa comercial, o sistema pede o resultado e o próximo passo.</p></div>
      <button type="button" class="btn" data-acao="nova-tarefa">+ Nova atividade</button></div>
      <div class="grade-2"><section class="card"><h2>A fazer <span class="conta">${afazer.length}</span></h2>
        ${grupos.map(([nome, l]) => l.length ? `<div class="grupo-dia"><h3>${nome} · ${l.length}</h3>${l.map((a) => linha(a, false)).join("")}</div>` : "").join("") || `<p class="vazio">Nada a fazer. Que tal a fila de prospecção?</p>`}</section>
      <section class="card"><h2>Concluídas recentemente</h2>${feitas.map((a) => linha(a, true)).join("") || `<p class="vazio">Nada concluído nos últimos dias.</p>`}</section></div>`;
  }

  // ----- Orçamentos e Abrir proposta
  const rotuloStatusProp = (s) => ({ em_elaboracao: "Em elaboração", emitida: "Emitida", enviada: "Enviada", aceita: "Aceita", recusada: "Recusada", cancelada: "Cancelada" }[s] || s);
  const corStatusProp = (s) => ({ em_elaboracao: "", emitida: "info", enviada: "info", aceita: "ok", recusada: "danger", cancelada: "" }[s]);
  function tituloProposta(p) {
    const o = opp(p.oportunidade); const e = emp(o.empresa);
    return `${p.codigo} - ${e.nome} (${e.cidade}-${e.uf})${p.servico ? " - " + p.servico : ""}`;
  }
  function proximoCodigo(dataIso, tipo) {
    const a = ano(dataIso); const seq = (D.contador[a] || 0) + 1; const d = paraData(dataIso);
    return { seq, ano: a, codigo: `${String(a).slice(2)}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}${tipo}-${String(seq).padStart(3, "0")}` };
  }
  function pgOrcamentos() {
    const lista = [...D.propostas].sort((a, b) => b.codigo.localeCompare(a.codigo)).filter((p) => souGestor() || p.resp === ui.usuario || ui.filtros.escopo === "todas");
    return `<div class="cabecalho"><div><h1>Orçamentos</h1><p class="muted">Lista única de propostas (GEXCON, RAVEN e montador genérico). Próximo número de ${HOJE.getFullYear()}: <b>${proximoCodigo(HOJE_ISO, "XX").codigo.replace("XX", "<i>tipo</i>")}</b></p></div>
      <button type="button" class="btn" data-acao="abrir-proposta">+ Abrir proposta</button></div>
      <div class="card" style="padding:0"><div class="tabela-rolagem"><table class="tabela"><thead><tr><th>Proposta</th><th>Responsável</th><th class="dir">Valor</th><th>Status</th><th>Ações</th></tr></thead><tbody>
      ${lista.map((p) => { const ed = souGestor() || p.resp === ui.usuario; return `<tr><td><b>${esc(tituloProposta(p))}</b><div class="muted">${TIPOS_PROPOSTA[p.tipo]} · aberta em ${fmtData(p.criada)}</div></td><td>${esc(vend(p.resp).nome)}</td><td class="dir num">${p.moeda === "EUR" ? `${eur(p.valor)}<div class="muted">${brl(p.valor * D.taxaEuro)}</div>` : brl(p.valor)}</td>
        <td><span class="badge ${corStatusProp(p.status)}">${rotuloStatusProp(p.status)}</span></td>
        <td>${ed ? acoesProposta(p) : `<span class="muted">só leitura</span>`}</td></tr>`; }).join("") || `<tr><td colspan="5" class="vazio">Nenhuma proposta.</td></tr>`}
      </tbody></table></div></div>`;
  }
  function acoesProposta(p) {
    const b = (acao, r, cls = "btn-sec") => `<button type="button" class="btn ${cls} btn-mini" data-prop="${p.id}" data-prop-acao="${acao}">${r}</button>`;
    if (p.status === "em_elaboracao") return b("emitir", "Emitir", "") + " " + b("cancelar", "Cancelar");
    if (p.status === "emitida") return b("enviar", "Marcar enviada") + " " + b("aceitar", "Aceita") + " " + b("recusar", "Recusada");
    if (p.status === "enviada") return b("aceitar", "Aceita") + " " + b("recusar", "Recusada");
    return "—";
  }
  function acaoProposta(p, acao) {
    const o = opp(p.oportunidade);
    if (acao === "emitir") { p.status = "emitida"; p.emitidaEm = new Date().toISOString(); if (o.etapa < 4) aplicarEtapa(o, 4); o.valor = p.valor; salvar(); toast("Proposta emitida · oportunidade em Proposta enviada"); return rerender(); }
    if (acao === "enviar") { p.status = "enviada"; salvar(); return rerender(); }
    if (acao === "cancelar") { p.status = "cancelada"; salvar(); toast("Cancelada. O número " + p.codigo + " não será reaproveitado."); return rerender(); }
    if (acao === "aceitar") return modalGanha(o, () => { p.status = "aceita"; salvar(); rerender(); });
    if (acao === "recusar") return modalPerda(o, () => { p.status = "recusada"; salvar(); rerender(); });
  }
  function modalAbrirProposta(oppId) {
    const abertas = D.oportunidades.filter((o) => aberta(o) && (souGestor() || o.resp === ui.usuario));
    if (!abertas.length) return toast("Abra uma oportunidade primeiro: toda proposta precisa de oportunidade.");
    const o0 = opp(oppId) && aberta(opp(oppId)) ? opp(oppId) : abertas[0];
    abrirModal(`<h2>Abrir proposta</h2><p class="muted" style="margin:0">O número é reservado agora e não muda depois.</p>
      <div class="campos">
        <label class="campo largo">Oportunidade (obrigatória)<select name="opp">${abertas.map((o) => `<option value="${o.id}"${o.id === o0.id ? " selected" : ""}>${esc(emp(o.empresa).nome)} · ${esc(carteira(o.carteira).nome)}</option>`).join("")}</select></label>
        <label class="campo">Tipo<select name="tipo">${Object.entries(TIPOS_PROPOSTA).map(([k, v]) => `<option value="${k}">${k} — ${v}</option>`).join("")}</select></label>
        <label class="campo">Data de abertura<input type="date" name="data" value="${HOJE_ISO}" readonly></label>
        <label class="campo largo">Serviço<input name="servico" required></label>
        <label class="campo">Valor<input name="valor" inputmode="decimal"></label>
        <label class="campo">Como montar<select name="modo"><option value="montador">Montador do SGI</option><option value="anexo">Anexar arquivo pronto (Word/PDF)</option></select></label>
      </div>
      <div class="numero-preview" aria-live="polite"><span class="muted" style="font-size:12px">NÚMERO DA PROPOSTA</span><strong id="np-codigo"></strong><div id="np-titulo"></div><code class="muted" id="np-arquivo" style="font-size:12px"></code></div>
      <div class="modal-acoes"><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn">Abrir e reservar número</button></div>`,
    (fd) => {
      const o = opp(Number(fd.get("opp"))); if (!fd.get("servico").trim()) return "Informe o serviço.";
      const n = proximoCodigo(fd.get("data"), fd.get("tipo")); D.contador[n.ano] = n.seq;
      const p = { id: D.proxId.prop++, codigo: n.codigo, servico: fd.get("servico").trim(), tipo: fd.get("tipo"), seq: n.seq, ano: n.ano, oportunidade: o.id, status: "em_elaboracao", valor: parseValor(fd.get("valor")) || o.valor, moeda: o.moeda, criada: new Date().toISOString(), resp: o.resp };
      D.propostas.push(p); if (o.etapa < 3) aplicarEtapa(o, 3); salvar();
      toast("Proposta " + p.codigo + " aberta"); location.hash = "#/orcamentos"; rerender();
    },
    (form) => {
      const preencher = (mudouOpp) => {
        const o = opp(Number(form.opp.value)); const e = emp(o.empresa);
        if (mudouOpp) { const pr = o.produto ? produto(o.produto) : null; form.tipo.value = (pr && pr.tipoProp) || (o.carteira === "gexcon" ? "TC" : o.carteira === "raven" ? "RV" : "SC"); form.servico.value = pr ? pr.nome : ""; form.valor.value = fmtNum(o.valor); }
        const n = proximoCodigo(form.data.value, form.tipo.value);
        const titulo = `${n.codigo} - ${e.nome} (${e.cidade}-${e.uf})${form.servico.value.trim() ? " - " + form.servico.value.trim() : ""}`;
        form.querySelector("#np-codigo").textContent = n.codigo; form.querySelector("#np-titulo").textContent = titulo;
        form.querySelector("#np-arquivo").textContent = titulo.replace(/[\/\\:*?"<>|]/g, "-") + ".docx";
      };
      form.opp.addEventListener("change", () => preencher(true)); form.addEventListener("input", () => preencher(false)); preencher(true);
    });
  }

  // ----- Metas
  function pgMetas() {
    const vid = visto(); const k = kpisSemana(vid); const m = kpisMes(vid); const r = ritmoSemana(); const rm = ritmoMes();
    const s = C().semana; const ms = C().mes; const am = C().mes.propostas;
    const hist = [-7, -6, -5, -4, -3, -2, -1, 0].map((s) => kpisSemana(vid, s).ligacoes);
    const maxH = Math.max(s.ligacoes, ...hist);
    const barras = `<svg viewBox="0 0 320 110" width="100%" height="120" role="img" aria-label="Ligações nas últimas 8 semanas"><line x1="0" x2="320" y1="${100 - (s.ligacoes / maxH) * 90}" y2="${100 - (s.ligacoes / maxH) * 90}" stroke="#d33b3b" stroke-dasharray="4 3"/>${hist.map((v, i) => `<rect x="${i * 40 + 8}" y="${100 - (v / maxH) * 90}" width="24" height="${(v / maxH) * 90}" rx="4" fill="${i === 7 ? "#0092BF" : "#94a3b8"}"><title>${v} ligações</title></rect><text x="${i * 40 + 20}" y="${96 - (v / maxH) * 90}" font-size="10" text-anchor="middle" fill="#475569">${v}</text>`).join("")}</svg>`;
    const anoMeta = C().anoMetas; const ritmoAno = anoMeta > HOJE.getFullYear() ? 0 : (HOJE - new Date(anoMeta, 0, 1)) / (365 * 86400000);
    const linhasAno = C().metasAno.map((mt) => {
      const ganhas = D.oportunidades.filter((o) => etapa(o.etapa).tipo === "ganha" && o.ganhaEm && ano(o.ganhaEm) === anoMeta && o.carteira === mt.cart && (!mt.prod || o.produto === mt.prod) && (souGestor() && vid === ui.usuario && ui.metasEquipe ? true : o.resp === vid));
      const real = ganhas.reduce((s, o) => s + valorNegocio(o), 0); const pctParte = mt.partes[vid] || 0; const parte = (mt.valor * pctParte) / 100; const frac = parte ? real / parte : 0;
      const f = mt.moeda === "EUR" ? eur : brl;
      return `<tr><td><b>${esc(mt.rotulo)}</b>${mt.qtd ? `<div class="muted">${mt.qtd} ${esc(mt.qtdRotulo)} · regra "${mt.regra}"</div>` : ""}</td><td class="dir num">${f(mt.valor)}${mt.moeda === "EUR" ? `<div class="muted">${brl(mt.valor * D.taxaEuro)}</div>` : ""}</td><td class="dir num">${f(parte)}<div class="muted">${fmtNum(pctParte, pctParte % 1 ? 2 : 0)}% da equipe</div></td><td class="dir num">${f(real)}</td><td><div class="barra"><div class="cheio" style="width:${Math.min(100, frac * 100)}%"></div><div class="ritmo" style="left:${ritmoAno * 100}%"></div></div><div class="muted" style="font-size:11px">${pctF(frac)}</div></td></tr>`;
    }).join("");
    const totalBRL = C().metasAno.reduce((s, mt) => s + (mt.moeda === "EUR" ? mt.valor * D.taxaEuro : mt.valor), 0);
    const grade = souGestor() ? `<section class="card"><h2>Equipe × metas da semana <span class="conta">clique numa pessoa para ver como ela vê</span></h2><div class="tabela-rolagem"><table class="tabela grade-equipe"><thead><tr><th>Vendedor</th><th>Ligações</th><th>Materiais</th><th>Reuniões</th><th>Follow-ups</th><th>Propostas</th><th>Propostas no mês</th></tr></thead><tbody>
      ${D.vendedores.map((v) => { const x = kpisSemana(v.id); const mm = kpisMes(v.id); const cel = (real, alvo, rt = r) => `<td class="cel ${corRitmo(real / alvo, rt)} num">${typeof real === "number" && real < 1 && alvo < 1 ? pctF(real) : real}</td>`;
        return `<tr><td><button type="button" class="link" data-ver-como="${v.id}">${esc(v.nome)}</button></td>${cel(x.ligacoes, s.ligacoes)}${cel(x.materiaisPct, s.materiaisPct / 100, 1)}${cel(x.reunioes, s.reunioes)}${cel(x.followups, s.followups)}${cel(x.propostas, s.propostas)}${cel(mm.propostas, am, rm)}</tr>`; }).join("")}
      </tbody></table></div></section>` : "";
    return `<div class="cabecalho"><div><h1>Metas${vid !== ui.usuario ? " de " + esc(vend(vid).nome) : ""}</h1><p class="muted">Realizado calculado dos registros. Metas definidas pelo gestor em Gestão de metas. Ritmo da semana ${pctF(r)} · do mês ${pctF(rm)}.</p></div></div>
      <div class="pilha">
        ${grade}
        <section><h2 style="font-size:15px;margin-bottom:10px">Semana</h2>${placar(vid)}</section>
        <div class="grade-2">
          <section class="card"><h2>Mês</h2><ul class="lista">
            <li><div class="corpo"><div class="titulo">Propostas emitidas</div><div class="sub">alvo ${am} · ritmo ${pctF(rm)} · faltam ${Math.max(0, am - m.propostas)}</div></div><span class="badge ${{ verde: "ok", amarelo: "warn", vermelho: "danger" }[corRitmo(m.propostas / am, rm)]} num">${m.propostas} / ${am}</span></li>
            <li><div class="corpo"><div class="titulo">No-show</div><div class="sub">máximo ${ms.noshowMax}% · menor é melhor</div></div><span class="badge ${{ verde: "ok", amarelo: "warn", vermelho: "danger" }[corRitmo(m.noshow, ms.noshowMax / 100, true)]}">${pctF(m.noshow)}</span></li>
            <li><div class="corpo"><div class="titulo">Solicitação de proposta</div><div class="sub">mínimo ${ms.solicitacaoMin}% das reuniões realizadas</div></div><span class="badge ${{ verde: "ok", amarelo: "warn", vermelho: "danger" }[corRitmo(m.solicitacao, ms.solicitacaoMin / 100)]}">${pctF(m.solicitacao)}</span></li>
          </ul></section>
          <section class="card"><h2>Ligações · últimas 8 semanas</h2>${barras}<p class="muted" style="margin:0;font-size:12px">Linha vermelha: meta de ${s.ligacoes} por semana.</p></section>
        </div>
        <section class="card"><h2>Metas anuais ${anoMeta} · valor de venda (valor final) <span class="conta">Total da equipe: ${brl(totalBRL)} com € a ${fmtNum(D.taxaEuro)}</span></h2>
          ${anoMeta > HOJE.getFullYear() ? `<p class="aviso info">O período começa em 01/01/${anoMeta}; o realizado aparece conforme as oportunidades forem ganhas.</p>` : ""}
          <div class="tabela-rolagem"><table class="tabela meta-ano"><thead><tr><th>Carteira / produto</th><th class="dir">Meta da equipe</th><th class="dir">Sua parte</th><th class="dir">Realizado</th><th>Progresso</th></tr></thead><tbody>${linhasAno}</tbody></table></div></section>
      </div>`;
  }

  // ----- Gestão de metas (gestor)
  const num = (nome, valor, sufixo = "", passo = "1") => `<input type="number" min="0" step="${passo}" name="${nome}" value="${valor}" aria-label="${nome}">${sufixo ? `<span class="muted">${sufixo}</span>` : ""}`;
  function pgGestao() {
    const c = C(); const s = c.semana; const m = c.mes;
    const campo = (rotulo, nome, valor, sufixo, passo) => `<label class="campo">${rotulo}<span class="com-sufixo">${num(nome, valor, sufixo, passo)}</span></label>`;
    const linhas = c.metasAno.map((mt, i) => `<tr data-linha="${i}"><td><b>${esc(mt.rotulo)}</b><div class="muted">${mt.moeda === "EUR" ? "€" : "R$"}${mt.qtdRotulo ? " · " + esc(mt.qtdRotulo) : ""}</div></td>
      <td>${num(`ano.${i}.valor`, mt.valor, "", "0.01")}</td><td>${mt.qtd != null ? num(`ano.${i}.qtd`, mt.qtd) : "—"}</td>
      ${D.vendedores.map((v) => `<td>${num(`ano.${i}.p.${v.id}`, mt.partes[v.id] || 0, "%", "0.01")}</td>`).join("")}<td class="num" data-soma></td></tr>`).join("");
    return `<div class="cabecalho"><div><h1>Gestão de metas</h1><p class="muted">Só o gestor. Os vendedores veem o resultado em Meu dia e Metas. Toda alteração fica registrada.</p></div></div>
      <form id="form-gestao" class="pilha">
        <div class="grade-2">
          <section class="card"><h2>Metas da semana · por vendedor</h2><div class="campos">
            ${campo("Ligações", "semana.ligacoes", s.ligacoes)}${campo("Materiais enviados", "semana.materiaisPct", s.materiaisPct, "% das ligações")}
            ${campo("Reuniões agendadas", "semana.reunioes", s.reunioes)}${campo("Follow-ups", "semana.followups", s.followups)}${campo("Propostas emitidas", "semana.propostas", s.propostas)}</div></section>
          <section class="card"><h2>Metas do mês · por vendedor</h2><div class="campos">
            ${campo("Propostas emitidas", "mes.propostas", m.propostas)}${campo("No-show máximo", "mes.noshowMax", m.noshowMax, "%")}
            ${campo("Solicitação de proposta mínima", "mes.solicitacaoMin", m.solicitacaoMin, "% das reuniões")}</div></section>
        </div>
        <section class="card"><h2>Metas anuais e divisão por vendedor
          <label class="conta" style="font-weight:400">Ano ${num("anoMetas", c.anoMetas)}</label></h2>
          <p class="muted" style="margin-top:0">Valor de venda pelo valor final fechado. A divisão de cada linha precisa somar 100%; quem não atende a carteira fica com 0%.</p>
          <div class="tabela-rolagem"><table class="tabela tabela-gestao"><thead><tr><th>Carteira / produto</th><th>Meta da equipe</th><th>Quantidade</th>${D.vendedores.map((v) => `<th>${esc(v.nome.split(" ")[0])}</th>`).join("")}<th>Soma</th></tr></thead><tbody>${linhas}</tbody></table></div></section>
        <div class="grade-2">
          <section class="card"><h2>Probabilidade por etapa</h2><p class="muted" style="margin-top:0">Usada no pipeline ponderado. Ganha = 100%, perdida = 0%.</p><div class="campos">
            ${ETAPAS.filter((e) => e.tipo === "aberta").map((e) => campo(esc(e.nome), `prob.${e.id}`, c.prob[e.id], "%")).join("")}</div></section>
          <section class="card"><h2>Alertas e aprovação</h2><div class="campos">
            ${campo("Semáforo verde até", "semaforo.verde", c.semaforo.verde, "dias sem contato")}${campo("Amarelo até", "semaforo.amarelo", c.semaforo.amarelo, "dias; acima, vermelho")}
            ${campo("Desconto que exige aprovação", "descontoAprov", c.descontoAprov, "%", "0.5")}</div></section>
        </div>
        <p class="erro-campo" id="gestao-erro" role="alert" hidden></p>
        <div class="botoes"><button class="btn">Salvar metas</button><button type="button" class="btn btn-sec" data-acao="gestao-padrao">Voltar ao padrão</button></div>
        <section class="card"><h2>Histórico de alterações</h2>${c.log.length ? `<ul class="lista">${c.log.slice(-12).reverse().map((l) => `<li><div class="corpo"><div class="titulo">${esc(l.campo)}: ${esc(l.de)} → ${esc(l.para)}</div><div class="sub">${fmtData(l.quando)} ${fmtHora(l.quando)} · ${esc(l.quem)}</div></div></li>`).join("")}</ul>` : `<p class="vazio">Nenhuma alteração ainda.</p>`}</section>
      </form>`;
  }
  function somarPartes() {
    document.querySelectorAll("[data-linha]").forEach((tr) => {
      const soma = [...tr.querySelectorAll('input[name*=".p."]')].reduce((t, i) => t + Number(i.value || 0), 0);
      const td = tr.querySelector("[data-soma]"); td.textContent = fmtNum(soma) + "%"; td.className = "num " + (Math.abs(soma - 100) < 0.01 ? "ok-soma" : "erro-soma");
    });
  }
  function rotuloCampo(chave) {
    const [g, a, b, cId] = chave.split(".");
    if (g === "ano") return C().metasAno[a].rotulo + " · " + (b === "p" ? "parte de " + vend(Number(cId)).nome : b === "qtd" ? "quantidade" : "meta");
    if (g === "prob") return "Probabilidade · " + etapa(Number(a)).nome;
    return { "semana.ligacoes": "Meta semanal · ligações", "semana.materiaisPct": "Meta semanal · materiais (%)", "semana.reunioes": "Meta semanal · reuniões", "semana.followups": "Meta semanal · follow-ups", "semana.propostas": "Meta semanal · propostas",
      "mes.propostas": "Meta mensal · propostas", "mes.noshowMax": "No-show máximo (%)", "mes.solicitacaoMin": "Solicitação mínima (%)", "semaforo.verde": "Semáforo verde até (dias)", "semaforo.amarelo": "Semáforo amarelo até (dias)",
      descontoAprov: "Desconto que exige aprovação (%)", anoMetas: "Ano das metas" }[chave] || chave;
  }
  function salvarGestao(form) {
    const novo = JSON.parse(JSON.stringify(C())); const mud = [];
    for (const inp of form.querySelectorAll("input[name]")) {
      const v = Number(inp.value);
      if (inp.value === "" || !(v >= 0)) return "Valor inválido em " + rotuloCampo(inp.name) + ".";
      const p = inp.name.split("."); let alvo = novo; const caminho = p[0] === "ano" ? ["metasAno", ...p.slice(1).map((x) => (x === "p" ? "partes" : x))] : p;
      for (const k of caminho.slice(0, -1)) alvo = alvo[k];
      const k = caminho[caminho.length - 1]; if (alvo[k] !== v) { mud.push({ campo: rotuloCampo(inp.name), de: String(alvo[k]), para: String(v) }); alvo[k] = v; }
    }
    for (const mt of novo.metasAno) { const soma = Object.values(mt.partes).reduce((a, b) => a + b, 0); if (Math.abs(soma - 100) >= 0.01) return `A divisão de "${mt.rotulo}" soma ${fmtNum(soma)}%: precisa dar 100%.`; }
    if (novo.semaforo.verde >= novo.semaforo.amarelo) return "O limite do verde precisa ser menor que o do amarelo.";
    if (Object.values(novo.prob).some((x) => x > 100)) return "Probabilidade vai de 0 a 100%.";
    const quando = new Date().toISOString(); mud.forEach((x) => novo.log.push({ ...x, quando, quem: eu().nome }));
    D.config = novo; salvar(); toast(mud.length ? `${mud.length} alteração(ões) salva(s).` : "Nada mudou."); rerender();
  }

  // ----- Configurações (gestor)
  function pgConfig() {
    return `<div class="cabecalho"><div><h1>Configurações</h1><p class="muted">Só o gestor. Toda alteração fica registrada (quem, quando, antes e depois).</p></div></div>
      <div class="grade-2"><form class="card" id="form-config"><h2>Parâmetros</h2>
        <label class="campo">Taxa do euro (R$/€)<input name="taxa" value="${fmtNum(D.taxaEuro, 4)}" inputmode="decimal"></label>
        <p class="muted" style="font-size:12px">Muda na hora todos os valores Gexcon em reais (pipeline, metas, propostas). Ganhas guardam a taxa do dia do fechamento.</p>
        <button class="btn">Salvar</button></form>
        <section class="card"><h2>Acesso à Central</h2><ul class="lista">${D.vendedores.map((v) => `<li><span class="avatar">${v.ini}</span><div class="corpo"><div class="titulo">${esc(v.nome)}</div><div class="sub">${v.gestor ? "Comercial – Gestor" : "Comercial – Vendedor"}</div></div></li>`).join("")}</ul>
        <p class="muted" style="font-size:12px">Mais ninguém entra, nem superusuário (ajuste A2).</p></section></div>
      <p class="muted" style="margin-top:14px">Carteiras, produtos, etapas, vínculos, modelos de e-mail e motivos de perda entram na implementação.</p>`;
  }

  // ------------------------------------------------------------------ modal, toast
  let aoSalvar = null;
  function abrirModal(html, salvarFn, preparar) {
    const m = document.getElementById("modal");
    m.innerHTML = `<form novalidate>${html}<p class="erro-campo" id="modal-erro" role="alert" hidden></p></form>`;
    aoSalvar = salvarFn; const form = m.querySelector("form");
    form.addEventListener("submit", (e) => {
      e.preventDefault(); const erro = aoSalvar(new FormData(form));
      const box = form.querySelector("#modal-erro");
      if (typeof erro === "string") { box.textContent = erro; box.hidden = false; return; }
      m.close();
    });
    form.querySelectorAll("[data-fechar]").forEach((b) => b.addEventListener("click", () => m.close()));
    if (preparar) preparar(form);
    m.showModal(); const primeiro = form.querySelector("select, input:not([type=radio]):not([type=hidden]), textarea"); if (primeiro) primeiro.focus();
  }
  let tt; function toast(msg) { const t = document.getElementById("toast"); t.textContent = msg; t.hidden = false; clearTimeout(tt); tt = setTimeout(() => { t.hidden = true; }, 3200); }

  function exportar() {
    const linhas = [["Empresa", "Carteira", "Etapa", "Moeda", "Valor", "Valor (R$)", "Probabilidade", "Previsão", "Próxima ação", "Data", "Responsável"]];
    oppsFiltradas().forEach((o) => linhas.push([emp(o.empresa).nome, carteira(o.carteira).nome, etapa(o.etapa).nome, o.moeda, fmtNum(valorNegocio(o)), fmtNum(valorBRL(o)), pctF(prob(o)), fmtData(o.previsao), o.proxAcao || "", fmtData(o.proxData), vend(o.resp).nome]));
    const csv = "\ufeff" + linhas.map((l) => l.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(";")).join("\r\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })); a.download = "carteira.csv"; a.click();
    toast("No sistema real sai em .xlsx; aqui, CSV para teste.");
  }
  function modalNovaOpp() {
    abrirModal(`<h2>Nova oportunidade</h2><div class="campos">
      <label class="campo largo">Empresa<select name="empresa">${D.empresas.map((e) => `<option value="${e.id}">${esc(e.nome)}</option>`).join("")}</select></label>
      <label class="campo">Carteira<select name="carteira">${CARTEIRAS.map((c) => `<option value="${c.id}">${esc(c.nome)}</option>`).join("")}</select></label>
      <label class="campo">Produto<select name="produto"></select></label>
      <label class="campo">Valor (<span id="no-moeda">R$</span>)<input name="valor" inputmode="decimal" required></label>
      <label class="campo">Previsão de fechamento<input type="date" name="previsao" required min="${HOJE_ISO}"></label>
      <label class="campo">Origem<select name="origem">${Object.entries(ORIGENS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label>
      <label class="campo">Responsável<select name="resp" ${souGestor() ? "" : "disabled"}>${D.vendedores.map((v) => `<option value="${v.id}">${esc(v.nome)}</option>`).join("")}</select><span class="muted" id="no-sugestao" style="font-weight:400"></span></label>
      <label class="campo largo">Próxima ação (obrigatória)<input name="acao" required></label>
      <label class="campo">Data da próxima ação<input type="date" name="data" required min="${HOJE_ISO}"></label></div>
      <div class="modal-acoes"><button type="button" class="btn btn-sec" data-fechar>Cancelar</button><button class="btn">Criar</button></div>`,
    (fd) => {
      if (!fd.get("previsao")) return "Informe a previsão de fechamento."; if (!fd.get("acao") || !fd.get("data")) return "Informe a próxima ação e a data.";
      const c = carteira(fd.get("carteira")); const resp = souGestor() ? Number(fd.get("resp")) : ui.usuario;
      const o = { id: D.proxId.opp++, empresa: Number(fd.get("empresa")), contato: Number(fd.get("empresa")), carteira: c.id, produto: fd.get("produto") || null, resp, etapa: 1, titulo: (fd.get("produto") ? produto(fd.get("produto")).nome : c.nome) + " — " + emp(Number(fd.get("empresa"))).nome, moeda: c.moeda, valor: parseValor(fd.get("valor")) || 0, valorFinal: null, prob: null, previsao: fd.get("previsao"), origem: fd.get("origem"), proxAcao: fd.get("acao"), proxData: fd.get("data"), ultimoContato: null, motivoPerda: "", criada: new Date().toISOString(), etapaDesde: new Date().toISOString() };
      D.oportunidades.push(o);
      D.atividades.push({ id: D.proxId.atv++, tipo: "ligacao", status: "a_fazer", prioridade: "normal", dataPrevista: o.proxData, titulo: o.proxAcao, vendedor: o.resp, empresa: o.empresa, oportunidade: o.id, anotacao: "", origem: "sistema", proxAcaoDe: o.id });
      salvar(); toast("Oportunidade criada em " + anoRef(o)); ui.filtros.ano = String(anoRef(o)); rerender();
    },
    (form) => {
      const upd = () => {
        const c = carteira(form.carteira.value); const prods = PRODUTOS.filter((p) => p.cart === c.id);
        if (form.produto.dataset.cart !== c.id) { form.produto.innerHTML = `<option value="">—</option>` + prods.map((p) => `<option value="${p.id}">${esc(p.nome)}</option>`).join(""); form.produto.dataset.cart = c.id; }
        form.querySelector("#no-moeda").textContent = c.moeda === "EUR" ? "€" : "R$";
        const e = emp(Number(form.empresa.value)); const sug = e.dono || ui.usuario;
        if (!form.resp.dataset.mexido) form.resp.value = sug;
        form.querySelector("#no-sugestao").textContent = "Sugerido: " + vend(sug).nome + (e.dono ? " (dono da conta)" : "");
      };
      form.resp.addEventListener("change", () => { form.resp.dataset.mexido = "1"; });
      form.addEventListener("change", upd); upd();
    });
  }

  // ------------------------------------------------------------------ eventos globais
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-abrir],[data-registrar-opp],[data-registrar-emp],[data-acao],[data-visao],[data-escopo],[data-ordem],[data-concluir],[data-prop],[data-ver-como],[data-fechar-gaveta]");
    if (!t) return;
    if (t.matches("[data-registrar-opp]")) { e.stopPropagation(); return modalRegistrar({ oportunidade: Number(t.dataset.registrarOpp) }); }
    if (t.matches("[data-registrar-emp]")) return modalRegistrar({ empresa: Number(t.dataset.registrarEmp) });
    if (t.matches("[data-abrir]")) { e.preventDefault(); return abrirGaveta(Number(t.dataset.abrir)); }
    if (t.matches("[data-fechar-gaveta]")) return fecharGaveta();
    if (t.matches("[data-visao]")) { ui.visao = t.dataset.visao; return rerender(); }
    if (t.matches("[data-escopo]")) { ui.filtros.escopo = t.dataset.escopo; return rerender(); }
    if (t.matches("[data-ordem]")) { const c = t.dataset.ordem; ui.ordem = { campo: c, dir: ui.ordem.campo === c ? -ui.ordem.dir : 1 }; return rerender(); }
    if (t.matches("[data-concluir]")) { const a = D.atividades.find((x) => x.id === Number(t.dataset.concluir)); return modalRegistrar({ tipo: ["ligacao", "email", "whatsapp", "reuniao", "visita"].includes(a.tipo) ? a.tipo : "ligacao", oportunidade: a.oportunidade, empresa: a.empresa, concluirId: a.id }); }
    if (t.matches("[data-prop]")) return acaoProposta(D.propostas.find((p) => p.id === Number(t.dataset.prop)), t.dataset.propAcao);
    if (t.matches("[data-ver-como]")) { ui.verComo = Number(t.dataset.verComo); document.getElementById("sel-ver-como").value = ui.verComo; location.hash = "#/meu-dia"; return rerender(); }
    const acao = t.dataset.acao;
    if (acao === "nova-opp") return modalNovaOpp();
    if (acao === "nova-tarefa") return modalRegistrar({ tipo: "tarefa" });
    if (acao === "exportar") return exportar();
    if (acao === "gestao-padrao") { if (confirm("Voltar todas as metas e percentuais ao padrão?")) { const log = C().log; D.config = configPadrao(D.vendedores); D.config.log = [...log, { campo: "Todas as metas", de: "personalizadas", para: "padrão", quando: new Date().toISOString(), quem: eu().nome }]; salvar(); rerender(); } return; }
    if (acao === "abrir-proposta") { fecharGaveta(); return modalAbrirProposta(Number(t.dataset.opp)); }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.getElementById("gaveta").classList.contains("aberta")) fecharGaveta();
    if (e.key === "Enter" && e.target.matches(".cartao, tr[data-abrir], li[data-abrir]")) abrirGaveta(Number(e.target.dataset.id || e.target.dataset.abrir));
  });
  document.addEventListener("change", (e) => {
    if (e.target.matches("[data-mudar-etapa]")) pedirMudancaEtapa(opp(Number(e.target.dataset.mudarEtapa)), Number(e.target.value));
  });
  document.addEventListener("click", (e) => { const c = e.target.closest(".cartao"); if (c && !e.target.closest("select")) abrirGaveta(Number(c.dataset.id)); });
  document.addEventListener("input", (e) => { if (e.target.closest("#form-gestao")) somarPartes(); });
  document.addEventListener("submit", (e) => {
    if (e.target.id === "form-gestao") { e.preventDefault(); const erro = salvarGestao(e.target); const box = document.getElementById("gestao-erro"); if (box) { box.hidden = !erro; box.textContent = erro || ""; } return; }
    if (e.target.id === "form-config") { e.preventDefault(); const v = parseValor(new FormData(e.target).get("taxa")); if (v > 0) { D.taxaEuro = v; salvar(); toast("Taxa do euro: R$ " + fmtNum(v, 4)); rerender(); } }
  });
  document.getElementById("veu").addEventListener("click", fecharGaveta);
  document.getElementById("btn-registrar").addEventListener("click", () => modalRegistrar());
  document.getElementById("btn-menu").addEventListener("click", () => document.getElementById("lateral").classList.toggle("aberta"));
  document.getElementById("btn-reset").addEventListener("click", () => { if (confirm("Voltar aos dados fictícios iniciais?")) { D = seed(); salvar(); rerender(); toast("Dados restaurados."); } });

  const selU = document.getElementById("sel-usuario"); const selV = document.getElementById("sel-ver-como");
  selU.innerHTML = D.vendedores.map((v) => `<option value="${v.id}">${esc(v.nome)} · ${v.gestor ? "gestor" : "vendedor"}</option>`).join("");
  selV.innerHTML = D.vendedores.map((v) => `<option value="${v.id}">${esc(v.nome)}</option>`).join("");
  function aplicarUsuario() {
    selU.value = ui.usuario; selV.value = ui.verComo;
    document.getElementById("ver-como-gestor").hidden = !souGestor();
    if (!souGestor()) ui.verComo = ui.usuario;
  }
  selU.addEventListener("change", () => { ui.usuario = Number(selU.value); ui.verComo = ui.usuario; aplicarUsuario(); fecharGaveta(); rerender(); toast("Agora você é " + eu().nome + (souGestor() ? " (gestor)" : " (vendedor)")); });
  selV.addEventListener("change", () => { ui.verComo = Number(selV.value); rerender(); });

  document.getElementById("link-voltar").addEventListener("click", (e) => { e.preventDefault(); toast("No sistema, este link volta para o SGI."); });
  window.addEventListener("hashchange", rota);
  aplicarUsuario();
  rota();
})();
