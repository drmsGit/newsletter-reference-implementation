// Where the mix puts its ticks, hits and whooshes: the scenes announce them (a cursor press, a landing file, a cut into the dark).
//   node ticks.mjs  ->  data/ticks.json   {ticks, hits: [[second, gain]], whooshes: [[second, gain]]}
// Then:  TICKS_JSON=data/ticks.json python3 ../animatic/tools/mix_eleven.py <narration wav44> <music> <sfx> out/mix-ticks
import { chromium } from "playwright";
import fs from "node:fs";
import { serve } from "./serve.mjs";

const { server, url } = await serve();
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto(url + "?caps=0");
await page.evaluate(() => window.__ready);
const { raw, hits, whooshes } = await page.evaluate(() => ({ raw: EVENTS.slice(), hits: HITS.slice(), whooshes: WHOOSH.slice() }));
await browser.close(); server.close();
const sorted = [...new Set(raw.map(t => Math.round(t * 100) / 100))].sort((a, b) => a - b);
const ticks = [];
for (const t of sorted) {
  if (t < 14 || t > 285) continue;                                     // the hook has drone and hits only
  if (ticks.length && t - ticks[ticks.length - 1] < 0.4) continue;     // one tick for a press and its cut
  if (hits.some(([h]) => Math.abs(h - t) < 0.3)) continue;             // a low hit already marks this moment
  ticks.push(t);
}
hits.sort((a, b) => a[0] - b[0]);
fs.writeFileSync("data/ticks.json", JSON.stringify({ ticks, hits, whooshes }, null, 1));
console.log(ticks.length, "ticks,", hits.length, "hits,", whooshes.length, "whooshes");
