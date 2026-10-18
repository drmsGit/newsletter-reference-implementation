"use strict";
// The developer's world (S12 to S16b), dark-warm, with the manager's cut-ins of S13 to S16. Real code from data.code. Rebuilt 2026-10-18 for the new cut.
const DACC = "#6fc3dd", DTEXT = "#f4eee6", DMUTED = "#8a7f70", DLINE = "#36302a", AMBER = "#e8b45a";

function devWindow(root, title) {
  const win = mk("div", "win", root, { left: "50px", top: "100px", width: "1820px", height: "840px" });
  const bar = mk("div", "bar", win);
  for (let i = 0; i < 3; i++) mk("span", "dot", bar);
  const tt = mk("span", "", bar, { marginLeft: "16px" }); tt.textContent = title;
  const tree = mk("div", "tree", win, { width: "420px" });
  const main = mk("div", "abs", win, { left: "420px", top: "50px", right: 0, bottom: 0, overflow: "hidden" });
  const tabs = mk("div", "abs", main, { left: 0, top: 0, right: 0, height: "50px", background: "#191614", borderBottom: `2px solid ${DLINE}`, whiteSpace: "nowrap" });
  const body = mk("div", "abs", main, { left: 0, top: "50px", right: 0, bottom: 0, overflow: "hidden" });
  return { win, tree, tabs, body, main };
}
function buildTree(el, entries) {
  return entries.map(e => {
    const r = mk("div", "", el, { paddingLeft: (e.d * 24) + "px", whiteSpace: "pre", height: "38px", overflow: "hidden", opacity: 0 });
    r.textContent = e.t;
    return r;
  });
}
function updTree(rows, entries, t) {
  rows.forEach((r, i) => {
    const e = entries[i], at = e.at || 0;
    r.style.opacity = ease(t, at, at + 0.3);
    r.className = (e.cls || "") + (e.on && t >= e.on[0] && t < e.on[1] ? " on" : "");
  });
}
function buildTabs(el, spec) { return spec.map(() => mk("span", "tab", el)); }
function updTabs(els, spec, t) {
  els.forEach((e, i) => {
    const s = spec[i];
    e.style.display = t >= (s.at === undefined ? s.a : s.at) ? "inline-block" : "none";
    e.className = "tab" + (t >= s.a && t < s.b ? " on" : "");
    e.textContent = s.name + (s.dirty && t >= s.dirty[0] && t < s.dirty[1] ? "  ●" : "");
  });
}
// A code pane: the lines of a real file, revealed as if typed, scrolled, with rows that can be marked.
function codePane(parent, lang, text, o = {}) {
  const fs = o.fs || 24, lh = Math.round(fs * 1.5);
  const el = mk("div", "abs", parent, { left: (o.x || 0) + "px", top: (o.y || 0) + "px", right: (o.r || 0) + "px", bottom: (o.b || 0) + "px", overflow: "hidden", font: `${fs}px/${lh}px var(--mono)`, color: DTEXT, paddingTop: "10px" });
  const inner = mk("div", "abs", el, { left: 0, top: "10px", width: "100%" });
  const all = text.split("\n"), html = highlightBlock(lang, text);
  const from = o.from || 1, to = o.to || all.length;
  const rows = [];
  for (let i = from; i <= to; i++) {
    const r = mk("div", "", inner, { height: lh + "px", whiteSpace: "pre", visibility: "hidden", paddingRight: "20px" });
    r.innerHTML = `<span class="ln" style="width:${fs * 2.2}px;margin-right:${fs * 0.9}px">${i}</span>${(o.fix ? o.fix(i, html[i - 1]) : html[i - 1]) || ""}`;
    rows.push(r);
  }
  const api = {
    el, rows, lh, n: rows.length, from,
    reveal(k) {
      const f = Math.floor(k);
      rows.forEach((r, i) => { r.style.visibility = i < f ? "visible" : "hidden"; r.style.clipPath = ""; });
      if (f < rows.length && k > f) { rows[f].style.visibility = "visible"; rows[f].style.clipPath = `inset(0 ${(1 - (k - f)) * 100}% 0 0)`; }
    },
    scroll(line) { inner.style.transform = `translateY(${-line * lh}px)`; },
    follow(k, visible) { api.scroll(Math.max(0, k - visible + 1)); },
    mark(a, b, on) { for (let i = a; i <= b; i++) if (rows[i - from]) rows[i - from].classList.toggle("hlrow", on); },
    show(v) { el.style.display = v ? "block" : "none"; },
  };
  return api;
}
// A terminal: lines that appear at a time, a prompt line typed at cps characters per second.
function termPane(parent, h) {
  const el = mk("div", "term", parent, { height: h + "px" });
  return el;
}
function buildTerm(el, lines) {
  return lines.map(() => mk("div", "", el, { height: "36px", whiteSpace: "pre", opacity: 0 }));
}
function updTerm(els, lines, t) {
  els.forEach((e, i) => {
    const l = lines[i];
    if (t < l.at) { e.style.opacity = 0; return; }
    e.style.opacity = 1;
    let str = l.text;
    if (l.cps) str = l.text.slice(0, clamp(Math.floor((t - l.at) * l.cps), 0, l.text.length));
    const caret = l.cps && t - l.at < l.text.length / l.cps + 0.5 && Math.floor(t * 2) % 2 === 0 ? "▍" : "";
    e.innerHTML = (l.prompt ? `<span class="prompt">&gt; </span>` : "") + `<span style="color:${l.color || "#cfc6b8"}">${esc(str)}</span>${caret}`;
  });
}
const RECENCY = () => D.code["backend/app/decision/strategies/recency_boost.py"].text;

// the manager's cut-in: a linen layer over the dark window from time `at` on (hard cut), shots relative to the scene
function managerPart(root, at, shots, extra) {
  const m = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", background: LINEN, display: "none" });
  const upd = shotScene(m, null, shots, extra, true);
  return (T, t) => { const on = t >= at; m.style.display = on ? "block" : "none"; if (on) upd(T, t); };
}

const DEV_LABEL = (root) => text(root, "The developer", { left: "90px", top: "40px", font: "600 36px var(--font)", color: DACC, letterSpacing: ".04em" });

// ---------------------------------------------------------------- S12 · behind the screens
defScene("S12", "dark", 0, (root, s) => {
  whoosh(s.start - 0.2, 0.8);                                            // the hard cut from linen into the dark
  const lab = DEV_LABEL(root);
  const w = devWindow(root, "repository");
  const entries = [
    { t: "storage/", d: 0, at: 0.2 }, { t: "modules/email/", d: 1, at: 0.3 },
    { t: "backend/app/", d: 0, at: 0.4 }, { t: "ai/tasks/", d: 1, at: 0.5 }, { t: "decision/strategies/", d: 1, at: 0.6 },
    { t: "recipient_top_score.py", d: 2, at: 0.7 }, { t: "top_score.py", d: 2, at: 0.7 },
    { t: "recency_boost.py", d: 2, at: 4.2, cls: "new", on: [4.2, 6.2] }, { t: "delivery/providers/", d: 1, at: 0.8 },
    { t: "docs/architecture/ADR/", d: 0, at: 0.9 },
  ];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [{ name: "recency_boost.py", a: 4.3, b: 99, at: 4.3, dirty: [4.3, 10.4] }];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const term = termPane(w.body, 250);
  const tl = [
    { at: 0.7, text: "add a decision strategy that favours recent content", cps: 20, prompt: true, color: DTEXT },
    { at: 3.6, text: "writing backend/app/decision/strategies/recency_boost.py", color: DMUTED },
    { at: 10.6, text: "1 file changed. A person reviews it, then merges.", color: DACC },
  ];
  const tlEls = buildTerm(term, tl);
  const code = codePane(w.body, "python", RECENCY(), { from: 1, to: 56, b: 262, fs: 22 });
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t); updTerm(tlEls, tl, t);
    const k = clamp((t - 4.3) / 6.0, 0, 1) * 56;
    code.reveal(k); code.follow(k, 14);
    code.el.style.opacity = t >= 4.3 ? 1 : 0;
  };
});

// ---------------------------------------------------------------- S13 · drop a content block
// two new files beside hero.*, the build, then (at "It appears in the editor automatically") the manager's editor, after a page reload
defScene("S13", "dark", 0, (root, s) => {
  const lab = DEV_LABEL(root);
  hit(s.start + 0.45, 0.8);                                              // the files land
  const w = devWindow(root, "repository");
  const entries = [
    { t: "storage/", d: 0 }, { t: "modules/email/", d: 1 },
    { t: "cta.json", d: 2 }, { t: "cta.mjml", d: 2 }, { t: "cta.html", d: 2 },
    { t: "hero.json", d: 2 }, { t: "hero.mjml", d: 2 }, { t: "hero.html", d: 2 },
    { t: "quote.json", d: 2, at: 0.4, cls: "new", on: [0.4, 1.3] }, { t: "quote.mjml", d: 2, at: 1.3, cls: "new", on: [1.3, 2.4] },
    { t: "quote.html", d: 2, at: 3.2, cls: "new", on: [3.2, 4.4] },
  ];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [{ name: "quote.json", a: 0.4, b: 1.3, dirty: [0.4, 1.3] }, { name: "quote.mjml", a: 1.3, b: 99, dirty: [1.3, 2.3] }];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const term = termPane(w.body, 210);
  const tl = [
    { at: 2.3, text: "npm run build:modules", cps: 30, prompt: true, color: DTEXT },
    { at: 3.2, text: "Wrote 11 files to storage/modules/email.", color: "#cfc6b8" },
    { at: 4.2, text: "npm run build:modules -- --check", cps: 32, prompt: true, color: DTEXT },
    { at: 5.3, text: "11 compiled blocks are current.", color: DACC },
  ];
  const tlEls = buildTerm(term, tl);
  const j = D.code["storage/modules/email/quote.json"], x = D.code["storage/modules/email/quote.mjml"];
  const cj = codePane(w.body, "json", j.text, { b: 222 }), cx = codePane(w.body, "xml", x.text, { b: 222 });
  // the manager's side: the page is reloaded (a beat of blank), "Add a module" opens, "Quote" is in the list and is added, its fields appear
  const mgr = managerPart(root, 6.0, [
    { id: "c27-add-module-quote", a: 6.35, b: 9.0, fade: 0.2, from: [720, 405, 1.0], to: [500, 560, 1.4], rings: [{ x: 246, y: 704, w: 156, h: 32, a: 7.2, b: 9.0 }],
      cursor: [[6.6, 300, 790], [7.5, 320, 719, 1], [8.3, 436, 788, 1]] },
    { id: "c28-quote-fields", a: 8.9, b: 12, crop: [0, 0, 1440, 766], shadow: false, from: [720, 405, 1.0], to: [740, 410, 1.05],
      rings: [{ x: 246, y: 616, w: 364, h: 68, a: 9.2, b: 10.4 }, { x: 650, y: 574, w: 752, h: 92, a: 10.2, b: 12 }] },
  ]);
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t); updTerm(tlEls, tl, t);
    const k1 = clamp((t - 0.4) / 0.9, 0, 1) * cj.n, k2 = clamp((t - 1.3) / 1.0, 0, 1) * cx.n;
    cj.reveal(k1); cx.reveal(k2);
    cj.show(t < 1.3); cx.show(t >= 1.3);
    term.style.opacity = t >= 2.2 ? 1 : 0;
    mgr(T, t);
  };
});

// ---------------------------------------------------------------- S14 · drop a decision strategy
// the file beside the real top_score.py, saved; then the manager's open Strategy list after a page reload (that one screen is all)
defScene("S14", "dark", 0, (root, s) => {
  const lab = DEV_LABEL(root);
  hit(s.start + 4.85, 0.8);                                              // the file saves
  const w = devWindow(root, "repository");
  const entries = [
    { t: "backend/app/decision/strategies/", d: 0 }, { t: "base.py", d: 1 }, { t: "recipient_top_score.py", d: 1 },
    { t: "recency_boost.py", d: 1, at: 1.6, cls: "new", on: [1.6, 4.9] }, { t: "registry.py", d: 1 }, { t: "top_score.py", d: 1 },
  ];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [{ name: "top_score.py", a: 0, b: 1.6 }, { name: "recency_boost.py", a: 1.6, b: 99, at: 1.6, dirty: [1.6, 4.85] }];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const ts = codePane(w.body, "python", D.files.top_score_head, { from: 12, to: 38, fs: 22 });
  const rb = codePane(w.body, "python", RECENCY(), { from: 13, to: 80, fs: 22 });
  const mgr = managerPart(root, 6.2, [
    { id: "c29-strategy-list", a: 6.2, b: 12, fade: 0, from: [960, 300, 1.2], to: [960, 270, 1.5], rings: [{ x: 655, y: 185, w: 742, h: 26, a: 7.0, b: 12 }] },
  ]);
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t);
    ts.show(t < 1.6); rb.show(t >= 1.6);
    const k = clamp((t - 1.6) / 2.8, 0, 1) * rb.n;
    rb.reveal(k);
    // while it is typed the pane follows the typing; once saved, a slow scroll from `meta` to `rank`
    rb.scroll(t < 4.85 ? Math.max(0, k - 14) : lerp(Math.max(0, rb.n - 14), 30, ease(t, 4.85, 6.0)));
    rb.mark(24, 24, t > 5.0 && t < 5.8);
    mgr(T, t);
  };
});

// ---------------------------------------------------------------- S15 · drop an AI task
// reactivation_weekly.py beside the built tasks and an existing audience_selection.py (listed, not opened); then Settings, AI prompts:
// the new card appears, the manager opens it and finds a pre-filled prompt that fits the task, and "Publish as version 1"
defScene("S15", "dark", 0, (root, s) => {
  const lab = DEV_LABEL(root);
  hit(s.start + 3.1, 0.8);                                               // the file saves
  const w = devWindow(root, "repository");
  const entries = [
    { t: "backend/app/ai/tasks/", d: 0 }, { t: "audience_selection.py", d: 1 }, { t: "base.py", d: 1 }, { t: "content_draft.py", d: 1 }, { t: "content_translate.py", d: 1 },
    { t: "reactivation_weekly.py", d: 1, at: 0.4, cls: "new", on: [0.4, 3.3] }, { t: "registry.py", d: 1 }, { t: "subject_preheader.py", d: 1 }, { t: "variant_from_topic.py", d: 1 },
  ];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [{ name: "reactivation_weekly.py", a: 0.4, b: 99, at: 0.4, dirty: [0.4, 3.1] }];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const code = codePane(w.body, "python", D.code["backend/app/ai/tasks/reactivation_weekly.py"].text, { fs: 23 });
  const mgr = managerPart(root, 4.6, [
    { id: "c31-ai-prompts-list-before", a: 4.6, b: 6.2, fade: 0, hold: 0, from: [720, 405, 1.0], to: [560, 390, 1.25] },
    { id: "c31-ai-prompts-list", a: 6.2, b: 7.9, fade: 0, from: [560, 390, 1.25], to: [560, 400, 1.3], rings: [{ x: 246, y: 362, w: 350, h: 66, a: 6.6, b: 7.9 }],
      cursor: [[6.5, 700, 520], [7.4, 420, 395, 1]] },
    // the Model block (a vendor model name) lies above y 300 and is cropped away; the prompt and "Publish as version 1" are in view
    { id: "c32-ai-prompt-detail", a: 7.7, b: 12, crop: [630, 300, 1420, 880], shadow: false, from: [1025, 590, 1.3], to: [1025, 600, 1.35],
      rings: [{ x: 660, y: 524, w: 560, h: 56, a: 8.3, b: 10.3 }, { x: 650, y: 790, w: 158, h: 34, a: 10.5, b: 12 }],
      cursor: [[8.0, 1300, 420], [9.4, 1000, 545], [10.9, 727, 807]] },
  ]);
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t);
    const k = clamp((t - 0.4) / 2.8, 0, 1) * code.n;
    code.reveal(k);
    code.scroll(t < 3.2 ? Math.max(0, k - 21) : lerp(Math.max(0, code.n - 21), 24, ease(t, 3.2, 4.2)));   // after the typing, up to the META
    code.mark(4, 5, t > 1.2 && t < 3.0); code.mark(35, 46, t > 4.0 && t < 4.7);
    mgr(T, t);
  };
});

// ---------------------------------------------------------------- S16 · swap the delivery provider
// an email provider and a push provider as new files, the factory's four edits, the server reloading; then the manager's send pickers
defScene("S16", "dark", 0, (root, s) => {
  const lab = DEV_LABEL(root);
  hit(s.start + 0.45, 0.8); hit(s.start + 5.5, 0.8);                      // the file, then the factory
  const w = devWindow(root, "repository");
  const entries = [
    { t: "backend/app/delivery/providers/", d: 0 }, { t: "base.py", d: 1 },
    { t: "example_email_provider.py", d: 1, at: 0.4, cls: "new", on: [0.4, 3.2] }, { t: "example_push_provider.py", d: 1, at: 3.2, cls: "new", on: [3.2, 5.4] },
    { t: "factory.py", d: 1, at: 0, on: [5.4, 9.2] }, { t: "mock.py", d: 1 }, { t: "resend.py", d: 1 },
  ];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [
    { name: "example_email_provider.py", a: 0.4, b: 3.2, at: 0.4, dirty: [0.4, 3.0] }, { name: "example_push_provider.py", a: 3.2, b: 5.4, at: 3.2, dirty: [3.2, 5.2] },
    { name: "factory.py", a: 5.4, b: 99, at: 5.4, dirty: [5.4, 8.9] },
  ];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const mail = codePane(w.body, "python", D.code["backend/app/delivery/providers/example_email_provider.py"].text, { fs: 22, b: 0 });
  const push = codePane(w.body, "python", D.code["backend/app/delivery/providers/example_push_provider.py"].text, { fs: 22, b: 0 });
  const diff = codePane(w.body, "diff", D.code["backend/app/delivery/providers/factory.py"].text, { fs: 21, b: 0 });
  const term = termPane(w.body, 200);
  // the console lines are the real ones of the factory.py edit ([[PREPRODUCTION-CHECKS-3]], third capture pass)
  const tl = [
    { at: 9.0, text: "WARNING:  StatReload detected changes in 'app/delivery/providers/factory.py'. Reloading...", color: AMBER },
    { at: 9.7, text: "INFO:main:channels: email (11 modules, max unbounded), push (1 modules, max 1)", color: "#cfc6b8" },
    { at: 10.4, text: "INFO:     Application startup complete.", color: "#cfc6b8" },
  ];
  const tlEls = buildTerm(term, tl);
  const mgr = managerPart(root, 11.0, [
    { id: "c33-send-picker-email", a: 11.0, b: 13.6, fade: 0, crop: [620, 30, 1440, 800], shadow: false, from: [1030, 415, 0.9], to: [1030, 415, 0.95], sy: 500,
      rings: [{ x: 650, y: 610, w: 752, h: 100, a: 11.8, b: 13.6 }] },
    { id: "c34-send-picker-push", a: 13.4, b: 16, crop: [620, 336, 1440, 740], shadow: false, from: [1030, 538, 1.2], to: [1030, 538, 1.26],
      rings: [{ x: 650, y: 556, w: 752, h: 68, a: 14.0, b: 16 }] },
  ]);
  const sw = pill(root, "A file. A few lines. Any sender.", 11.2, 15.8);
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t); updTerm(tlEls, tl, t);
    mail.show(t < 3.2); push.show(t >= 3.2 && t < 5.4); diff.show(t >= 5.4);
    const km = clamp((t - 0.4) / 2.6, 0, 1) * mail.n;
    mail.reveal(km); mail.follow(km, 20);
    mail.mark(18, 18, t > 2.0 && t < 3.0);
    const kp = clamp((t - 3.2) / 1.9, 0, 1) * push.n;
    push.reveal(kp); push.follow(kp, 20);
    push.mark(19, 19, t > 4.3 && t < 5.3);
    diff.reveal(clamp((t - 5.4) / 1.2, 0, 1) * diff.n);
    diff.scroll(ease(t, 6.3, 8.8) * (diff.n - 17));
    term.style.opacity = t >= 8.9 ? 1 : 0;
    mgr(T, t);
    sw(t);
  };
});

// ---------------------------------------------------------------- S16b · the reasons stay with the code
// factory.py's docstring names ADR-101; the two ADRs as plain readers; the pull-back to the repository and four lines of its history.
// Three tags follow the words ("The code." "The decisions." "The rules for AI.") and one bracket spans them: "One repository."
defScene("S16b", "dark", 0, (root, s) => {
  const w = devWindow(root, "repository");
  w.win.style.height = "640px";                                          // the tags and the bracket need the room under the window, above the captions
  const fix = (i, h) => (i === 1 ? h.replace("ADR-101", `<span style="outline:2px solid ${DACC};border-radius:4px;background:rgba(111,195,221,.22)">ADR-101</span>`) : h);
  const fac = codePane(w.body, "python", D.files.factory_head, { fs: 30, fix });
  const T1 = 2.9, T2 = 5.6, T3 = 8.0;                                    // factory.py | ADR-101 | ADR-143 | the pull-back
  const entries = [{ t: "factory.py", d: 0, on: [0, T1] }, { t: "ADR-101 — Provider", d: 0, at: T1 - 0.2, on: [T1, T2] }, { t: "ADR-143 — AI-Assisted", d: 0, at: T2 - 0.3, on: [T2, 12] }];
  const rows = buildTree(w.tree, entries);
  const tabSpec = [{ name: "factory.py", a: 0, b: T1 }, { name: D.files.adr101_name, a: T1, b: T2, at: T1 }, { name: D.files.adr143_name, a: T2, b: T3, at: T2 }];
  const tabEls = buildTabs(w.tabs, tabSpec);
  const doc = (title, status, bodyHtml) => {
    const d = mk("div", "abs", w.body, { left: "60px", top: "30px", right: "60px", bottom: "10px", fontFamily: "var(--font)", display: "none" });
    d.innerHTML = `<div style="font:650 40px var(--font);color:${DTEXT};letter-spacing:-.01em">${esc(title)}</div>
      <div style="margin-top:14px;font:24px var(--mono);color:${DMUTED}">status: <span style="color:${DACC}">${status}</span></div>
      <div style="margin-top:34px;font:600 32px var(--font);color:${DTEXT}">${bodyHtml}</div>`;
    return d;
  };
  const d101 = doc("ADR-101 — Provider Capabilities Are Explicit", "accepted",
    `<div style="color:${DMUTED};font:600 26px var(--mono)">## Decision</div><div style="margin-top:20px;font:400 36px/1.4 var(--font)">Provider capabilities must be explicitly defined.</div><div style="margin-top:20px;font:400 36px/1.4 var(--font);color:${DMUTED}">Core capabilities:</div>`);
  const d143 = doc("ADR-143 — AI-Assisted Development Boundary", "accepted",
    `<div style="font:400 38px/1.45 var(--font)">1. Mode C is ADR-140's philosophy pointed at the repo: <span style="background:rgba(111,195,221,.22);outline:2px solid ${DACC};border-radius:6px;padding:0 6px">the AI's output is a proposal, never a deployment.</span></div>`);
  const pull = mk("div", "abs", w.body, { left: "50px", top: "26px", right: "50px", bottom: "10px", display: "none" });
  const cols = [["backend/", ["app", "scripts", "tests"]], ["frontend/", ["src", "scripts"]], ["storage/", ["channels", "modules"]], ["docs/", ["architecture", "business", "design", "implementation", "models", "queue"]]];
  cols.forEach(([h, kids], i) => {
    const c = mk("div", "abs", pull, { left: (i * 330) + "px", top: 0, width: "300px", font: "26px/1.6 var(--mono)", color: DMUTED });
    c.innerHTML = `<div style="color:${DACC};font-weight:600;font-size:30px">${h}</div>` + kids.map(k => `<div>  ${k}/</div>`).join("");
  });
  // four subjects of the repository's own history (only subjects: each commit's body ends with a trailer that names a model); no tag of their own
  const cm = [
    ["d0bcb51", "docs: ADR-166 addendum — the key expiry's final-design pass (task-344)"],
    ["40cc737", "feat(integrations): a key may expire, set in days when issued (task-344)"],
    ["cc9fb6d", "feat(signals): a link names its content, and a click credits it only if it was sent (task-240, ADR-182)"],
    ["420921f", "fix(ui): a catalogue field's switch and Change in catalogue share one line (task-392 item 3)"],
  ];
  const commits = cm.map(([h, m], i) => {
    const e = text(pull, "", { left: 0, top: (312 + i * 50) + "px", width: "1300px", font: "19px/28px var(--mono)", color: "#cfc6b8", whiteSpace: "pre-wrap", opacity: 0 });
    e.innerHTML = `<span style="color:${AMBER}">${h}</span>  ${esc(m)}`;
    return e;
  });
  // the three tags, spread over the width and timed to the words, and the bracket under them
  const tagAt = [say("S16b", "with the code", true) - s.start - 0.4, say("S16b", "the decisions") - s.start - 0.1, say("S16b", "rules for working with AI") - s.start - 0.2];
  const tags = [["The code.", 90], ["The decisions.", 605], ["The rules for AI.", 1270]].map(([str, x]) =>
    text(root, str, { left: x + "px", top: "772px", font: "650 56px var(--font)", color: DTEXT, opacity: 0 }));
  const brAt = say("S16b", "all in the same repository") - s.start - 0.1;
  const bracket = mk("div", "abs", root, { left: "90px", top: "852px", width: "1740px", height: "20px", borderLeft: `3px solid ${DMUTED}`, borderRight: `3px solid ${DMUTED}`, borderBottom: `3px solid ${DMUTED}`, opacity: 0 });
  const one = text(root, "One repository.", { left: 0, right: 0, top: "884px", textAlign: "center", font: "650 54px var(--font)", color: DACC, opacity: 0 });
  return (T, t) => {
    updTree(rows, entries, t); updTabs(tabEls, tabSpec, t);
    fac.show(t < T1); fac.reveal(clamp(t / 0.8, 0, 1) * fac.n);
    d101.style.display = t >= T1 && t < T2 ? "block" : "none";
    d143.style.display = t >= T2 && t < T3 ? "block" : "none";
    pull.style.display = t >= T3 ? "block" : "none";
    commits.forEach((e, i) => (e.style.opacity = ease(t, T3 + 0.2 + i * 0.3, T3 + 0.6 + i * 0.3)));
    tags.forEach((e, i) => { const k = ease(t, tagAt[i], tagAt[i] + 0.4); e.style.opacity = k; e.style.transform = `translateY(${(1 - k) * 14}px)`; });
    const b = ease(t, brAt, brAt + 0.5);
    bracket.style.opacity = b; bracket.style.transform = `scaleX(${0.6 + 0.4 * b})`; one.style.opacity = ease(t, brAt + 0.25, brAt + 0.75);
  };
});
