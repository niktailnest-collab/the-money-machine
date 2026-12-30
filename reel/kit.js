/* The stage: builds each shot of FILM, moves it to any moment, and says which sounds belong to it.
   Nothing here depends on the clock: frame(t) always draws the same picture for the same t. */
gsap.ticker.sleep && gsap.ticker.sleep(); gsap.config({ nullTargetWarn: false });
const R = window.R = { scenes: {}, errors: [] };
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, p) => a + (b - a) * p;
const ease = { out: p => 1 - Math.pow(1 - p, 3), out5: p => 1 - Math.pow(1 - p, 5), in: p => p * p * p, io: p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2, back: p => 1 + 2.2 * Math.pow(p - 1, 3) + 1.2 * Math.pow(p - 1, 2) };
const rnd = seed => { let s = (seed * 2654435761) >>> 0 || 1; return () => ((s = Math.imul(s ^ (s >>> 15), 1 | s) + 0x6D2B79F5 | 0), (((s ^ (s >>> 14)) >>> 0) / 4294967296)); };
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/'/g, "’").replace(/\.\.\./g, "…");
function el(p, css = {}, html, cls, tag = "div") {
  const e = document.createElement(tag); if (cls) e.className = cls;
  for (const k in css) { const v = css[k]; e.style[k] = typeof v === "number" && !/opacity|zIndex|fontWeight|lineHeight|flex|zoom/i.test(k) ? v + "px" : v; }
  if (html != null) e.innerHTML = html; if (p) p.appendChild(e); return e;
}
function svg(p, w, h, css = {}) { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", `0 0 ${w} ${h}`); s.setAttribute("width", w); s.setAttribute("height", h); Object.assign(s.style, { position: "absolute", overflow: "visible", ...css }); p.appendChild(s); return s; }
function sv(p, tag, at = {}) { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in at) e.setAttribute(k, at[k]); p.appendChild(e); return e; }
/* text no bigger than px and no wider than its box: the type never spills, whatever a writer puts in */
/* the film's colour, light enough to be read on any picture */
function bright(hex) { const m = String(hex).replace("#", ""), h = m.length === 3 ? [...m].map(x => x + x).join("") : m, c = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); let k = 0; const l = q => .2126 * q[0] + .7152 * q[1] + .0722 * q[2]; let q = c; while (l(q) < 168 && k < 1) { k += .06; q = c.map(x => x + (255 - x) * k); } return `rgb(${q.map(Math.round).join(",")})`; }
function fit(e, maxW, px, min = 30, maxH = 1e9) { // (measured on the words themselves, not on the box around them)
  const r = document.createRange(); r.selectNodeContents(e); e.style.fontSize = px + "px"; let n = 0; const over = () => { const b = r.getBoundingClientRect(); return b.width > maxW + 1 || b.height > maxH + 1 || (e.scrollWidth > e.clientWidth + 2 && e.style.whiteSpace !== "nowrap"); };
  while (px > min && over() && n++ < 120) { px *= .97; e.style.fontSize = px + "px"; } return px; }
/* the places where things are going to appear: drawn at once, so the eye knows what is coming and nothing ever looks empty */
function ghost(cx, p, x, y, w, h, r = 24) { const g = svg(p, w, h, { left: x + "px", top: y + "px" }), q = sv(g, "rect", { x: 2, y: 2, width: Math.max(4, w - 4), height: Math.max(4, h - 4), rx: Math.min(r, h / 2), fill: "none", stroke: cx.C.dim, "stroke-width": 3, "stroke-dasharray": "10 12", opacity: 0 }); cx.tl.to(q, { attr: { opacity: .55 }, duration: .3 }, .05); return g; }
/* the film's own mark around the thing that matters: chosen once per film (world.motif) */
function deco(cx, x, y, w, h, t) {
  const { set, tl, C } = cx, m = cx.world.motif || "none"; if (m === "none") return; const g = svg(set, cx.W, cx.H, { left: 0, top: 0 }), col = C.flood ? C.ink : C.acc;
  if (m === "handles") { const b = sv(g, "rect", { x, y, width: w, height: h, fill: "none", stroke: col, "stroke-width": 4, pathLength: 1, "stroke-dasharray": "1 1" }); tl.fromTo(b, { attr: { "stroke-dashoffset": 1 } }, { attr: { "stroke-dashoffset": 0 }, duration: .55, ease: "power2.inOut" }, t); [[x, y], [x + w, y], [x, y + h], [x + w, y + h], [x + w / 2, y], [x + w / 2, y + h]].forEach(([a, c], i) => { const q = sv(g, "rect", { x: a - 10, y: c - 10, width: 20, height: 20, fill: C.flood ? C.bg : "#fff", stroke: col, "stroke-width": 4 }); tl.fromTo(q, { opacity: 0 }, { opacity: 1, duration: .08 }, t + .1 + i * .07); }); }
  else if (m === "crop") [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]].forEach(([a, c, p, q], i) => { const l = sv(g, "path", { d: `M${a + p * 60} ${c}H${a}V${c + q * 60}`, fill: "none", stroke: col, "stroke-width": 7 }); tl.fromTo(l, { opacity: 0, x: -p * 30, y: -q * 30 }, { opacity: 1, x: 0, y: 0, duration: .35, ease: "power3.out" }, t + i * .05); });
  else if (m === "marker") { const l = sv(g, "path", { d: `M${x} ${y + h + 6}C${x + w * .3} ${y + h - 10} ${x + w * .6} ${y + h + 20} ${x + w} ${y + h}`, fill: "none", stroke: col, "stroke-width": 14, "stroke-linecap": "round", pathLength: 1, "stroke-dasharray": "1 1.2" }); tl.fromTo(l, { attr: { "stroke-dashoffset": 1.1 } }, { attr: { "stroke-dashoffset": 0 }, duration: .5, ease: "power2.inOut" }, t); }
  else if (m === "scan") { const l = sv(g, "rect", { x: x - 20, y, width: w + 40, height: 6, fill: col }); tl.fromTo(l, { y: 0, opacity: 1 }, { y: h, duration: .7, ease: "power2.inOut" }, t).to(l, { opacity: 0, duration: .2 }, t + .7); }
  else if (m === "slab") { const l = el(set, { left: x - 34, top: y, width: 14, height: h, background: col, transformOrigin: "50% 0" }); tl.fromTo(l, { scaleY: 0 }, { scaleY: 1, duration: .4, ease: "power3.inOut" }, t); }
}
const norm = w => String(w).toLowerCase().replace(/[^a-z0-9$%]/g, "");
function fmt(v, a) { const d = a.dec ?? 0; return (a.pre ?? "") + Number(v.toFixed(d)).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) + (a.post ?? ""); }

let F, W, H, TALL, U, film, grain, srcEl, capEl;
const built = new Map();
R.load = async (data) => {
  F = data; [W, H] = F.size; TALL = H > W; U = TALL ? 1 : W / 1920;
  film = document.getElementById("film"); film.innerHTML = ""; built.clear();
  Object.assign(film.style, { width: W + "px", height: H + "px" }); document.body.style.width = W + "px"; document.body.style.height = H + "px";
  const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d"), im = g.createImageData(256, 256), r = rnd(7);
  for (let i = 0; i < im.data.length; i += 4) { const v = 128 + (r() + r() + r() - 1.5) * 120; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; } g.putImageData(im, 0, 0);
  grain = el(film, { backgroundImage: `url(${c.toDataURL()})` }); grain.id = "grain"; el(film).id = "vig";
  srcEl = el(film); srcEl.id = "src"; capEl = el(film); capEl.id = "cap";
  await Promise.all(["600 40px Mona", "800 40px Mona", "500 40px Mono"].map(f => document.fonts.load(f))); await document.fonts.ready;
  F.shots.forEach((s, i) => { s.i = i; s.dur = s.t1 - s.t0; }); return F.shots.length;
};
function vars(root, s) {
  const w = F.world, dark = s.mode === "dark", flood = s.mode === "accent" || s.mode === "alt", fc = s.mode === "alt" ? w.accent2 : w.accent, p = flood ? { ...w.dark, bg: fc, bg2: fc, ink: w.onAccent || "#ffffff", dim: w.onAccent || "#ffffff", line: "rgba(255,255,255,.3)", card: "rgba(255,255,255,.16)" } : dark ? w.dark : w.light;
  const v = { on: flood ? fc : "#ffffff", bg: p.bg, bg2: p.bg2, ink: p.ink, dim: p.dim, line: p.line, card: p.card, acc: flood ? p.ink : w.accent, acc2: w.accent2, bad: w.bad || "#e5484d", good: w.good || "#2f9e62", sh: dark ? .55 : .22, r: (w.radius ?? 22) + "px" };
  for (const k in v) root.style.setProperty("--" + k, v[k]); return { ...v, dark: dark || flood, flood };
}
function build(i) {
  if (built.has(i)) return built.get(i);
  const s = F.shots[i], root = el(null, {}, null, "shot"), C = vars(root, s); film.insertBefore(root, grain);
  const w = F.world, lx = [30, 72, 50, 22, 80][i % 5], tex = { dots: `radial-gradient(${C.line} 3px,transparent 3.6px)`, grid: `linear-gradient(${C.line} 1.5px,transparent 1.5px),linear-gradient(90deg,${C.line} 1.5px,transparent 1.5px)`, lines: `linear-gradient(${C.line} 1.5px,transparent 1.5px)`, none: "none" }[w.texture || "none"];
  el(root, { background: `radial-gradient(90% 90% at ${lx}% 12%,${C.bg2} 0%,${C.bg} 75%)` }, null, "lit");
  if (tex !== "none" && !s.plain && !s.back) el(root, { backgroundImage: tex, backgroundSize: w.texture === "dots" ? "48px 48px" : "96px 96px", backgroundPosition: "center", maskImage: "radial-gradient(75% 75% at 50% 50%,#000 20%,transparent 100%)", webkitMaskImage: "radial-gradient(75% 75% at 50% 50%,#000 20%,transparent 100%)", opacity: 1 }, null, "tex");
  { // soft lights far behind the scene: depth, and something that always moves a little
    const r = rnd(i * 31 + 5), L = [...Array(3)].map((_, k) => { const d = W * (.42 + r() * .3), c = [C.acc2, C.flood ? C.ink : w.accent, C.flood ? C.ink : w.accent2][k], e = el(root, { position: "absolute", width: d, height: d, left: r() * W - d / 2, top: r() * H - d / 2, background: `radial-gradient(circle,${c.startsWith("#") ? c : "#888888"}${C.flood ? "2e" : C.dark ? "3d" : "2b"} 0%,${c.startsWith("#") ? c : "#888888"}00 68%)` }, null, "far"); return [e, (r() - .5) * 90, (r() - .5) * 60]; }); root._far = t => L.forEach(([e, x, y]) => { e.style.transform = `translate(${(x * t / 4).toFixed(1)}px,${(y * t / 4).toFixed(1)}px)`; });
  }
  const set = el(root, {}, null, "set"), tl = gsap.timeline({ paused: true }), live = [], cues = [], wait = [];
  const ws = (s.words || []).map(([a, b]) => [norm(a), b - s.t0]);
  const cx = {
    s, set, root, tl, W, H, TALL, U, C, world: w, dur: s.dur, words: ws, live: f => live.push(f), wait: p => wait.push(p), seed: rnd(i * 97 + 13),
    /* a moment inside the shot: a number of seconds, or a word the narrator says ("nothing#2" = the second time) */
    at(q, d = .25) {
      if (q == null) return Math.min(d, s.dur - .1); if (typeof q === "number") return clamp(q, 0, s.dur - .1);
      let [k, n] = String(q).split("#"); n = +(n || 1); const parts = k.split(/\s+/).map(norm).filter(Boolean);
      for (let j = 0; j < ws.length; j++) if (parts.every((x, m) => ws[j + m] && ws[j + m][0] === x) && --n === 0) return clamp(ws[j][1] - .06, 0, Math.max(0, s.dur - .25));
      const near = ws.find(x => parts.length && x[0].startsWith(parts[0].slice(0, 5)) && parts[0].length > 3); if (near) return clamp(near[1] - .06, 0, s.dur - .25);
      return Math.min(d, s.dur - .1);
    },
    /* n moments, one per thing that appears: each at its own word if it has one, else spread over the shot; never out of order */
    beats(list, a = .2, b = .72) { const n = list.length; let last = 0; return list.map((x, k) => { const d = a + (s.dur * b - a) * (n > 1 ? k / (n - 1) : 0), t = cx.at(x && x.at, d); last = Math.max(last + (k ? .12 : 0), t); return Math.min(last, s.dur - .2); }); },
    sfx(name, t, db = 0, x = 0) { cues.push({ name, t: s.t0 + Math.max(0, t), db, x }); }
  };
  if (s.back) { // before a painted picture of this film, dark and out of focus (reel/film.py: behind)
    const im = new Image(); im.className = "back"; im.src = s.back; Object.assign(im.style, { position: "absolute", left: "-6%", top: "-6%", width: "112%", height: "112%", objectFit: "cover" }); root.insertBefore(im, set); wait.push(im.decode().catch(() => {})); live.push(t => { im.style.transform = `scale(${(1 + .035 * t / 4).toFixed(4)})`; });
  }
  try { (R.scenes[s.do] || R.scenes.say)(cx, s.a || {}); } catch (e) { R.errors.push(`shot ${i} (${s.do}): ${e.message}`); set.innerHTML = ""; R.scenes.say(cx, { text: (s.a && (s.a.text || s.a.label)) || s.fallback || "" }); }
  if (!["say", "number", "quote", "clip", "page", "title", "press"].includes(s.do)) tl.fromTo(set, { scale: 1 }, { scale: 1.035, duration: s.dur + 1, ease: "none" }, 0); // the camera never quite stands still
  tl.to({}, { duration: .01 }, s.dur + 1); const o = { root, tl, live, cues, wait }; built.set(i, o); return o;
}
R.build = build;
const T_LEN = { cut: 0, push: .46, up: .5, zoom: .46, rise: .6, iris: .55, wipe: .5, fade: .7 };
function trans(kind, p, out, inn, s) { // p 0..1 across the change
  const e = ease.io(p), b = Math.sin(Math.PI * p), O = out && out.style, I = inn.style;
  if (kind === "push" || kind === "up") { const x = kind === "push"; if (O) { O.transform = x ? `translateX(${-e * W}px)` : `translateY(${-e * H}px)`; out.lastChild.style.filter = b > .05 ? `blur(${(b * 9).toFixed(1)}px)` : ""; } I.transform = x ? `translateX(${(1 - e) * W}px)` : `translateY(${(1 - e) * H}px)`; inn.lastChild.style.filter = b > .05 ? `blur(${(b * 9).toFixed(1)}px)` : ""; }
  else if (kind === "zoom") { if (O) { O.transform = `scale(${1 + e * 1.1})`; O.opacity = 1 - clamp(p * 2.2 - .7); O.filter = `blur(${(ease.in(p) * 22).toFixed(1)}px)`; O.zIndex = 3; } I.transform = `scale(${mix(.72, 1, ease.out(p))})`; }
  else if (kind === "rise") { if (O) { O.transform = `scale(${1 - .07 * e})`; O.filter = `brightness(${1 - .5 * e})`; } I.transform = `translateY(${(1 - e) * H}px)`; I.borderRadius = `${(1 - e) * 60}px ${(1 - e) * 60}px 0 0`; }
  else if (kind === "iris") { const [x, y] = s.from || [50, 50]; I.clipPath = `circle(${(ease.io(p) * 118).toFixed(2)}% at ${x}% ${y}%)`; }
  else if (kind === "wipe") { I.clipPath = `inset(0 0 0 ${(100 - e * 100).toFixed(2)}%)`; if (O) O.transform = `translateX(${-e * W * .12}px)`; }
  else if (kind === "fade") I.opacity = e;
}
const NO = { transform: "", opacity: "", filter: "", clipPath: "", borderRadius: "", zIndex: "" };
R.frame = async (n) => {
  const t = (n + .5) / F.fps, on = [];
  for (let i = 0; i < F.shots.length; i++) {
    const s = F.shots[i], nx = F.shots[i + 1], a = s.t0 - (i ? T_LEN[s.enter || "cut"] / 2 : 0), b = s.t1 + (nx ? T_LEN[nx.enter || "cut"] / 2 : 1);
    if (t >= a && t < b) on.push(i); else if (built.has(i) && (t > b + .5 || t < a - 1)) { built.get(i).root.remove(); built.delete(i); }
  }
  const wait = [];
  for (const i of on) {
    const o = build(i), s = F.shots[i], k = clamp(t - s.t0, 0, s.dur + .6); Object.assign(o.root.style, NO); o.root.style.zIndex = 2; o.root.lastChild.style.filter = "";
    o.tl.seek(k, false); o.root._far(k); for (const f of o.live) try { wait.push(f(k)); } catch (e) { const m = `shot ${i} ${s.do}: ${String(e && e.message || e).slice(0, 160)}`; if (!R.errors.includes(m)) R.errors.push(m); } wait.push(...o.wait);  // (one picture that can't be drawn is replaced by a plainer one; it never stops a film: 29 Dec 2026)
  }
  if (on.length > 1) { const [i, j] = on, s = F.shots[j], d = T_LEN[s.enter || "cut"]; trans(s.enter, clamp((t - s.t0 + d / 2) / d), built.get(i).root, built.get(j).root, s); }
  grain.style.transform = `translate(${(n * 73) % 128}px,${(n * 41) % 128}px)`;
  // where the fact comes from: one quiet strip, same place in every film
  const cur = F.shots.find(s => t >= s.t0 && t < s.t1), note = (F.notes || []).find(x => t >= x.t0 && t < x.t1);
  if (note) { const u = ease.out(clamp((t - note.t0) / .3)) * (1 - clamp((t - note.t1 + .2) / .2)); const dk = cur && cur.mode !== "light"; Object.assign(srcEl.style, { display: "", left: note.right ? "" : (TALL ? 60 : 64) + "px", right: note.right ? "64px" : "", bottom: (TALL ? 330 : 50) + "px", fontSize: (TALL ? 27 : 25) + "px", opacity: u * .96, background: dk ? "rgba(18,17,16,.72)" : "rgba(255,255,255,.82)", color: dk ? "rgba(255,255,255,.86)" : "rgba(20,18,16,.78)", transform: `translateY(${(1 - u) * 10}px)` }); if (srcEl.textContent !== note.s) srcEl.textContent = note.s; } else srcEl.style.display = "none";
  const c = (F.captions || []).find(x => t >= x.t0 && t < x.t1);
  if (c && c.big) { const u = ease.out(clamp((t - c.t0) / .11)), ws = c.s.split(" "); if (capEl.dataset.k !== "B" + c.t0) { capEl.dataset.k = "B" + c.t0; capEl.innerHTML = ws.map(x => `<span>${esc(x.toUpperCase())}</span>`).join(" "); Object.assign(capEl.style, { left: "60px", right: "60px", bottom: "520px", whiteSpace: "normal", lineHeight: "1.02", letterSpacing: "-.02em", webkitTextStroke: "16px #0a0a0a", paintOrder: "stroke fill", textShadow: "0 10px 34px rgba(0,0,0,.55)" }); fit(capEl, W - 120, 138, 74, 300); } Object.assign(capEl.style, { display: "", opacity: 1, color: "#fff", transform: `scale(${mix(.86, 1, u)})` }); let now = 0; (c.at || []).forEach((x, k) => { if (t >= x) now = k; }); [...capEl.children].forEach((e, k) => e.style.color = k === now && ws.length > 1 || ws.length === 1 && /\d/.test(c.s) ? bright(F.world.accent) : "#fff"); }
  else if (c) { const u = ease.out(clamp((t - c.t0) / .12)), dk = cur && cur.mode !== "light"; if (capEl.dataset.k !== c.s) { capEl.dataset.k = c.s; capEl.innerHTML = c.s.split(" ").map(x => `<span>${esc(x)}</span>`).join(" "); Object.assign(capEl.style, { left: "70px", right: "70px", bottom: "430px" }); fit(capEl, W - 140, 88, 50); } Object.assign(capEl.style, { display: "", opacity: u, color: dk ? "#fff" : "#141210", textShadow: dk ? "0 4px 26px rgba(0,0,0,.75)" : "0 0 26px rgba(255,255,255,.95)", transform: `scale(${mix(.94, 1, u)})` }); [...capEl.children].forEach((e, k) => e.style.color = c.hit && c.hit.includes(k) ? F.world.accent : ""); } else capEl.style.display = "none";
  await Promise.all(wait); return R.errors.length;
};
R.cues = () => { const out = []; F.shots.forEach((s, i) => { const had = built.has(i), o = build(i); out.push(...o.cues); const k = s.enter; if (i && ["push", "up", "zoom", "rise", "iris", "wipe"].includes(k)) out.push({ name: k === "zoom" ? "whoosh2" : k === "iris" || k === "wipe" ? "sweep" : "whoosh", t: s.t0 - .2, db: -4, x: 0 }); if (!had) { o.root.remove(); built.delete(i); } }); return { cues: out, errors: R.errors }; };
/* what a careful eye would complain about: words cut off, words over words, words too small, empty shots */
R.inspect = async (i) => {
  const s = F.shots[i], bad = [], n = Math.round((s.t1 - .25) * F.fps); await R.frame(n); const o = built.get(i), bx = [], fw = document.createTreeWalker(o.root, NodeFilter.SHOW_TEXT);
  while (fw.nextNode()) { const nd = fw.currentNode, p = nd.parentElement; if (!nd.textContent.trim() || p.closest("[data-prop]")) continue; const cs = getComputedStyle(p); let op = 1; for (let q = p; q && q !== film; q = q.parentElement) op *= +getComputedStyle(q).opacity; if (op < .35 || cs.visibility === "hidden") continue; const r = document.createRange(); r.selectNodeContents(nd); const b = r.getBoundingClientRect(); if (b.width < 2) continue; bx.push({ b: { left: b.left, right: b.right, width: b.width, top: b.top + b.height * .16, bottom: b.bottom - b.height * .16, height: b.height * .68 }, t: nd.textContent.trim().slice(0, 30), px: b.height, p }); }
  for (const x of bx) { if (x.b.left < W * .02 || x.b.right > W * .98 || x.b.top < H * .02 || x.b.bottom > H * .98) bad.push(`"${x.t}" leaves the frame`); if (parseFloat(getComputedStyle(x.p).fontSize) < (TALL ? 26 : 24)) bad.push(`"${x.t}" is too small`); }
  // can it be read? the words' colour against the nearest filled thing behind them
  const rgb = c => { const m = c.match(/[\d.]+/g); return m ? m.map(Number) : [0, 0, 0, 0]; }, lum = c => [0, 1, 2].reduce((q, k) => { const x = c[k] / 255; return q + [.2126, .7152, .0722][k] * (x <= .04045 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4)); }, 0);
  for (const x of bx) { const w = rgb(getComputedStyle(x.p).color); let g = null; const under = document.elementsFromPoint((x.b.left + x.b.right) / 2, (x.b.top + x.b.bottom) / 2); for (const q of under.slice(Math.max(0, under.indexOf(x.p)))) { if (g || !film.contains(q) || q === film || +getComputedStyle(q).opacity < .6) continue; const c = rgb(getComputedStyle(q).backgroundColor); if ((c[3] ?? 1) > .6 && c.length >= 3 && getComputedStyle(q).backgroundColor !== "rgba(0, 0, 0, 0)") g = c; } if (!g || x.p.closest(".shot")?.querySelector("img:not(.back)")) continue; const a = lum(w), b = lum(g), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); if (k < 2.1) bad.push(`"${x.t}" can't be read (contrast ${k.toFixed(1)})`); }
  for (let a = 0; a < bx.length; a++) for (let b = a + 1; b < bx.length; b++) { const p = bx[a].b, q = bx[b].b, ox = Math.min(p.right, q.right) - Math.max(p.left, q.left), oy = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top); if (ox > 8 && oy > Math.min(p.height, q.height) * .38 && !bx[a].p.contains(bx[b].p) && !bx[b].p.contains(bx[a].p)) bad.push(`"${bx[a].t}" lies over "${bx[b].t}"`); }
  return { i, do: s.do, line: s.line, bad: [...new Set(bad)] };
};
