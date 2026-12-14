/* Berner Turmbücher — Register: persons, places, offences, with links to authority files.
   Loaded by app.js on #/register[/personen|namen|orte|delikte]. Data:
   data/personen_register.json (scripts/personen.py: persons from Ground Truth and
   Fable pages, with candidates in SSRQ, Königsfelden, Missiven, Bullinger),
   data/register_personen.json (scripts/register.py: name forms, HLS proposals),
   data/map.json (places with their links), data/analysis.json (offences, entry titles).
   A person entry is a name form, not an identified person; every link is a proposal. */
window.TBRegister = (() => {
  "use strict";
  let persons = null, base = null, people = null;
  const SRC = { ssrq: "SSRQ", kf: "Königsfelden", sg: "St. Galler Missiven", thun: "Thuner Missiven", bullinger: "Bullinger" };
  const HLS = (id) => `https://hls-dhs-dss.ch/de/articles/${encodeURIComponent(id)}/`;
  const WD = (q) => `https://www.wikidata.org/wiki/${encodeURIComponent(q)}`;
  const GND = (id) => `https://d-nb.info/gnd/${encodeURIComponent(id)}`;
  const GEON = (id) => `https://www.geonames.org/${encodeURIComponent(id)}`;
  const ext = (href, label) => `<a href="${href}" target="_blank" rel="noopener">${label}</a>`;

  async function show(app, ctx, tab, pick) {
    const { t, esc, num, json, store } = ctx;
    const TABS = ["personen", "namen", "orte", "delikte"];
    tab = TABS.includes(tab) ? tab : "personen";
    app.innerHTML = `<p class="loading">${esc(t("loading"))}</p>`;
    let A, M, P;
    try {
      if (!base) base = Promise.all([json("data/analysis.json"), json("data/map.json")]);
      [A, M] = await base;
      if (tab === "namen") { if (!persons) persons = json("data/register_personen.json"); P = (await persons).persons; }
      if (tab === "personen") { if (!people) people = json("data/personen_register.json"); P = await people; }
    } catch (e) { app.innerHTML = `<p>${esc(t("error.load"))}: ${esc(e.message)}</p>`; return; }
    const entry = new Map(A.entries.map((e) => [e[0], e]));
    const entryLink = (id) => { const e = entry.get(id); return `<li><a href="#/e/${encodeURIComponent(id)}/1">${esc((e && e[6]) || id)}</a>${e ? ` <span class="muted small">${e[1] || ""} · ${esc(A.volumes[e[5]])}</span>` : ""}</li>`; };

    app.innerHTML = `
      <section class="intro">
        <h1>${esc(t("reg.h1"))} <span class="badge proto">${esc(t("proto"))}</span></h1>
        <nav class="regtabs" aria-label="${esc(t("reg.h1"))}">${TABS.map((k) => `<a href="#/register/${k}" class="${k === tab ? "on" : ""}" ${k === tab ? 'aria-current="page"' : ""}>${esc(t("reg.tab." + k))}</a>`).join("")}</nav>
        <p>${esc(t("reg.intro." + tab))}</p>
        <p class="caveat">${esc(t("reg.caveat." + tab))}</p>
      </section>
      <div id="rg"></div>`;
    const box = document.getElementById("rg");

    if (tab === "personen") { people_tab(box, P, ctx, entryLink, pick); return; }

    if (tab === "namen") {
      const ui = { q: "", linked: store.get("reg.linked", false), multi: store.get("reg.multi", true), shown: 100 };
      const linkedN = P.filter((r) => r.hls).length;
      box.innerHTML = `
        <div class="anbar">
          <input id="rg-q" type="search" placeholder="${esc(t("reg.p.filter"))}" aria-label="${esc(t("reg.p.filter"))}">
          <label><input type="checkbox" id="rg-multi" ${ui.multi ? "checked" : ""}> ${esc(t("reg.p.multi"))}</label>
          <label><input type="checkbox" id="rg-linked" ${ui.linked ? "checked" : ""}> ${esc(t("reg.p.linked", { n: num(linkedN) }))}</label>
          <span id="rg-n" class="muted small"></span>
        </div>
        <div id="rg-list" class="reglist"></div>`;
      const plain = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
      const hay = new Map();
      const roleText = (roles) => Object.entries(roles).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${esc(t("reg.role." + k))} ${num(v)}`).join(", ");
      const proposal = (h) => `<div class="prop ${h.grade === "wahrscheinlich" ? "likely" : ""}">
          <span class="badge ${h.grade === "wahrscheinlich" ? "st-GT" : "st-NEW"}">${esc(t("reg.grade." + (h.grade === "wahrscheinlich" ? "likely" : "possible")))}</span>
          <b>${esc(h.name)}</b> <span class="muted">(${h.b ?? "?"}–${h.d ?? "?"})</span> ${h.desc ? `<span class="small muted">${esc(h.desc.slice(0, 110))}</span>` : ""}
          <span class="small">${ext(HLS(h.hls), "HLS")} · ${ext(WD(h.qid), "Wikidata")}${h.gnd ? " · " + ext(GND(h.gnd), "GND") : ""}${h.ssrq ? ` · SSRQ ${esc(h.ssrq.id)}` : ""}${h.kf ? ` · ${esc(t("reg.kf"))} ${esc(h.kf.id)}` : ""}</span>
          <span class="small muted">${esc(t("reg.p.inentries", { n: num(h.entries.length) }))}</span></div>`;
      const row = (r, i) => `<details class="regrow" data-i="${i}">
          <summary><span class="rn">${esc(r.name)}</span> <span class="muted small">${num(r.n)} ${esc(t("entry", null, r.n))}${r.years ? ` · ${r.years[0] === r.years[1] ? r.years[0] : r.years[0] + "–" + r.years[1]}` : ""}${r.from.length ? " · " + esc(r.from.join(", ")) : ""}</span>
            ${r.hls ? `<span class="badge ${r.hls.some((h) => h.grade === "wahrscheinlich") ? "st-GT" : "st-NEW"}">HLS?</span>` : ""}</summary>
          <div class="regbody"></div></details>`;
      let rows = [];
      const draw = () => {
        const words = plain(ui.q).split(/\s+/).filter(Boolean);
        rows = P.filter((r) => {
          if (ui.linked && !r.hls) return false;
          if (ui.multi && r.n < 2 && !words.length && !ui.linked) return false;
          if (!words.length) return true;
          if (!hay.has(r)) hay.set(r, plain([r.name, ...r.forms, ...r.from].join(" ")));
          return words.every((w) => hay.get(r).includes(w));
        });
        document.getElementById("rg-n").textContent = t("reg.p.n", { n: num(rows.length), all: num(P.length) });
        document.getElementById("rg-list").innerHTML = rows.slice(0, ui.shown).map(row).join("") +
          (rows.length > ui.shown ? `<button type="button" class="linkish" id="rg-more">${esc(t("search.more", { n: Math.min(100, rows.length - ui.shown), rest: rows.length - ui.shown }))}</button>` : "") +
          (!rows.length ? `<p class="empty">${esc(t("list.none"))}</p>` : "");
        const more = document.getElementById("rg-more");
        more && more.addEventListener("click", () => { ui.shown += 100; draw(); });
      };
      document.getElementById("rg-list").addEventListener("toggle", (ev) => {
        const d = ev.target.closest("details.regrow");
        if (!d || !d.open) return;
        const body = d.querySelector(".regbody");
        if (body.children.length) return;
        const r = rows[+d.dataset.i];
        body.innerHTML = `
          <p class="small">${esc(t("reg.p.forms"))}: ${r.forms.map(esc).join(" · ")}</p>
          <p class="small">${esc(t("reg.p.roles"))}: ${roleText(r.roles)}</p>
          ${r.hls ? `<div class="props"><p class="small muted">${esc(t("reg.p.props"))}</p>${r.hls.map(proposal).join("")}</div>` : ""}
          <ul>${r.entries.slice(0, 60).map(entryLink).join("")}</ul>
          ${r.n > 60 ? `<p class="small muted">${esc(t("an.more", { n: num(r.n - 60) }))}</p>` : ""}`;
      }, true);
      let timer = null;
      document.getElementById("rg-q").addEventListener("input", (ev) => { ui.q = ev.target.value; ui.shown = 100; clearTimeout(timer); timer = setTimeout(draw, 200); });
      document.getElementById("rg-multi").addEventListener("change", (ev) => { ui.multi = ev.target.checked; store.set("reg.multi", ui.multi); ui.shown = 100; draw(); });
      document.getElementById("rg-linked").addEventListener("change", (ev) => { ui.linked = ev.target.checked; store.set("reg.linked", ui.linked); ui.shown = 100; draw(); });
      draw();
      return;
    }

    if (tab === "orte") {
      const count = M.places.map(() => [0, 0]);
      for (const [, named, origin] of M.entries) { for (const i of named) count[i][0] += 1; for (const i of origin) count[i][1] += 1; }
      const list = M.places.map((p, i) => ({ p, named: count[i][0], origin: count[i][1] })).sort((a, b) => a.p.name.localeCompare(b.p.name, "de"));
      const linked = list.filter((x) => x.p.links).length;
      box.innerHTML = `
        <div class="anbar"><input id="rg-q" type="search" placeholder="${esc(t("reg.o.filter"))}" aria-label="${esc(t("reg.o.filter"))}">
          <span class="muted small">${esc(t("reg.o.n", { n: num(list.length), linked: num(linked) }))}</span> <a class="small" href="#/karte">${esc(t("reg.o.map"))}</a></div>
        <div class="scroll"><table class="scores"><thead><tr><th>${esc(t("map.col.place"))}</th><th>${esc(t("reg.o.named"))}</th><th>${esc(t("reg.o.origin"))}</th><th>${esc(t("reg.o.links"))}</th><th>${esc(t("map.col.rule"))}</th><th>${esc(t("map.col.names"))}</th></tr></thead>
        <tbody id="rg-body"></tbody></table></div>`;
      const draw = (q) => {
        const w = q.toLowerCase();
        document.getElementById("rg-body").innerHTML = list.filter((x) => !w || (x.p.name + " " + Object.keys(x.p.names).join(" ")).toLowerCase().includes(w)).map(({ p, named, origin }) => {
          const l = p.links || {};
          const links = [l.hls && ext(HLS(l.hls), "HLS"), l.qid && ext(WD(l.qid), "Wikidata"), l.gnd && ext(GND(l.gnd), "GND"), l.geonames && ext(GEON(l.geonames), "GeoNames")].filter(Boolean).join(" · ");
          return `<tr><td><b>${esc(p.name)}</b>${p.canton ? ` (${esc(p.canton)})` : ""}</td><td class="n">${num(named)}</td><td class="n">${num(origin)}</td><td class="small">${links || `<span class="muted">${esc(t("reg.o.nolink"))}</span>`}</td>
            <td class="small">${esc(p.rule)}${p.alias ? " · " + esc(t("map.alias")) : ""}</td><td class="small muted">${esc(Object.keys(p.names).slice(0, 6).join(", "))}</td></tr>`;
        }).join("");
      };
      document.getElementById("rg-q").addEventListener("input", (ev) => draw(ev.target.value));
      draw("");
      return;
    }

    /* offences */
    const counts = A.offences.map(() => 0);
    for (const e of A.entries) for (const o of e[2]) counts[o] += 1;
    const colour = Object.fromEntries(A.groups.map((g) => [g.id, g.farbe || "#898781"]));
    box.innerHTML = `<p class="small"><a href="#/auswertung">${esc(t("reg.d.analysis"))}</a></p>` + A.groups.map((g) => {
      const os = A.offences.map((o, i) => ({ o, i, n: counts[i] })).filter((x) => x.o.group === g.id).sort((a, b) => b.n - a.n);
      if (!os.length) return "";
      return `<section class="an-card"><h2><i class="sw" style="background:${colour[g.id]}"></i>${esc(g.id)} <span class="muted small">${num(os.reduce((a, x) => a + x.n, 0))} ${esc(t("an.mentions"))}</span></h2>
        <table class="scores"><tbody>${os.map(({ o, n }) => `<tr><td><a href="#/search?of=${encodeURIComponent(o.id)}"><b>${esc(o.label)}</b></a></td><td class="n">${num(n)}</td><td class="small muted">${esc(o.hint || "")}</td></tr>`).join("")}</tbody></table></section>`;
    }).join("");
  }

  /* ---------- persons (scripts/personen.py) ---------- */
  /* #/register/personen/<id> opens one person (the address the joint index links to) */
  function people_tab(box, R, ctx, entryLink, pick) {
    const { t, esc, num, store } = ctx;
    const list = Object.values(R.persons);
    const byId = new Map(list.map((p) => [p.id, p]));
    const only = pick && byId.get(decodeURIComponent(pick));
    const ui = { q: "", cand: only ? false : store.get("reg.pp.cand", false), multi: only ? false : store.get("reg.pp.multi", false), shown: 100 };
    const plain = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const hay = new Map();
    const yrs = (y) => (y ? (y[0] === y[1] ? String(y[0]) : `${y[0]}–${y[1]}`) : "");
    const withCand = list.filter((p) => p.cands.length).length;
    const z = R.zaehlung;
    box.innerHTML = `
      <p class="small muted">${esc(t("reg.pp.stats", { p: num(z.personen), m: num(z.erwaehnungen), e: num(z.eintraege), c: num(withCand) }))}</p>
      <div class="anbar">
        <input id="rg-q" type="search" placeholder="${esc(t("reg.pp.filter"))}" aria-label="${esc(t("reg.pp.filter"))}">
        <label><input type="checkbox" id="rg-multi" ${ui.multi ? "checked" : ""}> ${esc(t("reg.pp.multi"))}</label>
        <label><input type="checkbox" id="rg-cand" ${ui.cand ? "checked" : ""}> ${esc(t("reg.pp.cand", { n: num(withCand) }))}</label>
        <span id="rg-n" class="muted small"></span>
      </div>
      <div id="rg-list" class="reglist"></div>`;
    const badge = (b) => Object.keys(b).map((k) => `<span class="badge ${k === "gt" ? "st-GT" : "st-NEW"}" title="${esc(t("reg.pp.basis." + k))}">${esc(t("reg.pp.b." + k))}</span>`).join(" ");
    const cand = (c) => `<div class="prop ${c.grade === "wahrscheinlich" ? "likely" : ""}">
        <span class="badge ${c.grade === "wahrscheinlich" ? "st-GT" : "st-NEW"}">${esc(t("reg.grade." + (c.grade === "wahrscheinlich" ? "likely" : "possible")))}</span>
        <b>${c.url ? ext(esc(c.url), esc(c.label)) : esc(c.label)}</b> <span class="muted small">${esc(SRC[c.source] || c.source)}${c.years ? " · " + yrs(c.years) : ""}</span>
        <span class="small muted">${esc(t("reg.pp.rule." + c.rule.split("+").length, { r: c.rule }))}</span></div>`;
    const row = (p, i) => `<details class="regrow" data-i="${i}">
        <summary><span class="rn">${esc(p.name)}</span> <span class="muted small">${num(p.entries.length)} ${esc(t("entry", null, p.entries.length))}${p.years ? " · " + yrs(p.years) : ""}${p.places.length ? " · " + esc(p.places.join(", ")) : ""}${p.offices.length ? " · " + esc(p.offices.slice(0, 2).join(", ")) : ""}</span>
          ${p.cands.length ? `<span class="badge ${p.cands.some((c) => c.grade === "wahrscheinlich") ? "st-GT" : "st-NEW"}">${esc(t("reg.pp.ncand", { n: num(p.cands.length) }))}</span>` : ""}</summary>
        <div class="regbody"></div></details>`;
    let rows = [];
    const draw = () => {
      const words = plain(ui.q).split(/\s+/).filter(Boolean);
      rows = list.filter((p) => {
        if (only && !ui.q) return p === only;
        if (ui.cand && !p.cands.length) return false;
        if (ui.multi && p.entries.length < 2) return false;
        if (!words.length) return true;
        if (!hay.has(p)) hay.set(p, plain([p.name, ...p.forms, ...p.places, ...p.offices].join(" ")));
        return words.every((w) => hay.get(p).includes(w));
      });
      document.getElementById("rg-n").textContent = t("reg.pp.n", { n: num(rows.length), all: num(list.length) });
      document.getElementById("rg-list").innerHTML = rows.slice(0, ui.shown).map(row).join("") +
        (rows.length > ui.shown ? `<button type="button" class="linkish" id="rg-more">${esc(t("search.more", { n: Math.min(100, rows.length - ui.shown), rest: rows.length - ui.shown }))}</button>` : "") +
        (!rows.length ? `<p class="empty">${esc(t("list.none"))}</p>` : "");
      const more = document.getElementById("rg-more");
      more && more.addEventListener("click", () => { ui.shown += 100; draw(); });
    };
    document.getElementById("rg-list").addEventListener("toggle", (ev) => {
      const d = ev.target.closest("details.regrow");
      if (!d || !d.open) return;
      const body = d.querySelector(".regbody");
      if (body.children.length) return;
      const p = rows[+d.dataset.i];
      body.innerHTML = person_body(p);
    }, true);
    const person_body = (p) => {
      const roles = Object.entries(p.roles).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${esc(t("reg.role." + k))} ${num(v)}`).join(", ");
      const rel = p.relations.map((x) => { const o = x.id && byId.get(x.id); return `${esc(t("reg.rel." + x.art))}: ${o ? `<a href="#" class="rg-go" data-q="${esc(o.name)}">${esc(o.name)}</a>` : esc(x.von)}`; });
      return `
        <p class="small">${badge(p.basis)} ${p.forms.length > 1 ? `${esc(t("reg.p.forms"))}: ${p.forms.map(esc).join(" · ")}` : ""}</p>
        <p class="small">${esc(t("reg.p.roles"))}: ${roles}${p.offices.length ? ` · ${esc(t("reg.pp.office"))}: ${p.offices.map(esc).join(", ")}` : ""}${p.places.length ? ` · ${esc(t("reg.pp.origin"))}: ${p.places.map(esc).join(", ")}` : ""}</p>
        ${rel.length ? `<p class="small">${[...new Set(rel)].join(" · ")}</p>` : ""}
        ${p.cands.length ? `<div class="props"><p class="small muted">${esc(t("reg.pp.props"))}</p>${p.cands.slice(0, 12).map(cand).join("")}${p.cands.length > 12 ? `<p class="small muted">${esc(t("an.more", { n: num(p.cands.length - 12) }))}</p>` : ""}</div>` : ""}
        <ul>${p.entries.slice(0, 60).map(entryLink).join("")}</ul>
        <p class="small muted"><a href="#/register/personen/${encodeURIComponent(p.id)}">${esc(t("reg.pp.link"))}</a> · ${esc(p.id)}</p>`;
    };
    document.getElementById("rg-list").addEventListener("click", (ev) => {
      const a = ev.target.closest("a.rg-go");
      if (!a) return;
      ev.preventDefault();
      ui.q = a.dataset.q; document.getElementById("rg-q").value = ui.q; ui.shown = 100; draw();
    });
    let timer = null;
    document.getElementById("rg-q").addEventListener("input", (ev) => { ui.q = ev.target.value; ui.shown = 100; clearTimeout(timer); timer = setTimeout(draw, 200); });
    document.getElementById("rg-multi").addEventListener("change", (ev) => { ui.multi = ev.target.checked; store.set("reg.pp.multi", ui.multi); ui.shown = 100; draw(); });
    document.getElementById("rg-cand").addEventListener("change", (ev) => { ui.cand = ev.target.checked; store.set("reg.pp.cand", ui.cand); ui.shown = 100; draw(); });
    draw();
    if (only) { const d = document.querySelector("details.regrow"); if (d) d.open = true; }
  }

  return { show };
})();
