"use strict";
// The manager's world: S05 to S08, S10, S11, S17, S18. Real captures of the app as animated layers (camera moves, cursor, rings).
// Rebuilt 2026-10-18 for the new cut. Anchors are in layer pixels (the capture at 1440 px width); times are seconds into the scene
// and follow the voice (D.sents, from the real pauses of the v3 takes). A tick (EVENTS) is registered only where the cursor presses
// something; a cut to a new screen has none, except in the montage of S18.

// ---------------------------------------------------------------- S05 · content
defScene("S05", "light", 0.5, (root, s) => {
  const sh = shotScene(root, s, [
    { id: "c06-content-search", a: 0, b: 3.3, fade: 0, hold: 0.05, from: [700, 380, 1.0], to: [560, 470, 1.35], rings: [{ x: 238, y: 468, w: 368, h: 132, a: 1.4, b: 3.4 }],
      cursor: [[0.3, 330, 150], [1.3, 420, 540, 1]] },
    // the camera crosses the record's page diagonally, from its title towards the Categories card, in about 2.5 seconds ...
    { id: "c07-record-full", a: 3.3, b: 5.7, crop: [638, 0, 1440, 3720], shadow: false, fade: 0.12, hold: 0, from: [880, 110, 1.25], to: [1100, 3290, 1.55] },
    // ... and holds on the scores, with "1 = barely in the category, 10 = squarely in it." in view
    { id: "c07-record-full", a: 5.7, b: 9.0, crop: [638, 0, 1440, 3720], shadow: false, fade: 0, from: [1100, 3290, 1.55], to: [1100, 3300, 1.62],
      rings: [{ x: 1125, y: 3150, w: 195, h: 150, a: 6.1, b: 9.0 }, { x: 650, y: 3388, w: 240, h: 26, a: 6.9, b: 9.0 }] },
  ]);
  const p = pill(root, "Day hikes in the Chiemgau: plan the return journey first", 0.8, 3.4);
  return (T, t) => { sh(T, t); p(t); };
});

// ---------------------------------------------------------------- S06 · a campaign points to it
defScene("S06", "light", 0, (root, s) => {
  // (1) the Preview sheet, opened from the variant's Preview button, no recipient named: the words "from the catalogue", "typed in",
  // "not run yet — shows nothing until the decision runs" are the app's own; (2) the override of one headline (c09, c10)
  const rowRing = (i, a, b) => ({ x: 125, y: [231, 269, 307, 345, 383, 424][i], w: 388, h: i === 5 ? 56 : 36, a, b });
  return shotScene(root, s, [
    { id: "c47a-campaign-preview-button", a: 0, b: 2.1, fade: 0, from: [720, 405, 1.0], to: [800, 560, 1.35], cursor: [[0.3, 1150, 380], [1.7, 845, 691, 1]] },
    { id: "c47-preview-modules", a: 1.9, b: 5.0, fade: 0.3, from: [720, 405, 1.0], to: [400, 345, 1.55],
      rings: [rowRing(0, 2.4, 3.2), rowRing(1, 2.9, 3.7), rowRing(2, 3.4, 4.2), rowRing(5, 3.9, 5.0)],
      cursor: [[2.3, 130, 270], [2.9, 230, 288], [3.5, 230, 326], [4.2, 330, 452]] },
    { id: "c09-override-before", a: 4.7, b: 6.7, from: [1000, 850, 1.5], to: [1000, 850, 1.55], cursor: [[4.9, 1250, 700], [5.9, 900, 815, 1]] },
    { id: "c10-override-after", a: 6.4, b: 10, fade: 0.25, from: [1000, 850, 1.55], to: [1020, 860, 1.65],
      rings: [{ x: 664, y: 784, w: 440, h: 28, a: 6.9, b: 8.4 }, { x: 884, y: 856, w: 208, h: 38, a: 8.0, b: 10 }] },
  ]);
});

// ---------------------------------------------------------------- S07 · one decision slot, three recipients, three picks
const READERS = [
  { id: "c12-preview-reader-a", who: "lea.huber.32", head: ["49 euros and room for a layer", "On 15 May, we draw", "A small seat mat, less pause theatre"] },
  { id: "c12-preview-reader-b", who: "michael.zimmermann.127", head: ["A track is not yet a species", "Eightfold, but not restless", "Talking through tracks and pictures"] },
  { id: "c12-preview-reader-c", who: "peter.mueller.330", head: ["Rain trousers: take one deep squat", "What did you notice today?", "With children: choose the rest stops first"] },
];
defScene("S07", "light", 0, (root, s) => {
  const main = shotScene(root, s, [
    // (1) a module without content offers "Personalise with a decision slot"; the cursor presses it, then the strategy
    { id: "c48-personalise-button", a: 0, b: 3.3, fade: 0, crop: [638, 0, 1440, 810], shadow: false, from: [1030, 560, 1.0], to: [930, 690, 1.5],
      rings: [{ x: 778, y: 742, w: 232, h: 36, a: 1.6, b: 3.3 }], cursor: [[0.4, 1250, 450], [2.4, 893, 759, 1]] },
    { id: "c11-slot-settings", a: 3.2, b: 5.4, crop: [640, 80, 1410, 124], shadow: false, from: [1025, 102, 1.3], to: [1025, 102, 1.35],
      rings: [{ x: 650, y: 86, w: 752, h: 36, a: 3.7, b: 5.4 }], cursor: [[3.4, 1300, 190], [4.7, 1026, 104, 1]] },
    { id: "c11-slot-settings", a: 5.3, b: 7.0, crop: [640, 212, 1410, 470], shadow: false, from: [1025, 341, 1.2], to: [1025, 341, 1.25], rings: [{ x: 650, y: 233, w: 752, h: 36, a: 5.6, b: 7.0 }] },
    { id: "c11-slot-settings", a: 6.9, b: 9.3, crop: [640, 495, 1410, 605], shadow: false, from: [1025, 550, 1.45], to: [1025, 550, 1.5], rings: [{ x: 648, y: 517, w: 756, h: 86, a: 7.2, b: 9.2 }] },
    // (3) the slot's page, longer than before, then "Reasons given"
    { id: "c03-slot-detail", a: 13.3, b: 17.4, fade: 0.5, from: [1030, 440, 1.0], to: [1030, 500, 1.1],
      rings: [{ x: 648, y: 178, w: 770, h: 66, a: 13.7, b: 15.6 }, { x: 652, y: 608, w: 764, h: 102, a: 15.6, b: 17.4 }] },
    { id: "c03-slot-detail", a: 17.3, b: 20, fade: 0, from: [1030, 500, 1.1], to: [1030, 1560, 1.25], rings: [{ x: 650, y: 1620, w: 764, h: 58, a: 18.8, b: 20 }] },
  ]);
  // (2) the previews of three recipients side by side: one shared top, then the three scroll down together to their different tails
  const tri = mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", background: LINEN, opacity: 0, display: "none" });
  const Z = 0.568, TOP = 828, END = 2221;                               // zoom (an email 739 css px wide fills a 560 px column) and the camera's top and end
  const cols = READERS.map((r, i) => {
    const cx = 400 + i * 560;
    const col = mk("div", "abs", tri, { left: (cx - 280) + "px", top: "150px", width: "560px", height: "700px", overflow: "hidden", background: "#fff", border: `2px solid ${LINE}`, borderRadius: "12px" });
    const L = layer(col, r.id, { shadow: false });
    crop(L, 558, 300, 1297, 3000);
    const hd = text(tri, r.who, { left: (cx - 270) + "px", width: "540px", top: "104px", textAlign: "center", font: "500 28px var(--mono)", color: MUTED });
    const cap = text(tri, "", { left: (cx - 270) + "px", width: "540px", top: "874px", textAlign: "center", font: "400 25px/34px var(--font)", color: INK });
    cap.innerHTML = r.head.map(h => `<div>${esc(h)}</div>`).join("");
    return { col, L, hd, cap };
  });
  const tp = pill(tri, "Same email. Three recipients. Three picks.", 9.3, 13.3, { top: "26px" });
  const pPick = pill(root, "Every pick has a reason.", 13.6, 19.8);
  const tA = 9.0, tB = 13.5;
  return (T, t) => {
    const on = t >= tA && t < tB + 0.3;
    tri.style.display = on ? "block" : "none";
    tri.style.opacity = ease(t, tA, tA + 0.4) * (1 - ease(t, tB, tB + 0.3));
    const scroll = ease(t, 10.3, 12.5);
    cols.forEach((c, i) => {
      const k = ease(t, tA + 0.1 + i * 0.2, tA + 0.6 + i * 0.2);
      c.col.style.opacity = k; c.hd.style.opacity = k;
      c.cap.style.opacity = ease(t, 12.2 + i * 0.15, 12.8 + i * 0.15);
      cam(c.L, 928, lerp(TOP, END, scroll), Z, 280, 350, false);
    });
    tp(t);
    main(T, t);
    pPick(t);
  };
});

// ---------------------------------------------------------------- S08 · AI proposes, a person stays in control (the AI results are drawings)
defScene("S08", "light", 0, (root, s) => {
  return shotScene(root, s, [
    // (1) a content record: Create, "Draft with AI", then the proposal; the ticks are already set, so only "Use ticked fields" is pressed
    { id: "c13-new-record-dialog", a: 0, b: 2.3, fade: 0, from: [720, 405, 1.2], to: [720, 405, 1.6], rings: [{ x: 888, y: 488, w: 76, h: 34, a: 1.2, b: 2.3 }],
      cursor: [[0.3, 880, 440], [1.6, 925, 506, 1]] },
    { id: "c14-record-draft-source", a: 2.2, b: 4.7, from: [1020, 260, 1.15], to: [1020, 300, 1.3],
      rings: [{ x: 650, y: 104, w: 752, h: 128, a: 2.4, b: 3.2 }, { x: 650, y: 322, w: 752, h: 40, a: 3.1, b: 3.9 }],
      cursor: [[2.5, 900, 150], [3.3, 880, 342], [4.0, 692, 398, 1]] },
    { id: "c15-draft-proposal", a: 4.6, b: 8.9, from: [1020, 330, 1.2], to: [1020, 560, 1.25], rings: [{ x: 650, y: 452, w: 752, h: 226, a: 5.0, b: 7.6 }],
      cursor: [[4.9, 1100, 300], [6.2, 1000, 520], [7.9, 716, 699, 1]] },
    // (2) a variant: the topic, "Propose a variant", the review, "Build the variant", the stack shown as a whole
    { id: "c18-prepare-from-topic", a: 8.8, b: 11.8, from: [1020, 560, 1.15], to: [1020, 600, 1.35], rings: [{ x: 650, y: 590, w: 752, h: 70, a: 9.0, b: 10.2 }],
      cursor: [[9.2, 1100, 500], [10.9, 716, 702, 1]] },
    { id: "c19-topic-review", a: 11.7, b: 14.9, from: [1020, 780, 1.2], to: [1020, 900, 1.15], rings: [{ x: 640, y: 741, w: 780, h: 314, a: 11.9, b: 13.2 }],
      cursor: [[12.2, 1100, 780], [13.8, 716, 1075, 1]] },
    { id: "c20-built-stack", a: 14.8, b: 18.4, from: [520, 360, 1.35], to: [540, 380, 1.4] },
    // (3) the unattended limit, then the request that waits, its press, and the result
    { id: "c50-integration-unattended", a: 18.2, b: 21.7, crop: [630, 535, 1425, 712], shadow: false, from: [1027, 623, 1.4], to: [1027, 623, 1.45],
      rings: [{ x: 650, y: 583, w: 748, h: 44, a: 18.8, b: 21.0 }] },
    { id: "c21-approvals-request", a: 21.6, b: 24.8, from: [720, 405, 1.0], to: [780, 470, 1.15], sy: 540, sy2: 440,
      rings: [{ x: 246, y: 196, w: 364, h: 84, a: 21.9, b: 22.8 }, { x: 648, y: 240, w: 765, h: 32, a: 22.4, b: 23.2 }, { x: 648, y: 731, w: 148, h: 48, a: 23.0, b: 24.8 }],
      cursor: [[22.6, 1000, 560], [23.45, 722, 755, 1]] },
    { id: "c22-approvals-approved", a: 24.7, b: 26.4, from: [780, 470, 1.15], to: [780, 470, 1.19], sy: 440, rings: [{ x: 796, y: 204, w: 94, h: 28, a: 25.0, b: 26.2 }] },
  ]);
});

// ---------------------------------------------------------------- S10 · frozen, so you can see exactly what each recipient got
defScene("S10", "light", 0, (root, s) => {
  const sh = shotScene(root, s, [
    { id: "c04-as-sent-127", a: 0, b: 3.5, fade: 0, crop: [630, 311, 1420, 378], shadow: false, from: [1025, 345, 1.5], to: [1025, 345, 1.6], rings: [{ x: 640, y: 313, w: 772, h: 62, a: 0.9, b: 3.3 }] },
    { id: "c04-as-sent-127", a: 3.3, b: 8.0, crop: [630, 458, 1420, 1150], shadow: false, from: [1025, 804, 0.92], to: [1025, 804, 0.98], sy: 520 },
    { id: "c05-slot-reasons", a: 7.8, b: 15, from: [1000, 405, 1.0], to: [1020, 420, 1.3], rings: [{ x: 650, y: 383, w: 745, h: 52, a: 9.6, b: 14.6 }] },
  ]);
  const p1 = pill(root, "Frozen before it goes out.", 0.9, 3.5);
  const p2 = pill(root, "The content this recipient received.", 4.2, 8.0);
  return (T, t) => { sh(T, t); p1(t); p2(t); };
});

// ---------------------------------------------------------------- S11 · the signal comes back: the interest profile of recipient #127
defScene("S11", "light", 0, (root, s) => {
  const sh = shotScene(root, s, [
    // everything from "Consent history" down is cropped (it reads opted_in); the table's column headings are not drawn by the app
    { id: "c49-recipient-interests", a: 0, b: 10, fade: 0, crop: [638, 0, 1440, 695], shadow: false, from: [1030, 340, 1.12], to: [1030, 590, 1.4],
      rings: [{ x: 646, y: 562, w: 520, h: 44, a: 1.0, b: 2.2 }, { x: 640, y: 611, w: 772, h: 34, a: 2.2, b: 4.0 }, { x: 640, y: 645, w: 772, h: 34, a: 3.8, b: 6.0 }] },
  ]);
  const p = pill(root, "An interest profile, built from clicks.", 0.8, 7.6);
  return (T, t) => { sh(T, t); p(t); };
});

// ---------------------------------------------------------------- S17 · email and push, split screen
// The manager's linen app on the left, the developer's dark editor on the right (the push provider file). No label about the provider.
defScene("S17", "light", 0, (root, s) => {
  whoosh(s.start - 1.5, 0.5);                                             // the swell into the next act
  const left = mk("div", "abs", root, { left: 0, top: 0, width: "950px", height: "1080px", overflow: "hidden", background: LINEN });
  const mkSide = (id, a, b, o) => {
    const L = layer(left, id, { shadow: false });
    if (o.crop) crop(L, ...o.crop);
    const rings = (o.rings || []).map(r => Object.assign({}, r, { el: ring(L, r.x, r.y, r.w, r.h) }));
    return Object.assign({}, o, { id, a, b, L, rings });   // the made rings replace the specs in o
  };
  const sides = [
    // the campaign page: two variants of one campaign, each a summary (the "New blank variant" card below is cropped)
    mkSide("c35-campaign-two-variants", 0, 3.7, { crop: [0, 0, 1440, 665], from: [1020, 290, 0.95], to: [1020, 350, 0.95],
      rings: [{ x: 636, y: 54, w: 780, h: 250, a: 0.7, b: 2.2 }, { x: 636, y: 468, w: 780, h: 182, a: 2.3, b: 3.7 }] }),
    // the push editor with its one module, Notification [Record]
    mkSide("c36-push-editor", 3.5, 7.0, { from: [720, 405, 0.66], to: [720, 405, 0.7], rings: [{ x: 243, y: 82, w: 362, h: 94, a: 3.9, b: 7.0 }] }),
    // the sheet "Preview of Push": the table of fields without its image row (an address of the development machine)
    mkSide("c37-push-preview", 6.8, 12, { crop: [530, 398, 1330, 496], from: [930, 447, 0.84], to: [930, 447, 0.88] }),
  ];
  const right = mk("div", "abs", root, { left: "970px", top: 0, width: "950px", height: "1080px", background: "#14110f" });
  mk("div", "abs", root, { left: "950px", top: 0, width: "20px", height: "1080px", background: "#cfc5b5" });
  const code = codePane(right, "python", D.code["backend/app/delivery/providers/example_push_provider.py"].text, { x: 20, y: 150, r: 10, b: 120, fs: 22, from: 17 });
  const lab = text(right, "example_push_provider.py", { left: "40px", top: "60px", font: "500 30px var(--mono)", color: DACC });
  return (T, t) => {
    sides.forEach(sd => {
      const vis = t >= sd.a && t < sd.b + 0.4;
      sd.L.wrap.style.display = vis ? "block" : "none";
      if (!vis) return;
      sd.L.wrap.style.opacity = sd.a === 0 ? 1 : ease(t, sd.a, sd.a + 0.35);
      const k = ease(t, sd.a, sd.b), f = sd.from, e = sd.to;
      cam(sd.L, lerp(f[0], e[0], k), lerp(f[1], e[1], k), lerp(f[2], e[2], k), 475, 540, false);
      for (const r of sd.rings) r.el.set(ease(t, r.a, r.a + 0.25) * (1 - ease(t, r.b, r.b + 0.25)));
    });
    code.reveal(clamp((t - 0.4) / 2.6, 0, 1) * code.n);
    code.mark(19, 19, t > 4.0 && t < 7.5);                                  // channels = frozenset({"push"})
  };
});

// ---------------------------------------------------------------- S18 · everything else, in one breath
defScene("S18", "light", 0, (root, s) => {
  // ten full screens, no camera and no crop; each starts on its word, and the five after "All in one place" share that phrase
  const A = ["Audiences", "Brands", "Roles", "Consent", "A record of who did what"].map(p => say("S18", p) - s.start - 0.07);
  const tail = say("S18", "All in one place") - s.start - 0.07;
  const ids = ["c40b-audiences-screen", "c42-brand-profile", "c44-roles-list", "c41-recipients-list", "c38-approvals-history",
    "c39-monitoring", "c01-deliveries-list", "c43-personalisation", "c45-integration-matrix", "c31-ai-prompts-list"];
  const starts = [...A, ...[0, 1, 2, 3, 4].map(k => tail + k * 0.62)];
  return shotScene(root, s, ids.map((id, i) => ({ id, a: i ? starts[i] : 0, b: i + 1 < ids.length ? starts[i + 1] : 10, fade: 0, hold: 0, shadow: false, from: [720, 405, 1.0], to: [720, 405, 1.0], lin: true })), null, false, true);
});
