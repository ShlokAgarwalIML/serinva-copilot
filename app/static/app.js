"use strict";
const $ = id => document.getElementById(id), calm = matchMedia("(prefers-reduced-motion:reduce)"), phone = () => innerWidth < 760;
/* Text always goes in as text, never as markup, so nothing typed or received can run. */
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids.filter(k => k != null && k !== false)); return n; };
const btn = (text, onclick, className = "") => el("button", { type: "button", textContent: text, onclick, className });
const cap = s => s[0].toUpperCase() + s.slice(1), many = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const TRY = ["Our new sunscreen for college students. We have ₹10,00,000", "A dating app, ₹10,00,000", "A new smartphone for working professionals, ₹2 crore"], MISS = ["A travel app, ₹3 lakh", 18037];
const SAMPLE = [["Skincare reels", "beauty", 45000, "82000, 61000, 140000, 75000, 90000"], ["Hostel life vlogs", "lifestyle", 60000, "210000, 95000, 160000, 120000, 340000"], ["Campus fashion", "fashion", 35000, "54000, 48000, 71000, 39000, 66000"], ["Comedy sketches", "comedy", 120000, "480000, 150000, 900000, 210000, 330000"], ["Study tips", "study", 30000, "38000, 52000, 29000, 44000, 61000"]];
const ROWS = 12;
let state = null, plan = null, base = null, real = null, asking = false, busy = false, past = [], line = 0, sealed = "", rulesFirst = null, subjects = [], mine = SAMPLE.map(r => [...r]), example = true, profit = "", tab = "creators", F = {};

async function call(body) {
  const r = await fetch("/api", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ week: +$("week").value, state, ...body }) }).catch(() => { throw new Error("I can’t reach the server. Your plan is unchanged. Try again in a moment."); });
  if (["pptx", "zip", "voice"].includes(body.do) && r.ok) return r.blob();
  const out = await r.json().catch(() => ({ error: "Something went wrong. Your plan is unchanged." })); if (!r.ok) throw new Error(out.error); return out;
}
async function run(work, fail) {
  if (busy) return; const at = document.activeElement; busy = true; Silk.pulse(); document.querySelectorAll(".go").forEach(b => b.disabled = true);
  try { await work(); } catch (e) { fail(e.message); }
  busy = false; document.querySelectorAll(".go").forEach(b => b.disabled = false);
  if (document.activeElement === document.body && at.isConnected) at.focus({ preventScroll: true });   // a disabled button loses the keyboard
}
const chip = c => typeof c === "string" ? btn(c, () => say(c)) : btn(c[0], c[1], c[2] || "");
// On a phone an answer floats above the dock. The result of a campaign takes the place of the facts instead, so nothing shows from behind it.
function answer(q, a, chips = [], moved = null, inline = false) {
  const n = $("answer"); n.hidden = false; n.classList.toggle("inline", inline); n.querySelector(".q").textContent = q; n.querySelector(".a").textContent = a; n.querySelector(".chips").replaceChildren(...chips.map(chip)); n.scrollTop = 0;
  n.querySelector(".moved").replaceChildren(...(moved ? moved.rows.filter(r => r.by).map(r => el("div", {}, el("small", {}, r.name), el("b", { className: r.name === "Spent" || r.name === "Creators" ? "" : r.up ? "up" : "down" }, r.by), el("small", {}, `was ${r.was}`))) : []));
  swap(inline || !phone());
}
const swap = away => { const moved = $("facts").hidden !== away; $("facts").hidden = away; if (moved && phone() && plan && $("rows").children.length) { measure(); if (F.w) setLine(line); } };
const hush = () => { $("answer").hidden = true; swap(false); };
const ideas = () => [plan.cut && `Cut to ${plan.cut}`, plan.others[0] && `Why not ${plan.others[0].id}?`, "What could go wrong?"].filter(Boolean);
const gaveUp = m => m && m.rows.some(r => r.by) && (m.rows[0].up ? "What changed" : "What you gave up");

/* ---------- which screen ---------- */
function show(which) {          // start, calm, work
  $("start").hidden = which !== "start"; $("calm").hidden = which !== "calm"; $("work").hidden = which !== "work"; $("dock").hidden = which === "start" || which === "calm" && !asking;
  const own = plan && plan.own; document.querySelector("[data-tab=auditor]").hidden = !!own; $("dock").className = own ? "one" : ""; $("rows").className = own ? "mine" : ""; for (const id of ["nav", "present", "kit-open"]) $(id).hidden = which !== "work" || own && id !== "nav"; $("act").hidden = which !== "work"; $("say").hidden = !!own; $("rules-open").hidden = !!own;
  if (which !== "work") poured = false; Silk.visible(true); Silk.scene(which === "work" ? 1 : 0, which === "calm" ? 1 : 0); if (which !== "work") scrollTo(0, 0); hush();
}
function leave() { plan = base = real = null; asking = false; show("start"); $("goal").focus({ preventScroll: true }); }
function quiet(goal, head, text, chips) { $("calm-goal").textContent = goal; $("calm-head").textContent = head; $("calm-text").textContent = text; $("calm-chips").replaceChildren(...chips.map(chip)); show("calm"); $("calm-head").focus({ preventScroll: true }); }

/* ---------- taking in a plan ---------- */
function take(out, q) {
  asking = !!out.question; $("text").placeholder = asking ? "Your answer" : "Ask or change anything";
  if (asking) { state = out.state; plan = null; quiet(q, out.question, "", out.chips); return $("text").focus(); }
  if (out.refused) { const r = out.refused; state = out.state; plan = null; return quiet(r.goal, r.left ? `Your ${r.left} stays with you` : "I would not spend on this", `${r.why} ${r.instead}`, [["Plan something else", leave], ["Test your own shortlist", () => details("own")]]); }
  const fresh = !plan, was = plan;
  if (out.trial) { base = plan; plan = out.trial; draw(was.floor); return answer(q, out.reply, [[`Keep ${out.with}`, () => { plan = base; base = null; say(`Keep ${out.with}`); }, "strong"], ["Go back", back]], out.moved); }
  if (out.moved) past.push({ state, plan });
  state = out.state; plan = out.plan; base = null;
  if (fresh || out.moved) { real = null; sealed = ""; if (fresh) show("work"); draw(fresh ? 0 : was.floor); }
  if (!fresh) answer(gaveUp(out.moved) || q, out.reply, out.moved ? [["Undo", undo], ...ideas().slice(1, 2)] : ideas(), out.moved);
}
function back() { if (!base) return hush(); const from = plan.floor; plan = base; base = null; hush(); draw(from); }
function undo() { const p = past.pop(); if (!p) return; const from = plan.floor; ({ state, plan } = p); base = real = null; sealed = ""; draw(from); answer("Undo", `Back to the plan that promises at least ${plan.words.floor} views.`, ideas()); }
function begin(text, then) {
  $("start-error").textContent = "";
  run(async () => {
    state = plan = base = real = null; past = []; let out = await call({ do: "start", text });
    if (rulesFirst && out.plan) out = { ...await call({ do: "rules", state: out.state, rules: { ...rulesFirst, ...Object.fromEntries(Object.entries(out.state.rules).filter(([, v]) => v && v.length !== 0)) } }), moved: null };
    take(out, text); if (plan) { scrollTo(0, 0); $("promise").querySelector("h2").focus({ preventScroll: true }); if (then) await then(); }
  }, m => { if (!plan) leave(); $("start-error").textContent = m; });
}
function say(text) {
  text = text.trim(); if (!text || busy) return; if (base) { plan = base; base = null; } $("text").value = ""; if ($("panel").open) $("panel").close(); if (scrollY > innerHeight * .5) scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" });
  run(async () => take(await call({ do: asking ? "answer" : "say", text }), text), m => plan ? answer(text, m) : (leave(), $("start-error").textContent = m));
}

/* ---------- drawing ---------- */
const span = () => { const f = plan.futures, n = f.length; return [Math.log(f[Math.floor(n * .004)]), Math.log(f[Math.ceil(n * .992) - 1])]; };
const height = v => { const [a, b] = span(); return Math.min(Math.max((Math.log(Math.max(v, 1)) - a) / (b - a || 1), 0), 1); }, value = h => { const [a, b] = span(); return Math.exp(a + h * (b - a)); };
const views = v => plan.cur !== "₹" ? v >= 1e6 ? `${Math.floor(v / 1e5) / 10} million` : v >= 1000 ? (Math.floor(v / 1000) * 1000).toLocaleString("en-GB") : String(Math.floor(v)) : v >= 1e7 ? `${Math.floor(v / 1e6) / 10} crore` : v >= 1e5 ? `${Math.floor(v / 1e4) / 10} lakh` : v >= 1000 ? (Math.floor(v / 1000) * 1000).toLocaleString("en-IN") : String(Math.floor(v));
const cash = v => plan.cur + Math.round(v / plan.rate).toLocaleString(plan.cur === "₹" ? "en-IN" : "en-GB");
function count(to, from, end) {
  const parts = t => { const [n, u] = t.split(" "); $("big").textContent = n; $("big").parentNode.style.setProperty("--k", n.length > 5 ? .74 : n.length > 4 ? .84 : 1); $("big-unit").textContent = (u ? u + " " : "") + "views"; };
  if (calm.matches || document.hidden) return parts(end); const t0 = performance.now(), id = count.id = {};
  (function f(now) { if (count.id !== id) return; const k = Math.min(1, Math.max(0, (now - t0) / 1300)); if (k < 1) { parts(views(from + (to - from) * (1 - (1 - k) ** 4))); requestAnimationFrame(f); } else parts(end); })(t0);
}
const shown = () => { const L = plan.lines; if (L.length <= ROWS) return L; const r = L.slice(ROWS - 1), sum = k => r.reduce((a, q) => a + q[k], 0); return [...L.slice(0, ROWS - 1), { more: r.length, share: sum("share"), pay: cash(sum("spend")) }]; };
function draw(from = 0) {
  const own = plan.own, n = plan.creators, L = shown(), back = plan.left / plan.budget;
  $("brief").textContent = own ? "Your own shortlist, stress-tested" : plan.goal; $("brief").title = $("brief").textContent; $("least").textContent = real ? real.floor_held ? "The promise held. They got" : "I was wrong. They got" : "At least";
  count(real ? real.total : plan.floor, from, real ? real.total_words : plan.words.floor);
  $("sum").replaceChildren(real ? `You were promised at least ${plan.words.floor}. Seal ${sealed}` : `Most likely ${plan.words.mid}. ${plan.words.spent} on ${many(n, "creator")}`, el("span", { className: "badge" }, own ? example ? "Example, made-up figures" : "Your quotes" : plan.quoted === n ? "Real quotes" : plan.quoted ? `${n - plan.quoted} of ${n} prices simulated` : "Simulated prices"));
  $("kept").textContent = plan.kept || (own ? "An estimate from the views you typed. Our tests were on YouTube, not Instagram." : plan.small && !real ? `Only ${many(n, "creator")}, so one weak video could sink it. Treat the promise with care.` : "");
  $("kept").className = plan.kept ? "" : "care"; facts();
  $("from").replaceChildren(el("b", {}, cash(plan.budget)), el("span", {}, "Your budget"));
  $("rows").replaceChildren(...L.map((q, i) => {
    const b = q.more ? el("button", { type: "button", className: "more", onclick: () => details("creators") }, el("b", {}, `+${q.more} more creators`), el("span", { className: "n" }, q.pay)) : el("button", { type: "button", onclick: () => person(q) }, el("b", {}, q.id), el("span", {}, own ? name(q.id) : cap(phone() ? q.main : q.topic)), el("span", { className: "n" }, q.pay));
    b.style.setProperty("--n", i); b.style.setProperty("--dye", dye(L.slice(0, i).reduce((a, x) => a + x.share, 0) + q.share / 2)); if (!q.more) b.setAttribute("aria-label", `${q.id}, ${q.topic}, ${q.pay}. Open details`); b.onmouseenter = b.onfocus = () => Silk.hover(i); b.onmouseleave = b.onblur = () => Silk.hover(-1); return b;
  }), ...(back > .05 ? [el("div", { className: "rest" }, el("b", {}, "Stays with you"), el("span", { className: "n" }, plan.left_words))] : []));
  measure(); Silk.plan(L.map(q => q.share), plan.futures.map(height), back > .05 ? Math.min(1, .25 + back) : 0); measure(); if (real) Silk.rewind(height(real.total)); setLine(height(plan.floor)); act(); report();
}
const dye = g => { const c = [[62, 88, 158], [120, 150, 214], [228, 212, 186], [222, 146, 92], [168, 88, 56]], x = Math.min(g, .999) * 4, i = Math.floor(x); return `rgb(${c[i].map((v, k) => Math.round(v + (c[i + 1][k] - v) * (x - i))).join(" ")})`; };          // the ribbon's own colour, for the tick beside a name on a phone
const name = id => (mine[+id.slice(1) - 1] || [id])[0] || id;
function facts() {
  const own = plan.own, a = plan.audit, card = (tag, props, small, big, ...rest) => el(tag, props, el("small", {}, small), big && el("b", {}, big), ...rest), i = el("i"); i.style.width = plan.split.share * 100 + "%";
  const first = card("div", {}, "Paid up front", plan.split.up, el("div", { className: "split", ariaHidden: "true" }, i, el("i")), el("small", {}, `${plan.split.later} is staged. It waits for a clear ad label (${plan.law}) and real views.`));
  if (own) return $("facts").replaceChildren(first, card("div", {}, "One to watch", name(plan.risky), el("small", {}, `${plan.risk}% of the risk sits with them.`)), card("div", {}, "Asking too much", plan.dear.length ? plan.dear.map(name).join(", ") : "Nobody", el("small", {}, plan.dear.length ? "At least twice the list’s usual price for a view." : "No one asks twice the list’s usual price for a view.")));
  const big = a.waits ? `${a.waits} on hold` : a.stopped.length ? `${a.stopped_words} refused` : plan.note ? "Credentials check" : "Nothing on hold";
  $("facts").replaceChildren(first, card("div", {}, "Trend Scout suggests", plan.scout ? cap(plan.scout) : "No topic", el("small", {}, plan.scout ? "In tests, no better than the topic that is always best." : "None of its topics suits this product.")),
    card("button", { type: "button", id: "f-audit", onclick: () => details("auditor") }, "Auditor", big, el("small", {}, plan.note || (a.waits ? `${many(a.waiting, "creator")} must prove their viewers’ age.${a.stopped.length ? ` ${a.stopped_words} refused.` : ""}` : a.stopped.length ? "These viewers were wrong for the product." : a.capped ? "" : "Every viewer group suits the product."), a.capped ? ` Unclear ages get ${a.cap} at most.` : "")));
}
function act() { $("act").replaceChildren(...(plan.own ? ["Edit list"] : real ? ["Plan another"] : state.approved ? ["See", el("span", { className: "long" }, " what happened"), el("span", { className: "short" }, " result")] : ["Approve", el("span", { className: "long" }, ` ${plan.words.spent}`)])); }

/* ---------- the odds ---------- */
function setLine(h) {
  line = Math.min(Math.max(h, 0), 1); const atFloor = Math.abs(line - height(plan.floor)) < .004; if (atFloor) line = height(plan.floor); $("line").value = line * 1000; Silk.target(real ? 0 : line - .001);
  const v = atFloor ? plan.floor : value(line), k = Math.round(100 * plan.futures.filter(f => f >= v).length / plan.futures.length); axis(v, k, atFloor); $("line").setAttribute("aria-valuetext", `${k} in 100 chances of ${views(v)} views`);
}
function axis(v, k, atFloor) {
  const { lo, hi, fut, vert } = F, out = [], at = h => lo + (hi - lo) * h, W = innerWidth, taken = [];
  const mark = (h, a, b, c = "") => { const n = el("div", { className: "axis-n " + c }, el("b", {}, a), b), need = vert ? c ? 132 : 118 : c ? 58 : 50, p = at(h); if (taken.some(([q, m]) => Math.abs(q - p) < (m + need) / 2 + 2)) return; taken.push([p, need]); if (vert) { n.style.top = fut + 14 + "px"; const x = Math.min(Math.max(p, need / 2), F.w - need / 2); n.style.cssText += `;left:${x}px;transform:translateX(-50%);text-align:center`; } else n.style.cssText = `left:${fut + 18}px;top:${Math.min(Math.max(p, 24), F.h - 20)}px`; out.push(n); };
  const rule = el("div", { className: "rule" }); rule.style.cssText = vert ? `left:${Math.min(lo, hi)}px;width:${Math.abs(hi - lo)}px;height:1px;top:${fut}px` : `left:${fut}px;top:${Math.min(lo, hi) - 8}px;height:${Math.abs(hi - lo) + 16}px`; out.push(rule);
  if (real) { mark(height(real.total), real.total_words, "What happened", "main"); mark(height(plan.floor), plan.words.floor, "Promised"); }
  else { const c = el("div", { className: "cut" }); c.style.cssText = vert ? `left:${at(line)}px;top:${fut - 150}px;height:150px` : `left:${fut - 190}px;width:190px;top:${at(line)}px`; out.push(c); mark(line, atFloor ? plan.words.floor : views(v), `${k} in 100 reach this`, "main"); }
  mark(height(plan.mid), plan.words.mid, "Most likely"); mark(height(plan.high), plan.words.high, "1 in 10 beat this"); $("axis").replaceChildren(...out);
}
function measure() {
  if (!plan || $("work").hidden) return; const small = phone(), flow = $("flow").getBoundingClientRect(), y = flow.top + scrollY, x = flow.left, rows = [...$("rows").children], mid = r => { const b = r.getBoundingClientRect(); return b.top + scrollY + b.height / 2; }, R = $("rows").getBoundingClientRect(), rest = rows.find(r => r.className === "rest"), L = rows.filter(r => r !== rest).map(mid);
  const gap = rows[0].getBoundingClientRect().height, W = innerWidth;
  if (small) {
    const A = $("axis").getBoundingClientRect(), top = A.top + scrollY, end = top + A.height - 92; F = { vert: 1, lo: 6, hi: flow.width - 6, fut: end - y, w: flow.width, h: flow.height };
    Silk.layout({ stage: $("stage").offsetHeight, vert: 1, lanes: L, gap, y0: y + $("from").offsetHeight + 8, cl: R.top + scrollY - 6, cr: top + 6, fut: end, lo: x + F.lo, hi: x + F.hi, gut: x, wide: 68, rest: rest ? mid(rest) : top }, true);
  } else {
    const h = flow.height, fut = Math.round(flow.width - 158); F = { vert: 0, lo: h - 14, hi: 14, fut, w: flow.width, h };
    Silk.layout({ stage: $("stage").offsetHeight, vert: 0, lanes: L, gap, beam: y + h * .52, thick: Math.min(h * .24, 130), cl: R.left, cr: R.right, fut: x + fut, lo: y + F.lo, hi: y + F.hi, rest: rest ? mid(rest) : y + h }, false);
  }
}
{ let drag = false; const near = e => plan && !real && !phone() && (r => e.clientX > r.left + $("rows").offsetLeft + $("rows").offsetWidth + 60 && e.clientY > r.top && e.clientY < r.bottom)($("flow").getBoundingClientRect()), move = e => setLine((F.lo - (e.clientY - $("flow").getBoundingClientRect().top)) / (F.lo - F.hi));
  $("flow").addEventListener("pointerdown", e => { if (near(e)) { drag = true; e.preventDefault(); move(e); } }); addEventListener("pointermove", e => { if (drag) move(e); else if (e.target.closest) $("flow").classList.toggle("can-drag", !!near(e)); }); addEventListener("pointerup", () => drag = false); }
function scrolled() { const on = !$("work").hidden; Silk.scroll(on ? scrollY : 0); if (!on) return; Silk.visible(scrollY < $("stage").offsetHeight && !$("deck").open); document.body.classList.toggle("solid", scrollY > $("stage").offsetHeight - 90); }

/* ---------- one creator ---------- */
function person(q) {
  const own = !!plan.own, got = real && real.lines.find(x => x.id === q.id), fact = (a, b) => el("div", {}, el("small", {}, b), el("div", { className: "n" }, a)), fair = el("div", { className: "n" }, "…"), note = el("small", {}, "What the same views cost across the rest of this plan.");
  $("creator-in").replaceChildren(...[el("h2", { tabIndex: -1, autofocus: true }, own ? name(q.id) : q.id), el("p", {}, `Videos about ${q.topic}${q.posts > 1 ? `. ${q.posts} posts at ${q.one} each` : ""}${q.india ? ". Often talks about India" : ""}`),
    el("div", { className: "facts" }, fact(q.pay, q.quoted ? "Their quote" : "Price, simulated"), fact(got ? got.real : q.mid, got ? "Views they really got" : "Likely views"), fact(q.floor, "9 times in 10, at least"), fact(`${q.risk}%`, "Share of the plan’s risk"), fact(q.first, "Paid up front"), fact(q.later, "Staged")),
    !own && el("div", { className: "walk" }, el("small", {}, "Fair price for one post"), fair, note), own && el("p", {}, `They ask ${q.times} times the middle price for a view on your list.`), el("p", { style: "margin-top:20px;color:var(--ivory)" }, q.hold.length ? "Nothing is paid until:" : `${q.later} is released when:`), el("ul", { className: "gates" }, ...q.gates.map(g => el("li", {}, g))),
    !own && !real && el("p", { style: "margin-top:20px" }, btn("Leave them out of the plan", () => { $("creator").close(); say(`Drop ${q.id}`); }, "link"))].filter(Boolean));
  $("creator").showModal(); if (!own) call({ do: "creator", id: q.id }).then(r => { fair.textContent = r.fair; note.textContent += r.most ? ` Walk away above ${r.most}: there the plan would drop them.` : " You asked for this creator. The planner would not choose them at this price."; }).catch(e => { fair.textContent = ""; note.textContent = e.message; });
}

/* ---------- the panel ---------- */
const TABS = ["creators", "auditor", "even", "own"];
function details(t) {
  if (base) back(); tab = t; $("panel-error").textContent = ""; const some = plan && !plan.own ? TABS : plan ? ["creators", "even", "own"] : ["own"]; if (!some.includes(t)) t = tab = some[0];
  $("panel-tabs").replaceChildren(...some.map(k => { const b = btn("", () => details(k)); b.append(...$("nav").querySelector(`[data-tab=${k}]`).cloneNode(true).childNodes); b.setAttribute("aria-pressed", k === t); return b; })); $("panel-in").replaceChildren(...({ creators, auditor, even, own: ownList }[t])().filter(Boolean)); if (!$("panel").open) $("panel").showModal(); $("panel-tabs").querySelector("[aria-pressed=true]").focus({ preventScroll: true }); $("panel").scrollTop = 0;
}
/* "82,000, 61,000", "82000,61000" and "82k 1.4 lakh" all read the same way. */
const many_ = t => { t = String(t).toLowerCase().replace(/([\d.])\s*(k|lakhs?|lacs?|m|million|crores?)\b/g, (_, d, u) => d + u[0] + " "); return (/[;\s]/.test(t.trim()) ? t.split(/,?[;\s]+/) : t.split(/,(?=\d{4})/)).map(x => (parseFloat(x.replace(/,/g, "")) || 0) * ({ k: 1e3, l: 1e5, m: 1e6, c: 1e7 }[x.replace(/,/g, "").slice(-1)] || 1)).filter(v => v > 0); };
const table = (heads, rows) => el("table", {}, el("thead", {}, el("tr", {}, ...heads.map(([t, c = ""]) => el("th", { className: c }, t)))), el("tbody", {}, ...rows.map(r => el("tr", {}, ...r.map(([v, c = ""]) => el("td", { className: c }, v))))));
function creators() {
  const own = plan.own, cell = q => { const n = el("input", { className: "cell r", inputMode: "numeric", value: Math.round(q.spend / q.posts / plan.rate).toLocaleString(plan.cur === "₹" ? "en-IN" : "en-GB"), disabled: own || !!real }); n.setAttribute("aria-label", `Price for ${q.id}`);
    n.onchange = () => { const v = +n.value.replace(/[^\d.]/g, ""), y = $("panel").scrollTop; run(async () => { take(await call({ do: "quote", id: q.id, amount: n.value.trim() ? v : null }), `Quote from ${q.id}`); $("panel-error").textContent = ""; details("creators"); $("panel").scrollTop = y; $("panel-in").querySelector(".told").textContent = $("answer").querySelector(".a").textContent; }, m => { $("panel-error").textContent = m; }); }; return n; };
  return [el("h3", {}, `${many(plan.creators, "creator")}, at least ${plan.words.floor} views`), el("p", { className: "told", role: "status" }, own ? "Prices come from your list. Change them under “Your own shortlist”." : "Got a real price? Type it over the simulated one. The plan and the promise rework themselves."),
    table([["Creator"], [`Price for one post (${plan.cur})`, "r"], ["Posts", "r wide"], ["Likely views", "r"], ["Risk", "r wide"], [""]], plan.lines.map(q => [[el("span", {}, el("b", {}, own ? name(q.id) : q.id), el("span", { className: "wide", style: "color:var(--soft);margin-left:.75rem" }, own ? "" : cap(q.topic)))], [cell(q), "r"], [String(q.posts), "r wide"], [q.mid, "r"], [`${q.risk}%`, "r wide"], [btn("Open", () => person(q), "link"), "r"]])),
    !own && el("p", { style: "margin-top:1.25rem" }, plan.where)];
}
function auditor() {
  const a = plan.audit, row = (h, s, t) => el("div", {}, el("dt", {}, h, el("small", {}, s)), el("dd", {}, t));
  return [el("h3", {}, "What the Auditor checked"), el("p", {}, `Rules used: ${plan.law}, from the currency of your budget. A checklist, not legal advice.`), el("dl", { className: "answers" },
    row("Waiting for proof", a.waits || "Nothing", a.waits ? `${many(a.waiting, "creator")} must send proof before any payment, such as their viewer-age report.` : "No creator in this plan needs extra proof before the first payment."),
    row("Refused", a.stopped.length ? a.stopped_words : "Nothing", a.stopped.length ? a.stopped.map(x => `${x.id} (${x.spend}): ${x.why}`).join(". ") + "." : "The Auditor found no reason to stop anyone the forecast wanted."),
    row("Limit on unclear viewers", `${a.cap} each`, a.capped ? `${many(a.capped, "creator")} in this plan, ${a.capped_words} in total, could not be placed by age. None may take more than 15% of the budget.` : "Nobody in this plan has unclear viewers. If someone did, they could take at most 15% of the budget.")),
    el("h3", {}, `What releases the staged ${plan.split.later}`), el("ul", { className: "gates" }, ...[...new Set(plan.lines.flatMap(q => q.gates.slice(q.hold.length)))].map(g => el("li", {}, g))), plan.legal && el("p", { className: "mode", style: "margin-top:1rem" }, "Advertising this product is restricted. Get a legal check before paying anyone.")];
}
function even() {
  const out = el("p", { className: "result", role: "status" }), sub = el("p", { style: "margin-top:.5rem" }), n = el("input", { inputMode: "decimal", value: profit, placeholder: plan.cur === "₹" ? "200" : "5", maxLength: 12 });
  const f = () => { profit = n.value; const p = +n.value.replace(/[^\d.]/g, ""); if (!(p > 0)) { out.textContent = ""; sub.textContent = "Type your profit on one sale, after all costs."; return; } const need = Math.ceil(plan.spent / plan.rate / p), part = 100 * need / plan.floor; out.textContent = `${need.toLocaleString(plan.cur === "₹" ? "en-IN" : "en-GB")} sales pay for this plan`; sub.textContent = part > 100 ? "That is more sales than the views I can promise, so this plan can’t pay for itself on these numbers." : `That is ${part < .01 ? "under 0.01" : +part.toPrecision(2)}% of the ${plan.words.floor} views I promise: one sale in every ${Math.floor(plan.floor / need).toLocaleString("en-IN")} views.`; };
  n.oninput = f; f(); return [el("h3", {}, "How many sales pay for this?"), el("p", {}, "This is arithmetic, not a forecast. I predict views, never sales."), el("label", { className: "field" }, `Your profit per sale (${plan.cur})`, n), out, sub];
}
const tagged = (names, row) => { [...row.children].forEach((c, i) => c.dataset.name = names[i]); return row; };
function ownList() {
  const cur = plan ? plan.cur : "₹", body = el("tbody"), cell = (r, i, c, props) => { const n = el("input", { className: "cell " + c, value: r[i] ?? "", ...props }); n.setAttribute("aria-label", props.title); n.oninput = () => { r[i] = n.value; example = false; mode(); }; return n; }, says = el("p", { className: "mode" }), mode = () => says.textContent = example ? "This list is an example with made-up figures. Type over it with yours." : "Names you type here stay in this browser.";
  const fill = () => body.replaceChildren(...mine.map((r, i) => { const s = el("select", { className: "cell", onchange: e => r[1] = e.target.value }, ...subjects.map(t => el("option", { value: t, textContent: cap(t), selected: t === r[1] }))); s.setAttribute("aria-label", "Subject"); return tagged(["Creator", "Subject", `Price (${cur})`, "Views on recent posts, with commas between", ""], el("tr", {}, el("td", {}, cell(r, 0, "", { title: "Creator", maxLength: 40 })), el("td", {}, s), el("td", {}, cell(r, 2, "r", { title: `Their price in ${cur}`, inputMode: "numeric" })), el("td", {}, cell(r, 3, "", { title: "Views on recent posts, separated by commas" })), el("td", {}, (b => (b.setAttribute("aria-label", `Remove ${r[0] || "row"}`), b))(btn("Remove", () => { mine.splice(i, 1); fill(); }, "link"))))); }));
  const cap_ = el("input", { inputMode: "numeric", placeholder: "Leave empty to pay everyone", id: "own-budget" }), num = t => +String(t).replace(/[^\d.]/g, ""); fill(); mode();
  return [el("h3", {}, "Test your own shortlist"), el("p", {}, "For an Indian Reels or YouTube shortlist you already have. Type each creator’s price and the views on their last few posts."), says,
    el("table", { className: "own" }, el("thead", {}, el("tr", {}, ...["Creator", "Subject", `Price (${cur})`, "Views on recent posts", ""].map(t => el("th", {}, t)))), body),
    el("p", { style: "margin-top:.875rem" }, btn("Add a creator", () => { if (mine.length < 60) mine.push(["", "lifestyle", "", ""]); fill(); body.lastChild.querySelector("input").focus(); }, "link")), el("label", { className: "field" }, `Budget (${cur}), if you can’t pay everyone`, cap_),
    el("div", { className: "end" }, el("button", { type: "button", className: "go", onclick: () => run(async () => {
      const rows = mine.map(r => ({ subject: r[1], quote: num(r[2]), views: many_(r[3]) })), out = await call({ do: "list", rows, cur, budget: num(cap_.value) || null, state: null }); const from = plan ? plan.floor : 0; $("panel").close(); state = null; past = []; real = base = null; plan = out.plan; show("work"); scrollTo(0, 0); draw(from);
    }, m => $("panel-error").textContent = m) }, "Test this list")),
    el("p", { style: "margin-top:1.75rem;color:var(--ivory)" }, "Your own shortlist, stress-tested"), el("p", {}, "It uses the views you typed, less 14% because sponsored posts got fewer in our data, and the swing we measured for each subject on YouTube. Our model was never trained on Instagram, so check each creator’s own report before you pay.")];
}

/* ---------- the report ---------- */
function report() {
  const S = [], sec = (h, ...k) => S.push(el("section", {}, el("h3", {}, h), ...k)), P = plan.curve || [];
  if (real) {
    const A = real.all, top = Math.max(...A.map(r => r.views)), bar = (n, v, w, c) => { const i = el("i"); i.style.width = 100 * v / top + "%"; return el("div", { className: c }, el("span", {}, n), i, el("span", { className: "r" }, w)); }, held = real.weeks.filter(w => w.held).length, times = A[0].views / A[1].views;
    const week = real.rivals.map(r => `${r.name.toLowerCase()} got ${r.words}`).join(" and "), weeks = many(real.weeks.length, "week");
    sec(times >= 1.05 ? `Over ${weeks}, ${times.toFixed(1)} times the views of picking the most followed` : times > .95 ? `Over ${weeks}, about the same views as picking the most followed` : `Over ${weeks}, picking the most followed did better`, el("p", {}, `The same brief and the same money in each week. All three ways choose from creators who suit the product.`), el("div", { className: "bars" }, ...A.map((r, i) => bar(r.name, r.views, r.words, i ? "" : "ours"))),
      el("p", { style: "margin-top:1.5rem" }, `In this week alone, your plan got ${real.total_words}, while ${week}. One week is mostly luck. Lean the staged money towards the creators who did best: ${[...real.lines].sort((x, y) => y.next - x.next).slice(0, 3).map(b => b.id).join(", ")}.`));
    sec(`The same brief in ${many(real.weeks.length, "week")}: ${held} held, ${real.weeks.length - held} missed`, el("div", { className: "weeks" }, ...real.weeks.map(w => el("div", { className: w.held ? "" : "missed" }, el("small", {}, w.name + (w.now ? ", this plan" : "")), el("b", {}, w.got), el("small", {}, `${w.held ? "Held" : "Missed"}. Promised ${w.floor}`)))), el("p", { style: "margin-top:1.5rem" }, "Across 560 test campaigns, about 1 promise in 12 was missed. ", btn("Show me a miss", miss, "link")));
  }
  if (P.length > 1) {
    const now = P.find(q => q.now), best = P.find(q => q.budget > now.budget), up = best && best.floor > now.floor * 1.01, W = 760, H = 320, x = b => 10 + 740 * (Math.log(b) - Math.log(P[0].budget)) / (Math.log(P.at(-1).budget) - Math.log(P[0].budget)), y = v => H - 40 - 250 * v / Math.max(...P.map(q => q.mid)), ns = (t, o, s) => { const n = document.createElementNS("http://www.w3.org/2000/svg", t); for (const k in o) n.setAttribute(k, o[k]); if (s) n.textContent = s; return n; }, g = ns("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Views promised at each budget: " + P.map(q => `${q.words}, at least ${views(q.floor)}`).join("; ") });
    g.append(ns("path", { d: "M" + P.map(q => `${x(q.budget)} ${y(q.mid)}`).join("L"), fill: "none", stroke: "#54607E", "stroke-width": 1.5 }), ns("path", { d: "M" + P.map(q => `${x(q.budget)} ${y(q.floor)}`).join("L"), fill: "none", stroke: "#F4F0E8", "stroke-width": 2.5 }), ns("text", { x: x(P.at(-1).budget), y: y(P.at(-1).mid) - 12, "text-anchor": "end" }, "Most likely"), ns("text", { x: x(P.at(-1).budget), y: y(P.at(-1).floor) - 12, "text-anchor": "end" }, "At least"));
    const num = el("div", { className: "n" }, plan.words.floor), sub = el("p", {}, `at the least for ${plan.budget_words}`);
    P.forEach((q, i) => { const c = ns("circle", { cx: x(q.budget), cy: y(q.floor), r: q.now ? 8 : 6, fill: q.now ? "#EBA06F" : "#F4F0E8", stroke: "transparent", "stroke-width": 22 }); c.onmouseenter = () => { num.textContent = q.now ? plan.words.floor : views(q.floor); sub.textContent = `at the least for ${q.words}`; }; c.onclick = () => { if (!q.now) say(`Set the budget to ${q.words}`); }; g.append(c); if (i % 2 === 0) g.append(ns("text", { x: x(q.budget), y: H - 6, "text-anchor": i ? i === P.length - 1 ? "end" : "middle" : "start" }, q.words)); });
    const want = el("input", { placeholder: plan.cur === "₹" ? "20 lakh views" : "2 million views", maxLength: 40, autocomplete: "off" }); want.setAttribute("aria-label", "Views you need");
    sec(up ? `${cash(best.budget - now.budget)} more lifts the promise by ${views(best.floor - now.floor)}` : "More money won’t buy a better promise", el("p", {}, up ? "Pick a point to try that budget, or type the views you need." : "Everyone suitable is already in, or at their limit. The rest is better kept."),
      el("div", { className: "curve" }, g, el("div", {}, num, sub, el("form", { className: "back", onsubmit: e => { e.preventDefault(); const t = want.value.trim(); if (t) say(/views/i.test(t) ? `I need ${t}` : `I need ${t} views`); } }, want, el("button", {}, "Find")))));
  }
  if (plan.problems) sec("What could go wrong, and what we do about it", el("dl", { className: "answers" }, ...plan.problems.map(p => el("div", {}, el("dt", {}, p.what, el("small", {}, p.size)), el("dd", {}, p.answer)))));
  S.push(el("div", { className: "end-links" }, btn("What’s real here", () => $("about").showModal()), btn("Start again", leave))); $("report").replaceChildren(...S); $("report").hidden = false;
}

/* ---------- buttons ---------- */
async function open(sure) {
  const out = await call({ do: "reveal" }); if (sure && out.seal !== sure) throw new Error("The plan no longer matches its seal, so I won’t score it."); sealed = out.seal; state = out.state; real = out.reveal; const from = plan.floor; scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" }); draw(from);
  answer(real.floor_held ? "The promise held" : "I missed this one", real.floor_held ? `Their real posts got ${real.total_words} views. I promised at least ${plan.words.floor}.` : `Their real posts got ${real.total_words} views, below the ${plan.words.floor} I promised. The staged ${plan.split.later} is there for weeks like this: it moves only after views are checked.`, [["Compare with simpler ways", () => scrollTo({ top: $("report").offsetTop + (phone() ? 32 : -60), behavior: calm.matches ? "auto" : "smooth" })], real.floor_held && ["Show me a miss", miss]].filter(Boolean), null, true);
}
const approve = async () => { const out = await call({ do: "approve" }); state = out.state; sealed = out.seal; act(); return out; };
/* on a phone: the promise as a picture, handed to the phone's own share menu */
function poster() {
  const W = 1080, H = 1350, c = el("canvas", { width: W, height: H }), g = c.getContext("2d"), serif = "'Libre Caslon Display',Georgia,serif", sans = "'Inter Tight',sans-serif";
  const text = (t, x, y, size, color, face = sans) => { g.font = `${size}px ${face}`; g.fillStyle = color; g.fillText(t, x, y, W - 160); };
  g.fillStyle = "#08090C"; g.fillRect(0, 0, W, H); g.globalCompositeOperation = "lighter"; g.lineWidth = 1.3;
  const F = plan.futures, lo = Math.min(...F), hi = Math.max(...F), T = 520; let c0 = 0, k = 0;
  plan.lines.forEach((q, i) => { const n = Math.max(3, Math.round(q.share * T)), lane = 690 + (i + .5) * 420 / plan.lines.length; g.strokeStyle = dye(c0 + q.share / 2); g.globalAlpha = .34;
    for (let j = 0; j < n; j++, k++) { const y0 = 900 + (c0 + q.share * j / n - .5) * 90, y1 = lane + (j / n - .5) * q.share * 330, y2 = 1110 - 420 * height(F[k * 7919 % F.length]); g.beginPath(); g.moveTo(-10, y0); g.bezierCurveTo(200, y0, 260, y1, 480, y1); g.bezierCurveTo(740, y1, 780, y2, W + 10, y2); g.stroke(); } c0 += q.share; });
  g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
  text("Serinva", 80, 130, 46, "#F4F0E8", serif); text("At least", 80, 290, 64, "#F4F0E8", serif);
  const [n, ...unit] = plan.words.floor.split(" "); text(n, 72, 500, 230, "#F4F0E8", serif); const w = g.measureText(n).width; text([...unit, "views"].join(" "), 100 + w, 500, 64, "#F4F0E8", serif);
  text(`${plan.words.spent} on ${many(plan.creators, "creator")}. Most likely ${plan.words.mid}.`, 80, 580, 38, "#DAD6D3");
  text(`Approved. Seal ${sealed}`, 80, 1220, 34, "#F4F0E8"); text("Simulated prices. A forecast of views, not sales.", 80, 1272, 30, "#A8A6A8");
  return c;
}
async function share() {
  const c = poster(), blob = await new Promise(f => c.toBlob(f, "image/png")), file = new File([blob], "serinva-promise.png", { type: "image/png" });
  if (navigator.canShare && navigator.canShare({ files: [file] })) return navigator.share({ files: [file] }).catch(e => { if (e.name !== "AbortError") save(); });
  save(); function save() { const a = el("a", { href: URL.createObjectURL(blob), download: file.name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }
}
/* on a phone: the still silk pours down once, when a new plan first comes into view */
let poured = false;
new IntersectionObserver(([e]) => { if (!e.isIntersecting || poured || !phone() || calm.matches) return; poured = true; const y = $("flow").offsetTop + $("stage").offsetTop, h = $("silk").clientHeight; $("silk").animate([{ clipPath: `inset(0 0 ${Math.max(0, h - y)}px 0)` }, { clipPath: "inset(0)" }], { duration: 1500, easing: "cubic-bezier(.4,0,.2,1)" }); }).observe($("rows"));
const miss = () => { $("week").value = MISS[1]; begin(MISS[0], async () => { await approve(); await open(sealed); }); };
$("act").onclick = () => { if (plan.own) return details("own"); if (base) back(); run(async () => {
  if (real) return leave();
  if (!state.approved) { const out = await approve(); return answer("Approved", `${out.reply} The promise is sealed as ${out.seal}. If anyone changes the plan, the seal changes too.`, [["See what happened", () => $("act").click(), "strong"], phone() && ["Share the promise", share], ["Open the team pack", kit], ["Present it", present]].filter(Boolean)); }
  await open(sealed);
}, m => answer("That didn’t work", m)); };
const present = () => { if (base) back(); run(async () => { const [d, k] = await Promise.all([call({ do: "deck" }), call({ do: "pack" })]); Deck.open(d, () => call({ do: "pptx" }), k.questions, (n, part) => call({ do: "voice", n, part })); }, m => answer("Present", m)); };
$("present").onclick = present; Deck.closed(() => { Silk.visible(true); scrolled(); });

/* ---------- the team pack ---------- */
const kit = () => { if (base) back(); run(async () => {
  const d = await call({ do: "pack" }), tabs = { "Messages to creators": () => one(d.creators[0]), "Email to your boss": () => sheetOf(d.boss), Checklist: () => $("kit-in").replaceChildren(el("ol", {}, ...d.steps.map(t => el("li", {}, t)))) };
  const sheetOf = (t, ...top) => { const b = btn("Copy", async () => { try { await navigator.clipboard.writeText(t); b.textContent = "Copied"; } catch { b.textContent = "Select the text to copy it"; } setTimeout(() => b.textContent = "Copy", 1800); }, "link"); $("kit-in").replaceChildren(...top, el("div", { className: "letter" }, b, el("pre", { tabIndex: 0 }, t))); };
  const one = c => sheetOf(c.text, d.creators.length > ROWS ? el("select", { className: "cell", style: "margin-top:1rem", ariaLabel: "Creator", onchange: e => one(d.creators[e.target.selectedIndex]) }, ...d.creators.map(x => el("option", { textContent: x.id, selected: x === c }))) : el("div", { className: "tabs small" }, ...d.creators.map(x => { const b = btn(x.id, () => one(x)); b.setAttribute("aria-pressed", x === c); return b; })), el("p", { className: "private" }, `Only you see this: open at ${c.offer}. The plan drops them above ${c.most}.`));
  const pick = k => { [...$("kit-tabs").children].forEach(b => b.setAttribute("aria-pressed", b.textContent === k)); tabs[k](); };
  $("kit-tabs").replaceChildren(...Object.keys(tabs).map(k => btn(k, () => pick(k)))); pick("Messages to creators"); $("kit-error").textContent = ""; $("kit").showModal();
}, m => answer("Team pack", m)); };
$("kit-open").onclick = kit;
$("kit-get").onclick = () => run(async () => { const b = await call({ do: "zip" }), a = el("a", { href: URL.createObjectURL(b), download: "Team pack.zip" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); }, m => $("kit-error").textContent = m);
$("ask").onsubmit = e => { e.preventDefault(); begin($("goal").value.trim()); }; $("say").onsubmit = e => { e.preventDefault(); say($("text").value); };
$("home").onclick = leave; $("answer-close").onclick = () => base ? back() : hush(); $("line").oninput = e => { if (!real) setLine(e.target.value / 1000); };
document.querySelectorAll("nav button").forEach(b => b.onclick = () => details(b.dataset.tab));
$("rules-open").onclick = () => { const f = $("rules-form"), r = (state && state.rules) || rulesFirst || {}; f.client.value = r.client || ""; for (const k of ["share", "reserve"]) { const all = [...f.elements[k]], hit = all.find(x => +x.value === (r[k] || 0)); all.forEach(x => x.checked = false); if (hit) hit.checked = true; } f.steady.checked = !!r.steady; f.proof.checked = !!r.proof; $("avoid").querySelectorAll("input").forEach(x => x.checked = (r.avoid || []).includes(x.value)); f.querySelector(".error").textContent = ""; $("rules").showModal(); };
$("rules-form").onsubmit = e => {
  if (e.submitter && e.submitter.value === "close") return; e.preventDefault(); const f = e.target, old = (state && state.rules) || {}, pick = k => { const x = [...f.elements[k]].find(x => x.checked); return x ? +x.value || null : old[k]; };
  const rules = { client: f.client.value, share: pick("share"), reserve: pick("reserve") || 0, steady: f.steady.checked, proof: f.proof.checked, avoid: [...$("avoid").querySelectorAll(":checked")].map(x => x.value) };
  if (!plan) { rulesFirst = rules; return $("rules").close(); }
  if (base) back(); if (rulesFirst) rulesFirst = rules;
  run(async () => { take(await call({ do: "rules", rules }), "Client rules"); $("rules").close(); }, m => f.querySelector(".error").textContent = m);
};
$("week").onchange = () => { if (plan && !plan.own) { const t = state.goal; $("rules").close(); begin(t); } };
if (phone()) $("goal").placeholder = "Product and budget";
$("try").append(...TRY.map(t => btn(t, () => { $("goal").value = t; begin(t); })), btn("Or test your own shortlist", () => details("own"), "link"));
addEventListener("scroll", scrolled, { passive: true }); { let t, w = innerWidth; addEventListener("resize", () => { if (Silk.lite.matches && innerWidth === w) return; w = innerWidth; clearTimeout(t); t = setTimeout(() => { if (plan) { measure(); setLine(line); } scrolled(); }, 60); }); } document.fonts.ready.then(() => { if (plan) { measure(); setLine(line); } });
call({ do: "weeks", week: 0 }).then(o => { subjects = o.subjects; $("week").append(...o.weeks.map(w => el("option", { value: w.day, textContent: w.name }))); $("week").value = o.first; $("avoid").append(...["gaming", "tech", "beauty", "lifestyle", "fashion", "food", "comedy", "music", "photo", "fitness"].map(t => el("label", {}, el("input", { type: "checkbox", value: t }), cap(t)))); }).catch(e => { $("start-error").textContent = e.message; });
