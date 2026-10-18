"use strict";
// The three lines (S19) and the end card (S20). Rebuilt 2026-10-18 for the new cut: the screens follow the voice (D.sents).

// S19: one word at a time, large, left-aligned, on the voice. The narration says "See what it does. Change it with a file. Keep the
// core."; the burned-in captions carry those promises, the screen carries the three complaints they answer.
defScene("S19", "light", 0, (root, s) => {
  const ss = sents("S19");
  hit(ss[2].t0, 1.0);                                                    // the swell peaks on the third line and cuts to silence
  const lines = ["Transparency.", "Customisation.", "Vendor neutral."].map((str, i) =>
    text(root, str, { left: "230px", top: (200 + i * 205) + "px", font: "650 138px var(--font)", color: i === 2 ? PET : INK, letterSpacing: "-.02em", whiteSpace: "nowrap", opacity: 0 }));
  return T => {
    lines.forEach((e, i) => {
      const a = ss[i].t0 - 0.05, k = ease(T, a, a + 0.4);
      e.style.opacity = k; e.style.transform = `translateY(${(1 - k) * 26}px)`;
    });
  };
});

// S20: three screens on linen, one idea each. No product name and no logo; the author and one address on the last.
defScene("S20", "light", 0, (root, s) => {
  const ss = sents("S20");
  const scr = [0, 1, 2].map(() => mk("div", "abs", root, { left: 0, top: 0, width: "1920px", height: "1080px", opacity: 0 }));
  const centred = (parent, str, top, css) => text(parent, str, Object.assign({ left: 0, right: 0, top, textAlign: "center", opacity: 0 }, css));
  // (1) the tagline and, right under it, "Always adapting to your business."
  const tag = centred(scr[0], "Building a communication system you control.", "404px", { font: "650 78px var(--font)", color: INK, letterSpacing: "-.015em" });
  const adapt = centred(scr[0], "Always adapting to your business.", "532px", { font: "500 54px var(--font)", color: PET });
  // (2) "A playbook. Working code."
  const pb = centred(scr[1], "A playbook.", "372px", { font: "650 116px var(--font)", color: INK, letterSpacing: "-.02em" });
  const wc = centred(scr[1], "Working code.", "520px", { font: "650 116px var(--font)", color: INK, letterSpacing: "-.02em" });
  // (3) the invitation, the author, the address, the small print
  const int = centred(scr[2], "Interested?", "330px", { font: "650 112px var(--font)", color: INK, letterSpacing: "-.02em" });
  const talk = centred(scr[2], "Let's talk.", "468px", { font: "650 112px var(--font)", color: PET, letterSpacing: "-.02em" });
  const by = centred(scr[2], "By Diede Slembrouck", "650px", { font: "500 36px var(--font)", color: MUTED, letterSpacing: ".04em" });
  const addr = centred(scr[2], "linkedin.com/in/diede-slembrouck", "716px", { font: "500 40px var(--mono)", color: PET });
  const small = centred(scr[2], "A local proof of concept. Email and push built. Demo data is fictional.", "1004px", { font: "400 25px var(--font)", color: MUTED });
  const t2 = ss[2].t0, t3 = ss[4].t0;                                    // the second and third take start the second and third screen
  const win = (T, a, b) => fadeWin(T, a, b, 0.45, 0.45);
  return T => {
    scr[0].style.opacity = win(T, s.start - 1, t2 - 0.5);
    scr[1].style.opacity = win(T, t2 - 0.2, t3 - 0.5);
    scr[2].style.opacity = ease(T, t3 - 0.25, t3 + 0.25);
    const e = (el, a, d = 0.5, dy = 14) => { const k = ease(T, a, a + d); el.style.opacity = k; el.style.transform = `translateY(${(1 - k) * dy}px)`; };
    e(tag, ss[0].t0 - 0.1, 0.7); e(adapt, ss[1].t0 - 0.1, 0.6);
    e(pb, ss[2].t0 - 0.05); e(wc, ss[3].t0 - 0.05);
    e(int, ss[4].t0 - 0.05); e(talk, ss[5].t0 - 0.05);
    e(by, ss[5].t1 + 0.35, 0.6, 8); e(addr, ss[5].t1 + 0.9, 0.6, 8); e(small, ss[5].t1 + 0.9, 0.6, 0);
  };
});
