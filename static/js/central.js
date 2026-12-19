/* Central Comercial — comportamento das telas (sem dependências).
   Ações enviam POST por fetch; o servidor valida tudo e devolve {ok} ou {erros}. */
(function () {
  "use strict";
  const csrf = document.querySelector("meta[name=csrf]")?.content || "";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  async function enviar(url, dados) {
    const r = await fetch(url, { method: "POST", body: dados, headers: { "X-CSRFToken": csrf, "X-Requested-With": "XMLHttpRequest" } });
    try { return await r.json(); } catch (e) { return { ok: false, erros: { __all__: ["Erro inesperado (" + r.status + ")."] } }; }
  }
  function mostrarErros(form, erros) {
    const box = $(".ui-form-error", form);
    $$("[aria-invalid]", form).forEach((i) => i.removeAttribute("aria-invalid"));
    const linhas = [];
    for (const [campo, msgs] of Object.entries(erros || {})) {
      linhas.push(...msgs);
      const campoEl = form.elements[campo];
      if (campoEl && campoEl.setAttribute) campoEl.setAttribute("aria-invalid", "true");
    }
    if (box) { box.textContent = linhas.join(" "); box.hidden = !linhas.length; }
  }

  // ---- formulários AJAX
  document.addEventListener("submit", async (e) => {
    const form = e.target.closest("form[data-ajax]");
    if (!form) return;
    e.preventDefault();
    const botao = e.submitter; if (botao) botao.disabled = true;
    const j = await enviar(form.action, new FormData(form));
    if (botao) botao.disabled = false;
    if (j.ok) location.reload(); else mostrarErros(form, j.erros);
  });

  // ---- diálogos
  function abrirDialogo(id, dados = {}) {
    const dlg = document.getElementById(id); if (!dlg) return;
    const form = $("form", dlg);
    if (id === "dlg-registrar") prepararRegistro(form, dados);
    if (id === "dlg-proposta") { form.reset(); mostrarErros(form, {}); if (dados.oportunidade) form.oportunidade.value = dados.oportunidade; form.oportunidade.dispatchEvent(new Event("change")); }
    dlg.showModal();
  }
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-abrir-dialogo]");
    if (b) { abrirDialogo(b.dataset.abrirDialogo, b.dataset); return; }
    if (e.target.closest("[data-fechar]")) e.target.closest("dialog").close();
    if (e.target.closest("[data-fechar-gaveta]")) fecharGaveta();
  });

  // ---- registrar atividade (campos mudam conforme tipo, situação e resultado)
  const resultadosPorTipo = JSON.parse(document.getElementById("res-tipo")?.textContent || "{}");
  const TIPOS_CONTATO = ["ligacao", "email", "whatsapp", "reuniao", "visita"];
  let cronometro;
  function prepararRegistro(form, dados) {
    form.reset(); mostrarErros(form, {});
    if (dados.tipo) { const r = form.querySelector(`input[name=tipo][value=${dados.tipo}]`); if (r) r.checked = true; }
    form.oportunidade.value = dados.oportunidade || "";
    if (dados.empresa) form.empresa.value = dados.empresa;
    const t0 = Date.now(), cron = $("#cron");
    clearInterval(cronometro);
    cronometro = setInterval(() => { cron.textContent = "⏱ " + Math.floor((Date.now() - t0) / 1000) + " s"; }, 500);
    atualizarRegistro(form);
  }
  function atualizarRegistro(form) {
    const tipo = form.tipo.value, status = form.status.value, temOpp = !!form.oportunidade.value;
    const res = resultadosPorTipo[tipo], box = $("[data-resultados]", form);
    const atual = form.querySelector("input[name=resultado]:checked")?.value;
    box.innerHTML = (res || []).map(([v, l]) => `<label class="ui-chip"><input type="radio" name="resultado" value="${v}" ${v === atual ? "checked" : ""}>${l}</label>`).join("");
    const mostrar = (nome, sim) => { const el = $(`[data-bloco=${nome}]`, form); if (el) el.hidden = !sim; };
    const feita = status === "concluida", escolhido = form.querySelector("input[name=resultado]:checked")?.value;
    mostrar("resultado", !!res && feita);
    mostrar("material", tipo === "ligacao" && feita);
    mostrar("reuniao", tipo === "ligacao" && escolhido === "agendou_reuniao" && feita);
    mostrar("afazer", !feita);
    mostrar("proximo", feita && temOpp && TIPOS_CONTATO.includes(tipo));
    mostrar("empresa", !temOpp);
  }
  $("#dlg-registrar form")?.addEventListener("change", (e) => atualizarRegistro(e.currentTarget));
  $("#dlg-registrar")?.addEventListener("close", () => clearInterval(cronometro));

  // ---- abrir proposta: mostra o número antes de reservar
  const formProp = $("#dlg-proposta form");
  async function atualizarPrevia(sugerirTipo) {
    const box = $("#prop-previa");
    if (!formProp.oportunidade.value) { box.textContent = "escolha a oportunidade"; return; }
    const q = new URLSearchParams({ oportunidade: formProp.oportunidade.value, servico: formProp.servico.value });
    if (!sugerirTipo) q.set("tipo", formProp.tipo.value);
    const j = await (await fetch(formProp.dataset.previa + "?" + q)).json();
    if (sugerirTipo) formProp.tipo.value = j.tipo;
    box.textContent = j.titulo;
  }
  if (formProp) {
    formProp.oportunidade.addEventListener("change", () => atualizarPrevia(true));
    formProp.tipo.addEventListener("change", () => atualizarPrevia(false));
    formProp.servico.addEventListener("input", () => atualizarPrevia(false));
  }

  // ---- status da proposta: aceita pede o valor final, recusada pede o motivo
  $$("select[data-proposta-status]").forEach((sel) => sel.addEventListener("change", () => {
    const status = sel.value;
    if (!status) return;
    const dlgId = { aceita: "dlg-ganha", recusada: "dlg-perda" }[status];
    if (!dlgId) {
      const fd = new FormData();
      fd.append("status", status);
      enviar(sel.dataset.url, fd).then((j) => { if (j.ok) location.reload(); else { alert(Object.values(j.erros || {}).flat().join(" ")); sel.value = ""; } });
      return;
    }
    const dlg = document.getElementById(dlgId), form = $("form", dlg);
    form.reset(); mostrarErros(form, {}); form.action = sel.dataset.url; form.etapa.value = ""; form.status.value = status;
    dlg.addEventListener("close", () => { sel.value = ""; }, { once: true });
    dlg.showModal();
  }));

  // ---- nova oportunidade: produtos da carteira escolhida
  const formNova = $("#dlg-nova-opp form");
  if (formNova) {
    const filtra = () => {
      const c = formNova.carteira.value;
      [...formNova.produto.options].forEach((o) => { o.hidden = !!o.value && o.dataset.carteira !== c; });
      if (formNova.produto.selectedOptions[0]?.hidden) formNova.produto.value = "";
    };
    formNova.carteira.addEventListener("change", filtra); filtra();
  }

  // ---- mudar etapa (select e arrastar): perda, ganho e reabertura pedem dados antes
  function pedirEtapa(url, aberta, etapaId, tipo, reverter) {
    const id = { perdida: "dlg-perda", ganha: "dlg-ganha" }[tipo] || (aberta === "0" && tipo === "aberta" ? "dlg-reabrir" : null);
    if (id) {
      const dlg = document.getElementById(id), form = $("form", dlg);
      form.reset(); mostrarErros(form, {}); form.action = url; form.etapa.value = etapaId;
      dlg.addEventListener("close", () => { if (reverter) reverter(); }, { once: true });
      dlg.showModal(); return;
    }
    const fd = new FormData(); fd.append("etapa", etapaId);
    enviar(url, fd).then((j) => { if (j.ok) location.reload(); else { alert((j.erros?.__all__ || Object.values(j.erros || {}).flat()).join(" ")); if (reverter) reverter(); } });
  }
  $$("select[data-mover]").forEach((sel) => {
    sel.dataset.atual = sel.value;
    sel.addEventListener("change", () => {
      const opt = sel.selectedOptions[0];
      pedirEtapa(sel.dataset.url, sel.dataset.aberta, sel.value, opt.dataset.tipo, () => { sel.value = sel.dataset.atual; });
    });
    sel.addEventListener("click", (e) => e.stopPropagation());
  });
  $$(".ui-kcard[draggable=true]").forEach((c) => {
    c.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/plain", c.dataset.gaveta); c.classList.add("arrastando"); });
    c.addEventListener("dragend", () => c.classList.remove("arrastando"));
  });
  $$(".ui-kcol").forEach((col) => {
    col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("sobre"); });
    col.addEventListener("dragleave", () => col.classList.remove("sobre"));
    col.addEventListener("drop", (e) => {
      e.preventDefault(); col.classList.remove("sobre");
      const card = $(`.ui-kcard[data-gaveta="${e.dataTransfer.getData("text/plain")}"]`);
      if (card && card.closest(".ui-kcol") !== col) pedirEtapa(card.dataset.url, card.dataset.aberta, col.dataset.etapa, col.dataset.tipo);
    });
  });

  // ---- gaveta da oportunidade
  const gaveta = $("#gaveta"), veu = $("#gaveta-veu");
  async function abrirGaveta(id) {
    const r = await fetch(gaveta.dataset.url.replace("/0/", `/${id}/`), { headers: { "X-Requested-With": "XMLHttpRequest" } });
    gaveta.innerHTML = await r.text();
    $$("select[data-mover]", gaveta).forEach((sel) => {
      sel.dataset.atual = sel.value;
      sel.addEventListener("change", () => pedirEtapa(sel.dataset.url, sel.dataset.aberta, sel.value, sel.selectedOptions[0].dataset.tipo, () => { sel.value = sel.dataset.atual; }));
    });
    gaveta.classList.add("aberta"); gaveta.setAttribute("aria-hidden", "false"); veu.hidden = false;
    $("[data-fechar-gaveta]", gaveta)?.focus();
  }
  function fecharGaveta() { gaveta.classList.remove("aberta"); gaveta.setAttribute("aria-hidden", "true"); veu.hidden = true; }
  document.addEventListener("click", (e) => {
    const alvo = e.target.closest("[data-gaveta]");
    if (alvo && !e.target.closest("select, button, a")) abrirGaveta(alvo.dataset.gaveta);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && gaveta.classList.contains("aberta") && !document.querySelector("dialog[open]")) fecharGaveta();
    if (e.key === "Enter" && e.target.matches("[data-gaveta]")) abrirGaveta(e.target.dataset.gaveta);
  });
  veu?.addEventListener("click", fecharGaveta);

  // ---- filtros e marcação em lote
  $$("[data-auto]").forEach((el) => el.addEventListener("change", () => el.form.submit()));
  $$("[data-marcar-todos]").forEach((m) => m.addEventListener("change", () => $$("input[name=ids]", m.closest("table")).forEach((c) => { c.checked = m.checked; })));
})();
