"use strict";
// Framework, the hook (S01), the idea (S02 to S04). Loaded after lib.js. Rebuilt 2026-10-18 for the new cut (v3 timing from data/sentences.json).
const PET = "#1a5d74", INK = "#1f1b16", MUTED = "#62594e", LINE = "#e4daca", LINEN = "#fcf8f2";
const DEFS = [];
const defScene = (id, cls, fade, build) => DEFS.push({ id, cls, fade, build });
const fadeWin = (T, a, b, fi = 0.3, fo = 0.3) => ease(T, a, a + fi) * (1 - ease(T, b - fo, b));
const text = (parent, str, css, cls = "") => { const e = mk("div", "abs " + cls, parent, css); e.textContent = str; return e; };

// ---------------------------------------------------------------- shots: one capture, a camera move, a cursor, rings
function mkShot(root, o) {
  const box = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px" });
  const L = layer(box, o.id, { shadow: o.shadow !== false && !o.crop });
  if (o.crop) crop(L, ...o.crop);
  const rings = (o.rings || []).map(r => Object.assign({}, r, { el: ring(L, r.x, r.y, r.w, r.h) }));
  if (o.draw) o.draw(L.wrap);
  const cur = o.cursor ? cursorEl(box) : null;
  if (o.cursor && CUR) for (const q of o.cursor) if (q[3]) EVENTS.push(CUR.start + q[0]);
  return { o, box, L, rings, cur };
}
function updShot(sh, t) {
  const o = sh.o, hold = o.hold === undefined ? 0.4 : o.hold;
  const vis = t >= o.a && t < o.b + hold;
  sh.box.style.display = vis ? "block" : "none";
  if (!vis) return;
  sh.box.style.opacity = o.fade === 0 ? 1 : ease(t, o.a, o.a + (o.fade === undefined ? 0.35 : o.fade));
  const f = o.from, e = o.to || o.from, k = (o.lin ? prog : ease)(t, o.a, o.b);
  const syv = lerp(o.sy || 540, o.sy2 !== undefined ? o.sy2 : (o.sy || 540), k);
  cam(sh.L, lerp(f[0], e[0], k), lerp(f[1], e[1], k), lerp(f[2], e[2], k), o.sx || 960, syv, o.clamp !== false && !o.crop);
  for (const r of sh.rings) r.el.set(ease(t, r.a, r.a + 0.25) * (1 - ease(t, r.b, r.b + 0.25)));
  if (sh.cur) {
    const p = o.cursor, t0 = p[0][0], t1 = p[p.length - 1][0];
    if (t < t0 || t > t1 + 0.6) { sh.cur.style.opacity = 0; return; }
    let i = 0;
    while (i < p.length - 2 && t > p[i + 1][0]) i++;
    const A = p[i], B = p[Math.min(i + 1, p.length - 1)];
    const kk = B[0] > A[0] ? ease(t, A[0], B[0]) : 1;
    const x = lerp(A[1], B[1], kk), y = lerp(A[2], B[2], kk);
    const [sx, sy] = toStage(sh.L, x, y);
    // a press: the cursor dips for 0.18 s at every key that carries a 4th value of 1
    let down = 0;
    for (const q of p) if (q[3] && t > q[0] && t < q[0] + 0.18) down = 1 - Math.abs((t - q[0]) / 0.09 - 1);
    sh.cur.style.opacity = t > t1 + 0.3 ? 1 - ease(t, t1 + 0.3, t1 + 0.6) : 1;
    sh.cur.at(sx, sy, down);
  }
}
// A scene made of shots (the manager's screens). o.extra(root) may add overlays; returns update(T, t).
function shotScene(root, s, shots, extra, cutFirst = false, tickCuts = false) {
  const list = shots.map(o => mkShot(root, o));
  // a tick only where the cursor presses something (mkShot registers those); a cut to a new screen has none, unless asked
  shots.forEach((o, i) => { if (CUR && (i ? tickCuts && o.id !== shots[i - 1].id : cutFirst)) EVENTS.push(CUR.start + o.a); });
  const ex = extra ? extra(root, s) : null;
  return (T, t) => { for (const sh of list) updShot(sh, t); if (ex) ex(T, t); };
}
// A burned-in label on a manager screen: a white pill with a petrol rule, top centre.
function pill(root, str, a, b, css = {}) {
  const e = mk("div", "abs", root, Object.assign({ left: 0, right: 0, top: "56px", textAlign: "center", pointerEvents: "none", opacity: 0 }, css));
  const i = mk("span", "", e, { display: "inline-block", background: "#fff", border: `2px solid ${PET}`, borderRadius: "999px", padding: "12px 34px",
    font: "600 40px var(--font)", color: INK, boxShadow: "0 10px 30px rgba(40,30,20,.18)" });
  i.textContent = str;
  return T => { e.style.opacity = fadeWin(T, a, b, 0.35, 0.35); };
}

// A small seeded generator, so the pile of S02 is the same in every frame and every render.
const rng = seed => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// ---------------------------------------------------------------- S01 · the question (black, text only)
// Four lines, one at a time, each on the voice (the sentence times come from the real pauses of the take).
defScene("S01", "black", 0, (root, s) => {
  const ss = sents("S01");
  const big = { left: 0, right: 0, textAlign: "center", color: "#f4eee6", opacity: 0 };
  const lines = [["One campaign.", 0], ["123 recipients.", 1], ["Each with content picked for them.", 2]].map(([str, i]) => ({
    i, el: text(root, str, Object.assign({}, big, { top: "470px", font: "650 86px var(--font)", letterSpacing: "-.01em" })) }));
  const q = text(root, "Could you say why they got it?", Object.assign({}, big, { top: "452px", font: "650 98px var(--font)", letterSpacing: "-.015em" }));
  const flash = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", background: "#fff", opacity: 0, pointerEvents: "none" });
  // the three hits: the number, "picked" (the p of "picked" opens 6.21 s into the take, measured), the question
  const hits = [ss[1].t0 + 0.03, s.start + 1.2 + 6.21, ss[3].t0];
  hits.forEach((h, k) => hit(h, [0.7, 0.7, 0.8][k]));
  return T => {
    lines.forEach((l, k) => {
      const a = ss[l.i].t0 - 0.06, b = (k < 2 ? ss[l.i + 1].t0 : ss[3].t0) - 0.14;
      l.el.style.opacity = fadeWin(T, a, b, 0.2, 0.15);
    });
    q.style.opacity = fadeWin(T, ss[3].t0 - 0.06, s.end, 0.5, 0.6);
    let f = 0;
    for (const h of hits) if (T >= h) f = Math.max(f, 0.10 * Math.exp(-(T - h) * 9));
    flash.style.opacity = f;
  };
});

// ---------------------------------------------------------------- S02 · two ends of the market (linen): one object that grows
const lockSvg = (w, col) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/></svg>`;
const keySvg = (w, col) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3M14 9l2 2"/></svg>`;
const pillText = (parent, str, top) => text(parent, str, { left: "50%", top, transform: "translateX(-50%)", whiteSpace: "nowrap", background: LINEN, border: `2px solid ${LINE}`,
  borderRadius: "999px", padding: "16px 44px", font: "500 44px var(--font)", color: INK, opacity: 0, zIndex: 5 });

defScene("S02", "light", 0.9, (root, s) => {
  const tEasy = say("S02", "easy") - 0.15, tPow = say("S02", "powerful") - 0.1;
  hit(tPow + 0.2, 0.6);                                                 // the low hit as the growth starts on "Powerful"
  // the pile: blocks in the beiges and greys of the old pile, more and more of them, from the middle outwards, past every edge
  const pile = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", transformOrigin: "50% 50%" });
  const greys = ["#d6cebf", "#c4baa8", "#b0a592", "#cdc4b3", "#a89d8a", "#bdb2a0", "#e0d8c9"];
  const R = rng(11), blocks = [];
  for (let i = 0; i < 240; i++) {
    const size = 70 + Math.round(R() * R() * 260), x = -160 + R() * 2240, y = -160 + R() * 1400;
    const d = Math.hypot(x - 960, y - 540);
    const a = tPow + 0.15 + Math.pow(d / 1350, 0.9) * 3.8 + R() * 0.4;
    const e = mk("div", "abs", pile, { left: (x - size / 2) + "px", top: (y - size / 2) + "px", width: size + "px", height: size + "px", borderRadius: Math.round(6 + size / 14) + "px",
      background: greys[Math.floor(R() * greys.length)], opacity: 0 });
    blocks.push({ e, a });
  }
  // the box of locked slots: 3 x 3, centred; the slots fill one by one, the lock last
  const box = mk("div", "abs", root, { left: "780px", top: "350px", width: "360px", height: "360px", border: `3px solid ${LINE}`, borderRadius: "28px", background: "#fff",
    boxShadow: "0 18px 50px rgba(40,30,20,.16)", zIndex: 4, opacity: 0 });
  const order = [0, 2, 6, 8, 1, 3, 5, 7, 4], slots = [];
  for (let i = 0; i < 9; i++) {
    const r = Math.floor(i / 3), c = i % 3;
    const e = mk("div", "abs", box, { left: (24 + c * 108) + "px", top: (24 + r * 108) + "px", width: "96px", height: "96px", borderRadius: "16px", background: "#f3ecdf", border: `2px solid ${LINE}`, opacity: 0 });
    if (i === 4) e.innerHTML = `<div style="position:absolute;left:22px;top:22px">${lockSvg(48, PET)}</div>`;
    slots.push(e);
  }
  const easy = pillText(root, "Easy, until you outgrow it.", "800px");
  const pow = pillText(root, "Powerful, until you try to change it.", "800px");
  return T => {
    const t = T - s.start;
    box.style.opacity = ease(t, 0.5, 1.1);
    slots.forEach((e, i) => { const a = 1.1 + order.indexOf(i) * 0.3; e.style.opacity = ease(t, a, a + 0.3); e.style.transform = `scale(${0.85 + 0.15 * ease(t, a, a + 0.3)})`; });
    easy.style.opacity = fadeWin(T, tEasy, tPow - 0.05, 0.4, 0.3);
    pow.style.opacity = ease(T, tPow + 0.35, tPow + 0.95);
    blocks.forEach(b => { const k = easeOut(T, b.a, b.a + 0.5); b.e.style.opacity = k > 0 ? 1 : 0; b.e.style.transform = `scale(${0.55 + 0.45 * k})`; });
    pile.style.transform = `scale(${1 + 0.05 * prog(T, tPow, s.end)})`;     // once it has filled the frame it keeps creeping outwards
  };
});

// ---------------------------------------------------------------- the diagram of S03, S03b and S04: one function of the film's time
// S03 draws the core and swaps the plugs of its three sockets; S03b glides the group to the right and lands four doorways on the
// left; S04 collapses the core. The three scenes call the same diagramAt(T), so the cuts between them show no jump.
const CORE = { x: 400, y: 330, w: 380, h: 380 };
const GLIDE = { sc: 0.8, tx: 488, ty: 124 };          // the group at the end of the glide: its core centre sits at the stage centre
const SOCK = [
  { key: "Delivery", y: 380, a: "Sender A", b: "Sender B" },
  { key: "AI", y: 520, a: "Model A", b: "Model B" },
  { key: "Channels", y: 660, a: "Email", b: "Push" },
];
const DOORS = [{ key: "CRM", y: 360 }, { key: "Shop", y: 480 }, { key: "DWH", y: 600 }, { key: "Analytics", y: 720 }];
const DOOR_TARGET = [430, 497, 563, 630];            // where the four arrows end, on the core's left edge (stage px after the glide)
let DGA = null;
function dgAnchors() {
  if (DGA) return DGA;
  const k = say("S03", "its content"), sock0 = say("S03", "And everything around it"), sw = say("S03", "parts you could");
  DGA = {
    core: say("S03", "So what if") - 0.1, your: say("S03", "kept the core"),
    lines: [say("S03", "its content"), say("S03", "its campaigns"), say("S03", "its rules"), say("S03", "what it knows")],
    sock: [0, 1, 2].map(i => sock0 + i * 0.4), swap: [0, 1, 2].map(i => sw + i * 0.8),
    glide: scene("S03b").start + 0.1,
    doors: ["A CRM", "a shop", "a warehouse", "an analytics tool"].map(p => say("S03b", p) - 0.12),
    arrows: [0, 1, 2, 3].map(i => say("S03b", "other systems reach") + i * 0.32),
    api: say("S03b", "through the API") - 0.2,
    keys: [0, 1, 2, 3].map(i => say("S03b", "its own key") + i * 0.12),
    sub: say("S03b", "own permissions") - 0.25,
    collapse: scene("S04").start,
  };
  void k;
  return DGA;
}
function diagramAt(T) {
  const a = dgAnchors(), e = (x, d = 0.5) => ease(T, x, x + d);
  return {
    core: e(a.core, 0.7), your: e(a.your, 0.5), lines: a.lines.map(x => e(x, 0.4)), sock: a.sock.map(x => e(x, 0.6)),
    swap: a.swap.map(x => prog(T, x, x + 1.1)), glide: ease(T, a.glide, a.glide + 1.3),
    doors: a.doors.map(x => e(x, 0.5)), arrows: a.arrows.map(x => ease(T, x, x + 0.9)), api: e(a.api, 0.6),
    keys: a.keys.map(x => ease(T, x, x + 0.45)), sub: e(a.sub, 0.6), collapse: ease(T, a.collapse, a.collapse + 0.9),
  };
}
function buildDiagram(root) {
  const o = {};
  o.grp = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", transformOrigin: "0 0" });
  o.core = mk("div", "abs", o.grp, { left: CORE.x + "px", top: CORE.y + "px", width: CORE.w + "px", height: CORE.h + "px", border: `3px solid ${PET}`, borderRadius: "22px", background: "#fff",
    boxShadow: "0 14px 40px rgba(40,30,20,.10)", transformOrigin: "50% 50%" });
  o.lines = ["content", "campaigns", "rules", "interest profiles"].map((str, i) => text(o.core, str, { left: "40px", top: (50 + i * 76) + "px", font: "600 38px var(--font)", color: INK, opacity: 0, whiteSpace: "nowrap" }));
  o.your = text(o.grp, "Your core.", { left: CORE.x + "px", top: (CORE.y - 84) + "px", font: "650 52px var(--font)", color: PET, opacity: 0 });
  o.sock = SOCK.map(sk => {
    const g = mk("div", "abs", o.grp, { left: 0, top: 0, width: "1920px", height: "1080px", opacity: 0 });
    mk("div", "abs", g, { left: (CORE.x + CORE.w) + "px", top: (sk.y - 1) + "px", width: (1060 - CORE.x - CORE.w) + "px", height: "3px", background: "#cfc5b5" });
    const b = mk("div", "abs", g, { left: "1060px", top: (sk.y - 48) + "px", width: "500px", height: "96px", border: `2px solid ${LINE}`, borderRadius: "16px", background: "#fff", overflow: "hidden" });
    text(b, sk.key, { left: "26px", top: "26px", font: "650 32px var(--font)", color: INK });
    const mkPlug = (label, bg) => {
      const p = mk("div", "abs", b, { left: "236px", top: "16px", width: "240px", height: "62px", borderRadius: "12px", background: bg, display: "flex", alignItems: "center", justifyContent: "center", font: "600 30px var(--font)", color: INK });
      p.textContent = label; return p;
    };
    return { g, A: mkPlug(sk.a, "#e4daca"), B: mkPlug(sk.b, "#cfe0e7") };
  });
  // the doorways and their arrows live in stage px, outside the group: the group glides, they do not
  o.doors = DOORS.map((d, i) => {
    const g = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", opacity: 0 });
    const y1 = DOOR_TARGET[i], x0 = 290, x1 = 806;      // the arrow leaves the narrow box (the wide one covers its first stretch) and ends on the core's left edge
    const ar = mk("div", "abs", g, { left: 0, top: 0, width: "1920px", height: "1080px" });    // before the box, so the box covers the start
    ar.innerHTML = `<svg width="1920" height="1080" viewBox="0 0 1920 1080" style="position:absolute;left:0;top:0">
      <path class="curve" d="M ${x0} ${d.y} C ${x0 + 230} ${d.y}, ${x1 - 230} ${y1}, ${x1 - 16} ${y1}" fill="none" stroke="${PET}" stroke-width="4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>
      <polygon class="head" points="${x1},${y1} ${x1 - 18},${y1 - 10} ${x1 - 18},${y1 + 10}" fill="${PET}" opacity="0"/></svg>`;
    const b = mk("div", "abs", g, { left: "60px", top: (d.y - 46) + "px", width: "236px", height: "92px", border: `2px solid ${LINE}`, borderRadius: "16px", background: "#fff", overflow: "hidden" });
    const k = mk("div", "abs", b, { left: "20px", top: "24px", opacity: 0 }); k.innerHTML = keySvg(44, PET);
    const lab = text(b, d.key, { left: "28px", top: "28px", font: "650 30px var(--font)", color: INK, whiteSpace: "nowrap" });
    return { g, b, k, lab, curve: ar.querySelector(".curve"), head: ar.querySelector(".head") };
  });
  o.api = text(root, "Connect through the API.", { left: "60px", top: "236px", font: "650 38px var(--font)", color: PET, opacity: 0 });
  o.sub = text(root, "own key · own permissions", { left: "60px", top: "810px", font: "500 30px var(--font)", color: MUTED, opacity: 0 });
  o.set = p => {
    const c = p.collapse, gl = p.glide, keep = 1 - Math.min(1, c * 2.5);
    o.grp.style.transform = `translate(${GLIDE.tx * gl}px, ${GLIDE.ty * gl}px) scale(${lerp(1, GLIDE.sc, gl)})`;
    o.core.style.opacity = p.core;
    o.core.style.transform = `scale(${1 - 0.97 * c})`;
    o.core.style.borderRadius = (22 + 160 * c) + "px";
    o.lines.forEach((e, i) => (e.style.opacity = p.lines[i] * (1 - Math.min(1, c * 4))));
    o.your.style.opacity = p.your * (1 - Math.min(1, c * 4));
    o.sock.forEach((sk, i) => {
      sk.g.style.opacity = p.sock[i] * keep;
      sk.g.style.transform = `translateX(${(1 - p.sock[i]) * 60}px)`;
      const k = p.swap[i], out = ease(k, 0, 0.5), inn = ease(k, 0.5, 1);
      sk.A.style.transform = `translateX(${out * 300}px)`; sk.A.style.opacity = 1 - out;
      sk.B.style.transform = `translateX(${(1 - inn) * 300}px)`; sk.B.style.opacity = inn > 0 ? 1 : 0;
    });
    o.doors.forEach((d, i) => {
      d.g.style.opacity = p.doors[i] * keep;
      d.g.style.transform = `translateX(${(1 - p.doors[i]) * -60}px)`;
      d.b.style.width = (236 + 94 * p.keys[i]) + "px";
      d.k.style.opacity = p.keys[i]; d.k.style.transform = `scale(${0.5 + 0.5 * p.keys[i]})`;
      d.lab.style.left = (28 + 64 * p.keys[i]) + "px";
      d.curve.style.strokeDashoffset = 1 - p.arrows[i];
      d.head.style.opacity = p.arrows[i] >= 0.999 ? 1 : 0;
    });
    o.api.style.opacity = p.api * keep;
    o.sub.style.opacity = p.sub * keep;
  };
  return o;
}

// ---------------------------------------------------------------- S03 · the owned core
defScene("S03", "light", 1.0, (root, s) => {
  const d = buildDiagram(root), a = dgAnchors();
  EVENTS.push(a.core + 0.35, ...a.sock.map(x => x + 0.3), ...a.swap.map(x => x + 0.55));   // a soft tick as each element lands
  return T => d.set(diagramAt(T));
});

// ---------------------------------------------------------------- S03b · other systems reach the core
defScene("S03b", "light", 0, (root, s) => {
  const d = buildDiagram(root), a = dgAnchors();
  EVENTS.push(...a.doors.map(x => x + 0.3), a.keys[0] + 0.25);                          // a soft tick as each doorway lands and one for the keys
  return T => d.set(diagramAt(T));
});

// ---------------------------------------------------------------- S04 · the title: the square collapses to a point, the point opens into the line
defScene("S04", "light", 0, (root, s) => {
  const d = buildDiagram(root);
  hit(s.start, 0.9);                                                                    // the first full music hit, on the card
  const dot = mk("div", "abs", root, { left: "951px", top: "531px", width: "18px", height: "18px", borderRadius: "50%", background: PET, opacity: 0 });
  const rule = mk("div", "abs", root, { left: "460px", top: "538px", width: "1000px", height: "4px", background: PET, borderRadius: "2px", transform: "scaleX(0)", opacity: 0 });
  const tag = text(root, "Building a communication system you control.", { left: 0, right: 0, top: "400px", textAlign: "center", font: "650 78px var(--font)", color: INK, letterSpacing: "-.015em", opacity: 0 });
  const tTag = say("S04", "building") - 0.3;
  return T => {
    const p = diagramAt(T);
    d.set(p);
    d.grp.style.display = T < s.start + 1.0 ? "block" : "none";                          // the diagram is gone once the collapse has finished
    dot.style.opacity = ease(T, s.start + 0.7, s.start + 0.95);
    const grow = ease(T, s.start + 1.15, s.start + 2.0);
    rule.style.opacity = grow > 0 ? 1 : 0;
    rule.style.transform = `scaleX(${grow})`;
    dot.style.transform = `scale(${1 - grow})`;
    tag.style.opacity = ease(T, tTag, tTag + 0.7);
    tag.style.transform = `translateY(${(1 - ease(T, tTag, tTag + 0.7)) * 14}px)`;
  };
});
