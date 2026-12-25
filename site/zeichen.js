/* Berner Turmbücher — Bild und Strafe: the drawings in the margins beside the sentences.
   Loaded by app.js on #/zeichen. Data: data/zeichen.json (scripts/zeichnungen.py build → zeichnungen/).
   A group is one sentence with all drawings beside it. ``text`` are the punishments the text names there
   (fine kinds), ``daten`` the kinds recorded for the whole entry (coarse). */
window.TBSigns = (() => {
  "use strict";
  let data = null;
  const STAND = ["gleich", "mehr", "anders", "ohne"];

  async function show(app, ctx, qs) {
    const { t, esc, num, json } = ctx;
    app.innerHTML = `<p class="loading">${esc(t("loading"))}</p>`;
    let D;
    try { if (!data) data = json("data/zeichen.json"); D = await data; } catch (e) { data = null; app.innerHTML = `<p>${esc(t("error.load"))}: ${esc(e.message)}</p>`; return; }
    const q = new URLSearchParams(qs || "");
    const ART = Object.fromEntries(D.arten.map((a) => [a.id, a])), FINE = Object.fromEntries(D.strafen.map((x) => [x.id, x.label]));
    const quelle = q.get("quelle") === "daten" ? "daten" : "text", G = D.gruppen;
    const SAN = [...(quelle === "text" ? D.strafen.map((x) => x.id) : Object.keys(D.sanktionen)).filter((x) => x !== "unbekannt"), "keine"];
    const pick = (k, ok) => (ok(q.get(k)) ? q.get(k) : "");
    const ui = { art: pick("art", (v) => ART[v]), strafe: pick("strafe", (v) => SAN.includes(v)), stand: pick("stand", (v) => STAND.includes(v)), quelle };
    /* the sentences used: what the text says beside the drawing, or as recorded for the entry */
    const sanOf = (g) => (g[quelle].length ? g[quelle] : ["keine"]);
    const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);
    const label = (a) => (ART[a] ? ART[a].label : a);
    const san = (s) => (s === "keine" ? t(quelle === "text" ? "zs.none.text" : "zs.none") : FINE[s] || D.sanktionen[s] || s);
    const href = (o) => { const u = new URLSearchParams(); for (const [k, v] of Object.entries({ ...ui, ...o })) if (v && !(k === "quelle" && v === "text")) u.set(k, v); const s = u.toString(); return "#/zeichen" + (s ? "?" + s : ""); };
    const option = (v, l, cur) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(l)}</option>`;

    const cnt = (x) => G.filter((g) => g.stand === x).length;
    const same = cnt("gleich"), more = cnt("mehr"), other = cnt("anders"), base = same + more + other;

    /* picture by sentence: of 100 proceedings with this picture, so many name this sentence */
    const used = SAN.filter((s) => G.some((g) => sanOf(g).includes(s))), cols = used.filter((s) => s !== "keine");
    const shade = (p) => (p === 0 ? "" : p < 10 ? "h1" : p < 25 ? "h2" : p < 50 ? "h3" : p < 75 ? "h4" : p < 90 ? "h5" : "h6");
    const matrix = () => `<div class="scroll"><table class="mx zmx"><thead><tr><th>${esc(t("zs.art"))}</th>${cols.map((s) => `<th>${esc(san(s))}</th>`).join("")}<th>${esc(t("zs.n"))}</th><th>${esc(san("keine"))}</th></tr></thead><tbody>${D.arten.map((a) => {
      const all = G.filter((g) => g.arten.includes(a.id)), gs = all.filter((g) => g[quelle].length), rest = all.length - gs.length; if (!all.length) return "";
      return `<tr><th scope="row"><a href="${href({ art: a.id, strafe: "", stand: "" })}">${esc(a.label)}</a><span class="small muted">${esc(a.sinn)}</span></th>${cols.map((s) => {
        const k = gs.filter((g) => sanOf(g).includes(s)).length, p = pct(k, gs.length);
        return `<td class="${shade(p)} ${(quelle === "text" ? a.strafen : a.strafen.map((x) => D.strafen.find((y) => y.id === x).grob)).includes(s) ? "soll" : ""}">${k ? `<a href="${href({ art: a.id, strafe: s, stand: "" })}" title="${esc(t("an.of", { k: num(k), n: num(gs.length) }))}"><b>${p}</b><span>${num(k)}</span></a>` : "·"}</td>`;
      }).join("")}<td class="n">${num(gs.length)}</td><td class="n">${rest ? `<a href="${href({ art: a.id, strafe: "keine", stand: "" })}">${num(rest)}</a>` : "·"}</td></tr>`;
    }).join("")}</tbody></table></div>`;

    /* the other way round: how many of the sentences carry a picture, volume by volume */
    const reverse = () => {
      const V = D.baende, max = 100;
      return `<div class="scroll"><table class="zrev"><thead><tr><th>${esc(t("zs.vol"))}</th>${D.rueck.map((r) => `<th>${esc(san(r))}</th>`).join("")}</tr></thead><tbody>${V.map((v) => `<tr><th scope="row">${esc(v.v)} <span class="small muted">${esc(v.jahre)}</span></th>${D.rueck.map((r) => {
        const [k, n] = v.s[r] || [0, 0], p = pct(k, n);
        return `<td title="${esc(t("an.of", { k: num(k), n: num(n) }))}">${n ? `<span class="zbar"><i style="width:${(100 * p) / max}%"></i></span><span class="zval">${num(k)} / ${num(n)}</span>` : `<span class="muted">–</span>`}</td>`;
      }).join("")}</tr>`).join("")}</tbody></table></div>`;
    };

    const sel = G.filter((g) => (!ui.art || g.arten.includes(ui.art)) && (!ui.strafe || sanOf(g).includes(ui.strafe)) && (!ui.stand || g.stand === ui.stand));
    const chips = (xs, cls) => xs.map((x) => `<span class="badge ${cls}">${esc(cls === "zart" ? label(x) : san(x))}</span>`).join(" ");
    const card = (g) => `<article class="zcard">
        <div class="zpics">${g.bilder.map((b) => `<a href="#/page/${encodeURIComponent(b.key)}" title="${esc(t("zs.topage"))}"><img src="data/zeichnungen/${encodeURIComponent(b.id)}.jpg" alt="${esc(b.arten.map(label).join(", "))}" loading="lazy" width="${b.w}" height="${b.h}"></a>`).join("")}</div>
        <div class="zbody"><a class="who" href="#/page/${encodeURIComponent(g.bilder[0].key)}">${esc(g.titel || g.band)}</a>
          <div class="small muted">${esc([g.band, g.jahr].filter(Boolean).join(" · "))}</div>
          <div class="zrow"><span class="small muted">${esc(t("zs.pic"))}</span> ${chips(g.arten, "zart")}</div>
          <div class="zrow"><span class="small muted">${esc(t("zs.txt"))}</span> ${g.text.length ? g.text.map((x) => `<span class="badge zsan">${esc(FINE[x])}</span>`).join(" ") : `<span class="small">${esc(t("zs.none.text"))}</span>`}</div>
          ${g.gemildert ? `<p class="small">${esc(t("zs.mild", { s: FINE[g.gemildert] }))}</p>` : ""}${g.befund ? `<p class="small">${esc(g.befund)}</p>` : ""}${g.beleg ? `<p class="small zq">«${esc(g.beleg)}»</p>` : ""}
          <span class="badge zst-${g.stand}" title="${esc(t("zs.st." + g.stand + ".title"))}">${esc(t("zs.st." + g.stand))}</span></div></article>`;
    const STEP = 60;

    app.innerHTML = `<div class="tban tbz">
      <section class="intro"><h1>${esc(t("zs.h1"))} <span class="badge proto">${esc(t("proto"))}</span></h1>
        <p>${esc(t("zs.intro", { n: num(D.bilder), g: num(G.length), v: num(D.baende.length), a: D.von, b: D.bis, d: num(D.doppel) }))}</p>
        <details class="caveat"><summary>${esc(t("an.caveat.short"))}</summary><p>${esc(t("zs.caveat", { d: num(D.doppel), s: num(G.filter((g) => g.bild).length), bk: num(D.blind[0]), bn: num(D.blind[1]) }))}</p></details></section>
      <div class="an-tiles">
        <div><b>${num(D.bilder)}</b><span>${esc(t("zs.t.pics"))}</span></div>
        <div><b>${pct(same + more, base)} %</b><span>${esc(t("zs.t.same", { k: num(same + more), n: num(base), bk: num(D.blind[0]), bn: num(D.blind[1]) }))}</span></div>
        <div><b>${num(other)}</b><span>${esc(t("zs.t.other"))}</span></div>
        <div><b>${num(G.length - base)}</b><span>${esc(t("zs.t.none"))}</span></div></div>
      <section class="an-card"><h2>${esc(t("zs.m.h2"))}</h2><p class="small muted">${esc(t("zs.m.note"))}</p>
        <p class="small"><label>${esc(t("zs.src"))} <select id="z-src">${option("text", t("zs.src.text"), ui.quelle)}${option("daten", t("zs.src.daten"), ui.quelle)}</select></label></p>${matrix()}</section>
      <section class="an-card"><h2>${esc(t("zs.r.h2"))}</h2><p class="small muted">${esc(t("zs.r.note"))}</p>${reverse()}</section>
      <section class="an-card" id="z-list"><h2>${esc(t("zs.g.h2"))}</h2>
        <div class="anbar" role="group" aria-label="${esc(t("an.filters"))}">
          <label>${esc(t("zs.art"))} <select data-z="art">${option("", t("an.all"), ui.art)}${D.arten.filter((a) => G.some((g) => g.arten.includes(a.id))).map((a) => option(a.id, a.label, ui.art)).join("")}</select></label>
          <label>${esc(t("zs.san"))} <select data-z="strafe">${option("", t("an.all"), ui.strafe)}${used.map((s) => option(s, san(s), ui.strafe)).join("")}</select></label>
          <label>${esc(t("zs.stand"))} <select data-z="stand">${option("", t("an.all"), ui.stand)}${STAND.map((s) => option(s, t("zs.st." + s), ui.stand)).join("")}</select></label>
          <span class="muted small" aria-live="polite">${esc(t("an.of", { k: num(sel.length), n: num(G.length) }))}</span></div>
        <p class="small"><a href="data/zeichnungen.zip" download>${esc(t("zs.zip"))}</a> · <a href="data/zeichnungen.csv" download>${esc(t("zs.csv"))}</a></p>
        <div class="zgrid" id="z-grid">${sel.slice(0, STEP).map(card).join("") || `<p class="empty">${esc(t("an.none"))}</p>`}</div>
        ${sel.length > STEP ? `<p><button type="button" class="linkish" id="z-more">${esc(t("zs.more", { n: num(sel.length - STEP) }))}</button></p>` : ""}</section></div>`;

    const go = (o) => { const y = scrollY; history.replaceState(null, "", location.pathname + location.search + href(o)); show(app, ctx, href(o).split("?")[1] || "").then(() => scrollTo(0, y)); };
    app.querySelector("#z-src").addEventListener("change", (ev) => go({ quelle: ev.target.value, strafe: "" }));
    app.querySelectorAll("[data-z]").forEach((s) => s.addEventListener("change", () => go({ [s.dataset.z]: s.value })));
    app.querySelector(".zmx").addEventListener("click", (ev) => {      // a cell or a row head: down to its pictures
      const a = ev.target.closest("a"); if (!a) return;
      ev.preventDefault();
      history.replaceState(null, "", location.pathname + location.search + a.getAttribute("href"));
      show(app, ctx, a.getAttribute("href").split("?")[1] || "").then(() => document.getElementById("z-list").scrollIntoView());
    });
    const btn = document.getElementById("z-more");
    if (btn) btn.addEventListener("click", () => { document.getElementById("z-grid").insertAdjacentHTML("beforeend", sel.slice(STEP).map(card).join("")); btn.parentElement.remove(); });
  }
  return { show };
})();
