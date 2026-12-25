/* Berner Turmbücher — Auswertung in five questions: what is handed down, what is alleged,
   who is accused, how is the proceeding conducted, how does it end.
   Loaded by app.js on #/auswertung. Data: data/analysis.json (scripts/build_site.py, write_analysis).
   Counted are cases (entries of one proceeding joined, entries/faelle.jsonl) or, on request, entries.
   Every share names its base; a band shows the 95 % range (Wilson) of a share from few cases.
   Everything counted here was labelled by language models on a machine reading. */
window.TBAnalysis = (() => {
  "use strict";
  const LIBS = ["https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js", "https://cdnjs.cloudflare.com/ajax/libs/d3-sankey/0.12.3/d3-sankey.min.js"];
  const BIN = 25;               // years per period
  const MIN = 20;               // no line point for a share on fewer cases; bars and cells are marked
  let data = null, lib = null;

  const load = (src) => new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = () => no(new Error(src)); document.head.appendChild(s); });
  async function ready(json) {
    if (!lib) lib = (async () => { for (const l of LIBS) await load(l); })();
    if (!data) data = json("data/analysis.json");
    await lib;
    return data;
  }
  /* series of volumes: 0 Turmbücher, 1 Gross-Turmbücher, 2 Klein-Turmbücher and Henzi */
  const seriesOf = (v) => { const n = +(/IX (\d+)/.exec(v) || [])[1]; return n >= 493 && n <= 504 ? 1 : n >= 505 || !n ? 2 : 0; };
  const wilson = (k, n) => {
    if (!n) return [0, 0];
    const z = 1.96, p = k / n, d = 1 + z * z / n, c = p + z * z / (2 * n), r = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n));
    return [Math.max(0, (c - r) / d), Math.min(1, (c + r) / d)];
  };

  async function show(app, ctx, qs) {
    const { t, esc, num, json } = ctx;
    app.innerHTML = `<p class="loading">${esc(t("loading"))}</p>`;
    let D;
    try { D = await ready(json); } catch (e) { app.innerHTML = `<p>${esc(t("error.load"))}: ${esc(e.message)}</p>`; return; }
    const UNCLEAR = D.offences.findIndex((o) => o.id === "unklar"), UNKNOWN = D.sanctions.findIndex((s) => s.id === "unbekannt");
    const ser = D.volumes.map(seriesOf);
    const SERIES = [0, 1, 2].map((i) => t("an.series." + i));
    /* one shape for both units */
    const unit = (rows, year, off, san, ver, acc) => {
      const f = D.entries[rows[0]];
      return { rows, year, off, san: san.filter((x) => x !== UNKNOWN), ver, acc, s: ser[f[5]], vol: f[5], title: f[6], id: f[0], old: rows.some((r) => D.entries[r][9]) };
    };
    const UNITS = { f: D.cases.map((c) => unit(...c)), e: D.entries.map((e, i) => unit([i], e[1], e[2], e[3], e[7], e[8])) };
    const [yMin, yMax] = d3.extent(D.entries.filter((e) => e[1]), (e) => e[1]);

    const q = new URLSearchParams(qs || "");
    const int = (v, d) => (/^\d{4}$/.test(v || "") ? Math.min(yMax, Math.max(yMin, +v)) : d);
    const offId = (v) => D.offences.findIndex((o) => o.id === v);
    const ui = { von: int(q.get("von"), yMin), bis: int(q.get("bis"), yMax), reihe: ["0", "1", "2"].includes(q.get("reihe")) ? q.get("reihe") : "",
                 delikt: offId(q.get("delikt")) >= 0 ? q.get("delikt") : "", sex: ["m", "w"].includes(q.get("sex")) ? q.get("sex") : "",
                 einheit: q.get("einheit") === "e" ? "e" : "f", neu: q.get("neu") === "1", allein: q.get("allein") !== "0", rechts: q.get("rechts") === "aus" ? "aus" : "co", gruppe: D.groups.some((g) => g.id === q.get("gruppe")) ? q.get("gruppe") : "" };
    const opt = (v, label, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(label)}</option>`;
    const card = (k, extra = "") => `<section class="an-card" id="an-${k}">
        <h2>${esc(t(`an.${k}.h2`))}</h2><p class="small muted">${esc(t(`an.${k}.note`))}</p>${extra}
        <p class="small an-base" id="an-${k}-base"></p><div id="an-${k}-c"></div><div class="an-pick" id="an-${k}-pick"></div>
        <details class="tableview"><summary>${esc(t("an.table"))}</summary><div class="scroll" id="an-${k}-t"></div></details></section>`;

    app.innerHTML = `<div class="tban">
      <section class="intro">
        <h1>${esc(t("an.h1"))} <span class="badge proto">${esc(t("proto"))}</span></h1>
        <p>${esc(t("an.intro", { cases: num(D.cases.length), n: num(D.entries.length), vols: num(D.volumes.length), joined: num(D.joined[0]) }))}</p>
        <details class="caveat"><summary>${esc(t("an.caveat.short"))}</summary><p>${esc(t("an.caveat", { model: D.model.join(", ") || "–" }))}</p></details>
      </section>
      <div class="anbar an-filters" role="group" aria-label="${esc(t("an.filters"))}">
        <label>${esc(t("an.unit"))} <select data-ui="einheit">${opt("f", t("an.unit.f"), ui.einheit)}${opt("e", t("an.unit.e"), ui.einheit)}</select></label>
        <label>${esc(t("an.from"))} <input type="number" data-ui="von" min="${yMin}" max="${yMax}" value="${ui.von}"></label>
        <label>${esc(t("an.to"))} <input type="number" data-ui="bis" min="${yMin}" max="${yMax}" value="${ui.bis}"></label>
        <label>${esc(t("an.series"))} <select data-ui="reihe">${opt("", t("an.all"), ui.reihe)}${SERIES.map((s, i) => opt(String(i), s, ui.reihe)).join("")}</select></label>
        <label>${esc(t("an.col.off"))} <select data-ui="delikt">${opt("", t("an.all"), ui.delikt)}${D.offences.map((o) => [o.id, o.label]).sort((a, b) => a[1].localeCompare(b[1], "de")).map(([id, l]) => opt(id, l, ui.delikt)).join("")}</select></label>
        <label>${esc(t("an.sex"))} <select data-ui="sex">${opt("", t("an.all"), ui.sex)}${opt("w", t("an.sex.w"), ui.sex)}${opt("m", t("an.sex.m"), ui.sex)}</select></label>
        <label><input type="checkbox" data-ui="neu" ${ui.neu ? "checked" : ""}> ${esc(t("an.neu"))}</label>
      </div>
      <p class="small"><span id="an-n" aria-live="polite"></span> <button type="button" class="linkish" id="an-reset">${esc(t("an.reset"))}</button> <button type="button" class="linkish" id="an-csv">${esc(t("an.csv"))}</button></p>
      <div class="an-tiles" id="an-tiles"></div>
      ${card("ueb")}
      ${card("fluss", `<div class="anbar"><label>${esc(t("an.fluss.right"))} <select id="an-rechts">${opt("co", t("an.fluss.co"), ui.rechts)}${opt("aus", t("an.fluss.aus"), ui.rechts)}</select></label></div>`)}
      ${card("was", `<div class="anbar"><label>${esc(t("an.was.show"))} <select id="an-gruppe">${opt("", t("an.was.groups"), ui.gruppe)}${D.groups.map((g) => opt(g.id, g.id, ui.gruppe)).join("")}</select></label></div>`)}
      ${card("co")}
      ${card("wer")}
      ${card("wie")}
      ${card("aus", `<div class="anbar"><label><input type="checkbox" id="an-allein" ${ui.allein ? "checked" : ""}> ${esc(t("an.aus.single"))}</label></div>`)}
      <div class="tip an-tip" id="an-tip" hidden></div></div>`;

    const $ = (id) => document.getElementById(id);
    const tip = $("an-tip");
    const showTip = (ev, html) => {
      tip.innerHTML = html; tip.hidden = false;
      const w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, ev.clientX + 12)) + "px";
      tip.style.top = (ev.clientY + 16 + h > window.innerHeight ? ev.clientY - h - 10 : ev.clientY + 16) + "px";
    };
    const hideTip = () => { tip.hidden = true; };
    const word = (n) => t(ui.einheit === "f" ? "an.case" : "entry", null, n);
    const nU = (n) => `${num(n)} ${word(n)}`;
    const pc = (x) => (100 * x).toLocaleString(t("locale"), { maximumFractionDigits: x > 0 && x < 0.095 ? 1 : 0 }) + " %";
    const inks = (n) => (n < MIN ? ` <span class="muted">${esc(t("an.few"))}</span>` : "");
    const accOf = (u) => (ui.sex ? u.acc.filter((p) => p[0] === ui.sex) : u.acc);
    const table = (id, head, rows) => {
      $(id).innerHTML = `<table class="scores"><thead><tr>${head.map((h) => `<th scope="col">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) =>
        `<tr>${r.map((v, i) => (i ? `<td class="n">${esc(String(v))}</td>` : `<th scope="row">${esc(String(v))}</th>`)).join("")}</tr>`).join("")}</tbody></table>`;
    };

    function pick(k, title, list) {
      const el = $(`an-${k}-pick`), max = 60;
      app.querySelectorAll(".an-pick").forEach((x) => { x.innerHTML = ""; });
      el.innerHTML = `<div class="an-picked"><h3>${esc(title)} <span class="muted small">${nU(list.length)}</span>
        <button type="button" class="linkish">${esc(t("an.close"))}</button></h3>
        <ul>${list.slice(0, max).map((u) => `<li><a href="#/e/${encodeURIComponent(u.id)}/1">${esc(u.title || u.id)}</a> <span class="muted small">${u.year || ""} · ${esc(D.volumes[u.vol])}${u.rows.length > 1 ? " · " + u.rows.slice(1).map((r) => `<a href="#/e/${encodeURIComponent(D.entries[r][0])}/1">${esc(t("entry.abbr"))} ${+D.entries[r][0].split("_e").pop()}</a>`).join(", ") : ""}</span></li>`).join("")}</ul>
        ${list.length > max ? `<p class="small muted">${esc(t("an.more", { n: num(list.length - max) }))}</p>` : ""}</div>`;
      el.querySelector("button").addEventListener("click", () => { el.innerHTML = ""; });
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    /* mouse, keyboard and touch on one mark */
    const act = (sel, html, label, click) => sel.attr("tabindex", 0).attr("role", "button").attr("aria-label", label)
      .on("mousemove", (ev, d) => showTip(ev, html(d))).on("mouseleave", hideTip)
      .on("focus", (ev, d) => { const r = ev.target.getBoundingClientRect(); showTip({ clientX: r.left, clientY: r.bottom }, html(d)); }).on("blur", hideTip)
      .on("click", (ev, d) => { hideTip(); click(d); })
      .on("keydown", (ev, d) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); hideTip(); click(d); } });
    const svgIn = (el, W, H, label) => d3.select(el).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("width", W).attr("height", H).attr("role", "group").attr("aria-label", label);
    const width = (el) => Math.max(280, el.clientWidth || 800);
    const empty = (k, msg) => { $(`an-${k}-c`).innerHTML = `<p class="empty">${esc(t(msg || "an.none"))}</p>`; $(`an-${k}-t`).innerHTML = ""; $(`an-${k}-base`).textContent = ""; };

    /* share per period: line and 95 % band; periods with fewer than MIN cases are left out (table: all) */
    function shareLine(el, W, H, rows, yTop, title, k, detailed) {
      const m = { l: 40, r: 16, t: 22, b: 22 };
      const x = d3.scaleLinear().domain([rows[0].s, rows[rows.length - 1].s + BIN]).range([m.l, W - m.r]);
      const y = d3.scaleLinear().domain([0, yTop]).range([H - m.b, m.t]);
      const svg = svgIn(el, W, H, title), mid = (r) => x(r.s + BIN / 2);
      svg.append("text").attr("class", "ptitle").attr("x", 0).attr("y", 12).text(title);
      const ticks = y.ticks(detailed ? 5 : 3);
      svg.append("g").attr("class", "grid").selectAll("line").data(ticks).join("line").attr("x1", m.l).attr("x2", W - m.r).attr("y1", y).attr("y2", y);
      svg.append("g").selectAll("text").data(ticks).join("text").attr("x", m.l - 5).attr("y", y).attr("dy", "0.32em").attr("text-anchor", "end").text((d) => pc(d));
      const yrs = x.ticks(Math.max(2, Math.floor(W / 90))).filter((d) => d % 50 === 0 || rows.length < 5);
      svg.append("g").selectAll("text").data(yrs).join("text").attr("x", x).attr("y", H - 6).attr("text-anchor", "middle").text((d) => d);
      const ok = (r) => r.n >= MIN;
      svg.append("path").datum(rows).attr("class", "band").attr("d", d3.area().defined(ok).x(mid).y0((r) => y(Math.min(yTop, wilson(r.k, r.n)[0]))).y1((r) => y(Math.min(yTop, wilson(r.k, r.n)[1]))));
      svg.append("path").datum(rows).attr("class", "ln").attr("d", d3.line().defined(ok).x(mid).y((r) => y(r.k / r.n)));
      svg.append("g").selectAll("circle").data(rows.filter(ok)).join("circle").attr("class", "pt").attr("cx", mid).attr("cy", (r) => y(r.k / r.n)).attr("r", 4);
      const html = (r) => { const w = wilson(r.k, r.n); return `<b>${esc(title)}, ${r.s}–${r.s + BIN - 1}</b><div>${pc(r.k / r.n)} · ${esc(t("an.of", { k: num(r.k), n: num(r.n) }))}</div><div class="muted">${esc(t("an.range", { a: pc(w[0]), b: pc(w[1]) }))}</div>${inks(r.n)}`; };
      act(svg.append("g").selectAll("rect").data(rows.filter(ok)).join("rect").attr("class", "hit").attr("x", (r) => x(r.s)).attr("width", x(rows[0].s + BIN) - x(rows[0].s)).attr("y", m.t).attr("height", H - m.t - m.b),
        html, (r) => `${title}, ${r.s}–${r.s + BIN - 1}: ${pc(r.k / r.n)}`, (r) => pick(k, `${title}, ${r.s}–${r.s + BIN - 1}`, r.es));
    }
    const periods = (us, hit) => {
      const a = Math.floor(ui.von / BIN) * BIN, rows = d3.range(a, ui.bis + 1, BIN).map((s) => ({ s, n: 0, k: 0, es: [] }));
      for (const u of us) { const r = rows[Math.floor((u.year - a) / BIN)]; r.n += 1; if (hit(u)) { r.k += 1; r.es.push(u); } }
      return rows;
    };
    /* horizontal bars; two parts for women and men */
    function bars(el, list, o) {
      const W = Math.min(width(el), 860), narrow = W < 520, rh = narrow ? 38 : 24, l = narrow ? 0 : 236, r = 96, top = narrow ? 16 : 0;
      const svg = svgIn(el, W, list.length * rh + 4, o.label), x = d3.scaleLinear().domain([0, o.max]).range([l, W - r]);
      const g = svg.selectAll("g").data(list).join("g").attr("transform", (d, i) => `translate(0,${i * rh})`);
      g.append("text").attr("class", "blabel").attr("x", narrow ? 0 : l - 8).attr("y", narrow ? 12 : rh / 2).attr("dy", narrow ? 0 : "0.35em").attr("text-anchor", narrow ? "start" : "end").text((d) => d.label);
      g.append("rect").attr("class", (d) => "c1" + (d.n < MIN && o.share ? " few" : "")).attr("x", l).attr("y", top + 5).attr("height", 14).attr("width", (d) => Math.max(1, x(d.v) - l)).attr("rx", 3);
      if (o.rest) g.append("rect").attr("class", "c2").attr("x", (d) => x(d.v) + 2).attr("y", top + 5).attr("height", 14).attr("width", (d) => Math.max(0, x(o.max) - x(d.v) - 2)).attr("rx", 3);
      g.append("text").attr("class", "bval").attr("x", (d) => x(o.rest ? o.max : d.v) + 6).attr("y", top + 12).attr("dy", "0.35em").text(o.value);
      act(g.append("rect").attr("class", "hit").attr("width", W).attr("height", rh), o.html, (d) => `${d.label}: ${o.value(d)}`, (d) => pick(o.k, d.label, d.es));
    }
    /* matrix: share of the row, one hue, number in every cell */
    function matrix(k, rows, cols, cell, corner) {
      const top = d3.max(rows, (r) => d3.max(cols, (c) => cell(r, c).v)) || 1;
      $(`an-${k}-c`).innerHTML = `<div class="scroll"><table class="mx"><thead><tr><th scope="col">${esc(corner)}</th><th scope="col" class="n">n</th>${cols.map((c) => `<th scope="col"><span>${esc(c.label)}</span></th>`).join("")}</tr></thead>
        <tbody>${rows.map((r, i) => `<tr><th scope="row">${esc(r.label)}</th><td class="n">${num(r.n)}</td>${cols.map((c, j) => {
          const x = cell(r, c);
          if (x.v == null) return `<td class="na"></td>`;
          const s = x.k ? Math.min(6, Math.floor(6.99 * Math.sqrt(x.v / top))) : 0;
          return `<td class="h${s}"><button type="button" data-i="${i}" data-j="${j}" ${x.k ? "" : "disabled"} aria-label="${esc(`${r.label}, ${c.label}: ${pc(x.v)}`)}">${x.k ? (x.v < 0.005 ? "<1" : Math.round(100 * x.v)) : "·"}</button></td>`;
        }).join("")}</tr>`).join("")}</tbody></table></div>`;
      $(`an-${k}-c`).querySelectorAll("button[data-i]").forEach((b) => {
        const r = rows[+b.dataset.i], c = cols[+b.dataset.j], x = cell(r, c);
        b.addEventListener("mousemove", (ev) => showTip(ev, `<b>${esc(r.label)} · ${esc(c.label)}</b><div>${pc(x.v)} · ${esc(t("an.of", { k: num(x.k), n: num(r.n) }))}</div>${inks(r.n)}`));
        b.addEventListener("mouseleave", hideTip);
        b.addEventListener("click", () => { hideTip(); pick(k, `${r.label} · ${c.label}`, x.es); });
      });
    }
    const byOffence = (us) => {
      const list = D.offences.map((o, i) => ({ i, label: o.label, es: [] }));
      for (const u of us) for (const o of u.off) list[o].es.push(u);
      return list.map((d) => ({ ...d, n: d.es.length })).filter((d) => d.n && d.i !== UNCLEAR);
    };

    /* ---------- 1 what is handed down ---------- */
    function handedDown(us) {
      const b = 10, el = $("an-ueb-c");
      el.innerHTML = "";
      const a = Math.floor(ui.von / b) * b, rows = d3.range(a, ui.bis + 1, b).map((s) => ({ s, p: [[], [], []] }));
      for (const u of us) rows[Math.floor((u.year - a) / b)].p[u.s].push(u);
      for (const r of rows) r.es = r.p.flat();
      const W = width(el), H = 260, m = { l: 40, r: 6, t: 8, b: 26 };
      el.innerHTML = `<div class="legend">${SERIES.map((s, i) => `<span><i class="s${i + 1}"></i>${esc(s)}</span>`).join("")}</div>`;
      const svg = svgIn(el, W, H, t("an.ueb.h2"));
      const x = d3.scaleBand().domain(rows.map((r) => r.s)).range([m.l, W - m.r]).paddingInner(0.2), y = d3.scaleLinear().domain([0, d3.max(rows, (r) => r.es.length) || 1]).nice().range([H - m.b, m.t]);
      svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(5)).join("line").attr("x1", m.l).attr("x2", W - m.r).attr("y1", y).attr("y2", y);
      svg.append("g").selectAll("text").data(y.ticks(5)).join("text").attr("x", m.l - 5).attr("y", y).attr("dy", "0.32em").attr("text-anchor", "end").text((d) => num(d));
      const every = Math.max(1, Math.ceil(44 / x.step()));
      svg.append("g").selectAll("text").data(rows.filter((r, i) => i % every === 0)).join("text").attr("x", (r) => x(r.s) + x.bandwidth() / 2).attr("y", H - 8).attr("text-anchor", "middle").text((r) => r.s);
      for (const r of rows) {
        let acc = 0;
        r.p.forEach((es, i) => {
          if (!es.length) return;
          const y0 = y(acc), y1 = y(acc + es.length);
          svg.append("rect").attr("class", "c" + (i + 1)).attr("x", x(r.s)).attr("width", x.bandwidth()).attr("y", y1).attr("height", Math.max(1, y0 - y1 - (acc ? 2 : 0))).attr("rx", 2);
          acc += es.length;
        });
      }
      act(svg.append("g").selectAll("rect").data(rows.filter((r) => r.es.length)).join("rect").attr("class", "hit").attr("x", (r) => x(r.s)).attr("width", x.step()).attr("y", m.t).attr("height", H - m.b - m.t),
        (r) => `<b>${r.s}–${r.s + b - 1}</b><div>${nU(r.es.length)}</div>${r.p.map((es, i) => (es.length ? `<div>${esc(SERIES[i])}: ${num(es.length)}</div>` : "")).join("")}<div class="muted">${esc(t("an.tile.san"))}: ${pc(r.es.filter((u) => u.san.length).length / r.es.length)}</div>`,
        (r) => `${r.s}–${r.s + b - 1}: ${nU(r.es.length)}`, (r) => pick("ueb", `${r.s}–${r.s + b - 1}`, r.es));
      table("an-ueb-t", [t("an.col.time"), t("an.n.col"), ...SERIES, t("an.tile.off"), t("an.tile.san")], rows.filter((r) => r.es.length).map((r) =>
        [`${r.s}–${r.s + b - 1}`, num(r.es.length), ...r.p.map((es) => num(es.length)), pc(r.es.filter(named).length / r.es.length), pc(r.es.filter((u) => u.san.length).length / r.es.length)]));
    }
    const named = (u) => u.off.some((o) => o !== UNCLEAR);

    /* ---------- overview: period -> offence -> offence named with it, or outcome (Sankey) ---------- */
    function flow(us) {
      const base = us.filter(named), el = $("an-fluss-c"), co = ui.rechts === "co";
      if (!base.length) return empty("fluss");
      el.innerHTML = `<div class="legend">${D.groups.map((g) => `<span><i style="background:${g.farbe}"></i>${esc(g.id)}</span>`).join("")}</div><div class="scroll"><div class="sk"></div></div>`;
      $("an-fluss-base").textContent = t("an.was.base", { n: nU(base.length), all: num(us.length) });
      const GREY = "#898781", hue = (o) => (D.groups.find((g) => g.id === D.offences[o].group) || {}).farbe || GREY;
      const nodes = new Map(), links = new Map();
      const node = (key, label, color, col, u) => { if (!nodes.has(key)) nodes.set(key, { key, label, color, col, es: new Set() }); nodes.get(key).es.add(u); return key; };
      const link = (source, target, color, u) => { const k = source + ">" + target; if (!links.has(k)) links.set(k, { source, target, color, value: 0, es: [] }); const l = links.get(k); l.value += 1; l.es.push(u); };
      for (const u of base) {
        const s = Math.floor(u.year / BIN) * BIN, off = u.off.filter((o) => o !== UNCLEAR);
        const left = node("t" + s, `${s}–${s + BIN - 1}`, GREY, 0, u);
        for (const o of off) {
          const mid = node("o" + o, D.offences[o].label, hue(o), 1, u);
          link(left, mid, GREY, u);
          const others = co ? off.filter((x) => x !== o).map((x) => ["c" + x, D.offences[x].label, hue(x)]) : u.san.map((x) => ["s" + x, D.sanctions[x].label, GREY]);
          for (const [k, label, color] of others.length ? others : [["-", t(co ? "an.fluss.alone" : "an.fluss.none"), GREY]]) link(mid, node(k, label, color, 2, u), hue(o), u);
        }
      }
      const all = [...nodes.values()], W = Math.max(760, width(el)), H = Math.max(360, 30 * Math.max(...[0, 1, 2].map((c) => all.filter((n) => n.col === c).length)) + 40), l = 110, r = 235;
      const g = d3.sankey().nodeId((d) => d.key).nodeAlign((n) => n.col).nodeSort((a, b) => (a.col === 0 ? d3.ascending(a.key, b.key) : d3.descending(a.value, b.value)))
        .nodeWidth(12).nodePadding(15).extent([[l, 24], [W - r, H - 8]])({ nodes: all, links: [...links.values()] });
      const svg = svgIn(el.querySelector(".sk"), W, H, t("an.fluss.h2"));
      [[l + 12, "end", t("an.col.time")], [g.nodes.find((n) => n.col === 1).x0, "start", t("an.col.off")], [W - r - 12, "start", t(co ? "an.co.b" : "an.fluss.aus")]]
        .forEach(([x, a, s]) => svg.append("text").attr("class", "ptitle").attr("x", x).attr("y", 13).attr("text-anchor", a).text(s));
      const lk = svg.append("g").attr("fill", "none").selectAll("path").data(g.links).join("path").attr("class", "slink").attr("d", d3.sankeyLinkHorizontal()).attr("stroke", (d) => d.color).attr("stroke-width", (d) => Math.max(1, d.width))
        .on("mousemove", (ev, d) => showTip(ev, `<b>${esc(d.source.label)} → ${esc(d.target.label)}</b><div>${nU(d.value)}</div>`))
        .on("mouseenter", (ev, d) => lk.classed("dim", (x) => x !== d)).on("mouseleave", () => { hideTip(); lk.classed("dim", false); })
        .on("click", (ev, d) => { hideTip(); pick("fluss", `${d.source.label} → ${d.target.label}`, d.es); });
      const nd = svg.append("g").selectAll("g").data(g.nodes).join("g");
      nd.append("rect").attr("x", (d) => d.x0).attr("y", (d) => d.y0).attr("width", 12).attr("height", (d) => Math.max(1, d.y1 - d.y0)).attr("rx", 2).attr("fill", (d) => d.color);
      nd.append("text").attr("class", "blabel").attr("x", (d) => (d.col === 0 ? d.x0 - 6 : d.x1 + 6)).attr("y", (d) => (d.y0 + d.y1) / 2).attr("dy", "0.35em").attr("text-anchor", (d) => (d.col === 0 ? "end" : "start")).text((d) => `${d.label} · ${num(d.es.size)}`);
      act(nd.append("rect").attr("class", "hit").attr("x", (d) => d.x0 - 4).attr("y", (d) => (d.y0 + d.y1) / 2 - Math.max(20, d.y1 - d.y0) / 2).attr("width", 20).attr("height", (d) => Math.max(20, d.y1 - d.y0)),
        (d) => `<b>${esc(d.label)}</b><div>${nU(d.es.size)}</div>`, (d) => `${d.label}: ${nU(d.es.size)}`, (d) => pick("fluss", d.label, [...d.es]));
      nd.on("mouseenter", (ev, d) => lk.classed("dim", (x) => x.source !== d && x.target !== d)).on("mouseleave", () => lk.classed("dim", false));
      const right = g.nodes.filter((n) => n.col === 2).sort((a, b) => b.value - a.value);
      table("an-fluss-t", [t("an.col.off"), t("an.n.col"), ...right.map((n) => n.label)], g.nodes.filter((n) => n.col === 1).sort((a, b) => b.es.size - a.es.size).map((n) =>
        [n.label, num(n.es.size), ...right.map((m) => num((links.get(n.key + ">" + m.key) || { value: 0 }).value))]));
    }

    /* ---------- 2 what is alleged ---------- */
    function alleged(us) {
      const base = us.filter(named), el = $("an-was-c");
      if (!base.length) return empty("was");
      el.innerHTML = "";
      $("an-was-base").textContent = t("an.was.base", { n: nU(base.length), all: num(us.length) });
      const items = ui.gruppe ? D.offences.map((o, i) => ({ label: o.label, g: o.group, hit: (u) => u.off.includes(i), i })).filter((o) => o.g === ui.gruppe && o.i !== UNCLEAR)
        : D.groups.map((g) => ({ label: g.id, hit: (u) => u.off.some((o) => o !== UNCLEAR && D.offences[o].group === g.id) }));
      const list = items.map((o) => ({ ...o, rows: periods(base, o.hit) })).filter((o) => d3.sum(o.rows, (r) => r.k));
      if (!list.length || !list[0].rows.some((r) => r.n >= MIN)) return empty("was", "an.fewall");
      const yTop = Math.max(0.05, Math.min(1, 1.12 * d3.max(list, (o) => d3.max(o.rows.filter((r) => r.n >= MIN), (r) => r.k / r.n) || 0)));
      const W = width(el), cols = Math.max(1, Math.min(4, Math.floor(W / 260))), w = Math.floor((W - (cols - 1) * 18) / cols);
      const grid = document.createElement("div");
      grid.className = "an-multi"; grid.style.gridTemplateColumns = `repeat(${cols}, ${w}px)`;
      el.append(grid);
      for (const o of list) { const d = document.createElement("div"); grid.append(d); shareLine(d, w, 150, o.rows, yTop, o.label, "was"); }
      table("an-was-t", [t("an.col.time"), t("an.n.col"), ...list.map((o) => o.label)], list[0].rows.map((r, i) => [`${r.s}–${r.s + BIN - 1}`, num(r.n), ...list.map((o) => (r.n ? pc(o.rows[i].k / r.n) : "–"))]));
    }
    function together(us) {
      const rows = byOffence(us).sort((a, b) => b.n - a.n).slice(0, 14);
      if (rows.length < 2) return empty("co");
      const cell = (r, c) => { if (r.i === c.i) return { v: null }; const es = r.es.filter((u) => u.off.includes(c.i)); return { k: es.length, v: es.length / r.n, es }; };
      const memo = new Map(), m = (r, c) => { const k = r.i + "/" + c.i; if (!memo.has(k)) memo.set(k, cell(r, c)); return memo.get(k); };
      matrix("co", rows, rows, m, t("an.col.off"));
      table("an-co-t", [t("an.co.a"), t("an.co.b"), t("an.n.col")], rows.flatMap((r) => rows.filter((c) => c.i > r.i).map((c) => [r.label, c.label, m(r, c).k])).filter((x) => x[2]).sort((a, b) => b[2] - a[2]).map((x) => [x[0], x[1], num(x[2])]));
    }

    /* ---------- 3 who is accused ---------- */
    function who(us) {
      const ps = us.flatMap((u) => accOf(u).map((p) => ({ p, u }))), el = $("an-wer-c");
      if (!ps.length) return empty("wer");
      const uniq = (xs) => [...new Set(xs.map((x) => x.u))];
      const w = ps.filter((x) => x.p[0] === "w").length, mm = ps.filter((x) => x.p[0] === "m").length;
      const jobs = D.jobs.map((label, i) => { const xs = ps.filter((x) => x.p[1] === i); return { label, v: xs.length, n: xs.length, es: uniq(xs) }; }).filter((d) => d.n).sort((a, b) => b.n - a.n);
      const ages = d3.range(0, 100, 10).map((s) => { const xs = ps.filter((x) => x.p[2] && x.p[2] >= s && x.p[2] < s + 10); return { label: t("an.age", { a: s, b: s + 9 }), v: xs.length, n: xs.length, es: uniq(xs) }; });
      while (ages.length && !ages[ages.length - 1].n) ages.pop();
      const nj = d3.sum(jobs, (d) => d.n), na = d3.sum(ages, (d) => d.n);
      const sexes = byOffence(us).map((o) => { const c = { w: 0, m: 0 }; for (const u of o.es) for (const p of u.acc) if (p[0] in c && p[3].includes(o.i)) c[p[0]] += 1; const n = c.w + c.m; return { label: o.label, n, w: c.w, v: n ? c.w / n : 0, es: o.es.filter((u) => u.acc.some((p) => p[0] === "w" && p[3].includes(o.i))) }; })
        .filter((d) => d.n).sort((a, b) => b.v - a.v);
      $("an-wer-base").textContent = t("an.wer.base", { n: num(ps.length), w: num(w), m: num(mm), pw: pc(w / Math.max(1, w + mm)) });
      el.innerHTML = `${ui.sex ? "" : `<h3>${esc(t("an.wer.sex"))}</h3><div class="legend"><span><i class="s1"></i>${esc(t("an.sex.w"))}</span><span><i class="s2"></i>${esc(t("an.sex.m"))}</span></div><div id="an-wer-1"></div>`}
        <h3>${esc(t("an.wer.jobs"))}</h3><p class="small muted">${esc(t("an.wer.jobs.note", { n: num(nj), p: pc(nj / ps.length) }))}</p><div id="an-wer-2"></div>
        <h3>${esc(t("an.wer.age"))}</h3><p class="small muted">${esc(t("an.wer.age.note", { n: num(na), p: pc(na / ps.length) }))}</p><div id="an-wer-3"></div>
        <p class="small"><a href="#/karte">${esc(t("an.wer.map"))}</a></p>`;
      if (!ui.sex) bars($("an-wer-1"), sexes, { k: "wer", max: 1, rest: true, share: true, label: t("an.wer.sex"), value: (d) => `${pc(d.v)} · n ${num(d.n)}`, html: (d) => `<b>${esc(d.label)}</b><div>${esc(t("an.sex.w"))}: ${num(d.w)} (${pc(d.v)})</div><div>${esc(t("an.sex.m"))}: ${num(d.n - d.w)}</div>${inks(d.n)}` });
      const plain = (label, base) => ({ k: "wer", max: 0, label, value: (d) => num(d.n), html: (d) => `<b>${esc(d.label)}</b><div>${num(d.n)} · ${pc(d.n / base)}</div>` });
      if (nj) bars($("an-wer-2"), jobs, { ...plain(t("an.wer.jobs"), nj), max: d3.max(jobs, (d) => d.n) });
      if (na) bars($("an-wer-3"), ages, { ...plain(t("an.wer.age"), na), max: d3.max(ages, (d) => d.n) });
      table("an-wer-t", ["", t("an.persons"), t("an.sex.w")], [...sexes.map((d) => [d.label, num(d.n), pc(d.v)]), ...jobs.map((d) => [d.label, num(d.n), "–"]), ...ages.map((d) => [d.label, num(d.n), "–"])]);
    }

    /* ---------- 4 how the proceeding is conducted ---------- */
    function conducted(us) {
      const el = $("an-wie-c"), hit = (u) => (u.ver & 1) === 1, rows = periods(us, hit);
      el.innerHTML = `<div id="an-wie-1"></div><h3>${esc(t("an.wie.off"))}</h3><div id="an-wie-2"></div>`;
      $("an-wie-base").textContent = t("an.wie.base", { k: num(us.filter(hit).length), n: num(us.length), p: pc(us.filter(hit).length / us.length) });
      const top = Math.min(1, Math.max(0.05, 1.12 * (d3.max(rows.filter((r) => r.n >= MIN), (r) => r.k / r.n) || 1)));
      if (rows.some((r) => r.n >= MIN)) shareLine($("an-wie-1"), Math.min(860, width(el)), 260, rows, top, t("an.wie.line"), "wie", true);
      else $("an-wie-1").innerHTML = `<p class="empty">${esc(t("an.fewall"))}</p>`;
      const list = byOffence(us).map((d) => { const es = d.es.filter(hit); return { label: d.label, n: d.n, k: es.length, v: es.length / d.n, es }; }).sort((a, b) => b.v - a.v);
      if (list.length) bars($("an-wie-2"), list, { k: "wie", max: d3.max(list, (d) => d.v) || 1, share: true, label: t("an.wie.off"), value: (d) => `${pc(d.v)} · n ${num(d.n)}`, html: (d) => { const w = wilson(d.k, d.n); return `<b>${esc(d.label)}</b><div>${pc(d.v)} · ${esc(t("an.of", { k: num(d.k), n: num(d.n) }))}</div><div class="muted">${esc(t("an.range", { a: pc(w[0]), b: pc(w[1]) }))}</div>${inks(d.n)}`; } });
      table("an-wie-t", ["", t("an.n.col"), t("an.wie.line"), ""], [...rows.filter((r) => r.n).map((r) => [`${r.s}–${r.s + BIN - 1}`, num(r.n), num(r.k), pc(r.k / r.n)]), ...list.map((d) => [d.label, num(d.n), num(d.k), pc(d.v)])]);
    }

    /* ---------- 5 how it ends ---------- */
    function ends(us) {
      const pool = ui.allein ? us.filter((u) => u.off.length === 1) : us, base = pool.filter((u) => u.san.length);
      if (!base.length) return empty("aus", "an.aus.none");
      $("an-aus-base").textContent = t("an.aus.base", { n: nU(base.length), all: num(pool.length), p: pc(base.length / pool.length) });
      const cols = D.sanctions.map((s, i) => ({ i, label: s.label })).filter((s) => s.i !== UNKNOWN);
      const rows = [{ label: t("an.aus.all"), n: base.length, es: base }, ...byOffence(base).sort((a, b) => b.n - a.n)];
      const memo = new Map(), cell = (r, c) => { const k = r.label + "/" + c.i; if (!memo.has(k)) { const es = r.es.filter((u) => u.san.includes(c.i)); memo.set(k, { k: es.length, v: es.length / r.n, es }); } return memo.get(k); };
      matrix("aus", rows, cols, cell, t("an.col.off"));
      table("an-aus-t", [t("an.col.off"), t("an.n.col"), ...cols.map((c) => c.label)], rows.map((r) => [r.label, num(r.n), ...cols.map((c) => num(cell(r, c).k))]));
    }

    const selected = () => {
      const of = ui.delikt ? offId(ui.delikt) : -1;
      return UNITS[ui.einheit].filter((u) => u.year && u.year >= ui.von && u.year <= ui.bis && (ui.reihe === "" || u.s === +ui.reihe) && (of < 0 || u.off.includes(of))
        && (!ui.sex || u.acc.some((p) => p[0] === ui.sex)) && (!ui.neu || !u.old));
    };
    function draw() {
      const us = selected(), undated = UNITS[ui.einheit].filter((u) => !u.year).length;
      $("an-n").textContent = t("an.n", { n: nU(us.length), undated: num(undated) });
      const share = (f) => (us.length ? pc(us.filter(f).length / us.length) : "–");
      $("an-tiles").innerHTML = [[num(us.length), word(us.length)], [num(d3.sum(us, (u) => accOf(u).length)), t("an.persons")], [share(named), t("an.tile.off")], [share((u) => u.san.length), t("an.tile.san")]]
        .map(([v, l]) => `<div><b>${esc(v)}</b><span>${esc(l)}</span></div>`).join("");
      app.querySelectorAll(".an-pick").forEach((x) => { x.innerHTML = ""; });
      if (!us.length) return ["ueb", "fluss", "was", "co", "wer", "wie", "aus"].forEach((k) => empty(k));
      handedDown(us); flow(us); alleged(us); together(us); who(us); conducted(us); ends(us);
    }
    const toUrl = () => {
      const u = new URLSearchParams();
      if (ui.einheit !== "f") u.set("einheit", ui.einheit);
      if (ui.von !== yMin) u.set("von", ui.von);
      if (ui.bis !== yMax) u.set("bis", ui.bis);
      for (const k of ["reihe", "delikt", "sex", "gruppe"]) if (ui[k]) u.set(k, ui[k]);
      if (ui.neu) u.set("neu", "1");
      if (!ui.allein) u.set("allein", "0");
      if (ui.rechts !== "co") u.set("rechts", ui.rechts);
      history.replaceState(null, "", location.pathname + location.search + "#/auswertung" + (u.toString() ? "?" + u : ""));
    };
    app.querySelectorAll("[data-ui]").forEach((el) => el.addEventListener("change", () => {
      const k = el.dataset.ui;
      ui[k] = k === "neu" ? el.checked : k === "von" ? int(el.value, yMin) : k === "bis" ? int(el.value, yMax) : el.value;
      if (ui.von > ui.bis) { if (k === "von") ui.bis = ui.von; else ui.von = ui.bis; }
      for (const y of ["von", "bis"]) app.querySelector(`[data-ui=${y}]`).value = ui[y];
      toUrl(); draw();
    }));
    $("an-gruppe").addEventListener("change", () => { ui.gruppe = $("an-gruppe").value; toUrl(); draw(); });
    $("an-rechts").addEventListener("change", () => { ui.rechts = $("an-rechts").value; toUrl(); draw(); });
    $("an-allein").addEventListener("change", () => { ui.allein = $("an-allein").checked; toUrl(); draw(); });
    $("an-reset").addEventListener("click", () => { history.replaceState(null, "", location.pathname + location.search + "#/auswertung"); show(app, ctx, ""); });
    $("an-csv").addEventListener("click", () => {
      const cellOf = (v) => { const s = String(v ?? ""); return /[";\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
      const head = ["id", "eintraege", "jahr", "band", "reihe", "titel", "delikte", "ausgang", "folter_genannt", "beschuldigte", "frauen", "maenner", "teils_erste_fassung"];
      const rows = selected().map((u) => [u.id, u.rows.map((r) => D.entries[r][0]).join(" "), u.year, D.volumes[u.vol], SERIES[u.s], u.title, u.off.map((o) => D.offences[o].id).join(" "), u.san.map((s) => D.sanctions[s].id).join(" "),
        u.ver & 1, u.acc.length, u.acc.filter((p) => p[0] === "w").length, u.acc.filter((p) => p[0] === "m").length, u.old ? 1 : 0]);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob(["\ufeff" + [head, ...rows].map((r) => r.map(cellOf).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" }));
      a.download = `turmbuecher-${ui.einheit === "f" ? "faelle" : "eintraege"}-${ui.von}-${ui.bis}.csv`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    });
    let wide = window.innerWidth, timer = 0;
    const onResize = () => {
      if (!document.body.contains(tip)) return window.removeEventListener("resize", onResize);
      if (window.innerWidth === wide) return undefined;
      wide = window.innerWidth; clearTimeout(timer); timer = setTimeout(draw, 150);
      return undefined;
    };
    window.addEventListener("resize", onResize);
    draw();
  }

  return { show };
})();
