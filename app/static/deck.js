"use strict";
/* Shows the same slides that the server writes into the PowerPoint file. */
const Deck = (() => {
  const $ = id => document.getElementById(id), box = $("deck"); let D = null, at = 0, file = null, speak = null, turn = 0, back = null, Q = [], ask = 0;
  const el = (tag, css, text) => { const n = document.createElement(tag); if (css) n.style.cssText = css; if (text != null) n.textContent = text; return n; };
  const svg = (tag, props) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in props) n.setAttribute(k, props[k]); return n; };
  function sheet(s) {
    const page = el("div", `background:#${s.bg}`); page.className = "sheet";
    for (const i of s.items) {
      if (i.kind === "text") { const n = el("div", `left:${i.x}px;top:${i.y}px;width:${i.w}px;height:${i.h}px;font:${i.bold ? 600 : 400} ${i.size}px/1.18 ${i.serif ? "'Libre Caslon Display',Georgia,serif" : "'Inter Tight',sans-serif"};letter-spacing:${i.serif ? "-.015em" : 0};color:#${i.color};text-align:${{ l: "left", r: "right", c: "center" }[i.align]}`, i.text); n.className = "t"; page.append(n); }
      else if (i.kind === "rect") page.append(el("div", `left:${i.x}px;top:${i.y}px;width:${i.w}px;height:${i.h}px;background:#${i.color}`));
      else if (i.kind === "table") {
        const t = el("table", `left:${i.x}px;top:${i.y}px;width:${i.widths.reduce((a, b) => a + b)}px;font-size:${i.size}px;color:#0B0D12`), c = el("colgroup"); i.widths.forEach(w => c.append(el("col", `width:${w}px`))); t.append(c);
        i.rows.forEach((r, k) => { const tr = el("tr", `height:${k ? i.height : 32}px`); r.forEach((v, j) => tr.append(el(k ? "td" : "th", `text-align:${i.right.includes(j) ? "right" : "left"};${k ? "" : "color:#6B6A6F"}`, v))); t.append(tr); }); page.append(t);
      } else {
        const g = svg("svg", { viewBox: "0 0 1280 720", width: 1280, height: 720 }), d = i.kind === "line" ? "M" + i.points.map(p => p.join(" ")).join("L") : i.threads.map(t => `M${t[0]} ${t[1]}C${t.slice(2, 8).join(" ")}C${t.slice(8).join(" ")}`).join("");
        g.append(svg("path", { d, fill: "none", stroke: "#" + i.color, "stroke-width": i.width, "stroke-opacity": i.alpha ?? 1 })); page.append(g);
      }
    }
    return page;
  }
  function show(k) {
    at = Math.max(0, Math.min(D.slides.length - 1, k)); const z = Math.min(innerWidth / 1280, $("page").clientHeight / 720), s = sheet(D.slides[at]); s.style.transform = `scale(${z})`;
    $("paper").style.cssText = `width:${1280 * z}px;height:${720 * z}px`; $("paper").replaceChildren(s); $("notes").textContent = D.slides[at].notes; const asking = !$("drill").hidden; $("deck-n").textContent = asking ? "" : `${at + 1} of ${D.slides.length}`; $("prev").disabled = !asking && !at; $("next").disabled = !asking && at === D.slides.length - 1;
  }
  const step = k => $("drill").hidden ? show(at + k) : drill(ask + k);          // Back and Next move whatever is on screen: slides or questions
  $("next").onclick = () => step(1); $("prev").onclick = () => step(-1); $("deck-close").onclick = () => box.close();
  /* the boss's questions, one at a time */
  const sound = new Audio(), said = new Map(), label = t => $("drill-say").textContent = t;
  const wav = new Uint8Array(1644).fill(128); wav.set(Uint8Array.from(atob("UklGRmQGAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YUAGAAA="), c => c.charCodeAt(0)));          // a fifth of a second of silence
  const quiet = URL.createObjectURL(new Blob([wav], { type: "audio/wav" }));
  const hush = () => { turn++; sound.pause(); label("Read aloud"); };
  sound.onended = () => { if (sound.src !== quiet) label("Read aloud"); };
  const notes = on => { $("notes").hidden = !on; $("notes-on").setAttribute("aria-pressed", on); };
  function drill(k) { hush(); ask = (k + Q.length) % Q.length; $("drill").hidden = false; show(at); $("page").style.visibility = "hidden"; notes(false); $("drill-on").setAttribute("aria-pressed", true); $("drill-n").textContent = `Question ${ask + 1} of ${Q.length}`; $("drill-q").textContent = Q[ask][0]; $("drill-a").textContent = Q[ask][1]; $("drill-a").hidden = true; $("drill-go").textContent = "Show my answer"; if (![$("next"), $("prev")].includes(document.activeElement)) $("drill-go").focus(); }
  const rest = () => { hush(); $("drill").hidden = true; $("page").style.visibility = ""; $("drill-on").setAttribute("aria-pressed", false); show(at); };
  $("drill-on").onclick = () => $("drill").hidden ? drill(ask) : rest(); $("drill-end").onclick = () => { rest(); $("next").focus(); };
  $("drill-go").onclick = () => { if ($("drill-a").hidden) { hush(); $("drill-a").hidden = false; $("drill-go").textContent = "Next question"; } else drill(ask + 1); };
  $("drill-say").onclick = async () => {
    const busy = $("drill-say").textContent; hush(); if (busy === "Stop" || busy === "One moment") return;
    const mine = turn, part = $("drill-a").hidden ? 0 : 1, key = `${ask}.${part}`; label("One moment"); sound.src = quiet; sound.play().catch(() => {});          // played inside the tap, so an iPhone lets the voice start later
    try {
      if (!said.has(key)) { const made = said, blob = await speak(ask, part); made.set(key, URL.createObjectURL(blob)); }
      if (mine !== turn) return; sound.src = said.get(key); await sound.play(); if (mine === turn) label("Stop");
    } catch { if (mine === turn) label("Voice unavailable. Try again"); }
  };
  $("notes-on").onclick = () => { if ($("drill").hidden) return notes($("notes").hidden); rest(); notes(true); };          // the notes belong to a slide, so they bring the slides back
  $("print").onclick = () => { $("sheets").replaceChildren(...D.slides.map(sheet)); print(); };
  $("download").onclick = async e => { const b = e.target; b.disabled = true; try { const a = el("a"), blob = await file(); a.href = URL.createObjectURL(blob); a.download = D.file + ".pptx"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); } catch { b.textContent = "Couldn’t download. Try again"; } b.disabled = false; };
  box.addEventListener("keydown", e => { const k = { ArrowRight: 1, PageDown: 1, ArrowLeft: -1, PageUp: -1 }[e.key]; if (k) { e.preventDefault(); step(k); } });
  let from = null;          // swipe between slides
  $("page").addEventListener("touchstart", e => { const t = e.touches[0]; from = e.touches.length === 1 ? [t.clientX, t.clientY] : null; }, { passive: true });
  $("page").addEventListener("touchend", e => {
    if (!from) return; const t = e.changedTouches[0], x = t.clientX - from[0], y = t.clientY - from[1], was = at; from = null; if (Math.abs(x) < 45 || Math.abs(x) < 1.5 * Math.abs(y)) return;
    show(at - Math.sign(x)); if (at !== was && !matchMedia("(prefers-reduced-motion:reduce)").matches) $("paper").animate([{ opacity: 0, transform: `translateX(${Math.sign(x) * -3}rem)` }, {}], { duration: 260, easing: "cubic-bezier(.2,.7,.2,1)" });
  }, { passive: true });
  addEventListener("resize", () => { if (box.open) show(at); });
  return { open(d, get, questions = [], say) { D = d; file = get; Q = questions; ask = 0; speak = say; said.forEach(u => URL.revokeObjectURL(u)); said.clear(); $("drill-on").hidden = !Q.length; rest(); box.showModal(); show(0); Silk.visible(false); $("next").focus(); }, closed: f => box.addEventListener("close", () => { hush(); f(); }) };
})();
