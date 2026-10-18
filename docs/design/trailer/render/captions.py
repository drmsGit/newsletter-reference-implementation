"""Cut the burned-in captions and the sentence times from the narration as it was placed.

  python3 captions.py <narration wav44 dir>        (needs numpy: the Kokoro venv's python will do)

Reads STORYBOARD.md (the scenes and their narration line A), VOICEOVER.md (to prove the two agree once the audio tags are
removed: the captions must be word for word what is read), data/placed.json (where each take starts, from mix_eleven.py)
and the takes' own audio. Writes data/captions.srt and data/sentences.json.

A take holds one or more sentences. Where it holds more than one, each sentence boundary is snapped to the pause the voice
really made (the longest silences, matched to where the characters say the boundary should be); where no pause fits, the
take is cut in proportion to its characters, as the first animatic did. Nothing here is hand-typed timing.
"""
import itertools
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TRAILER = HERE.parent
sys.path.insert(0, str(TRAILER / "animatic/tools"))
from takes import SPLIT, plain as untag, sentences, takes  # noqa: E402

NAR = Path(sys.argv[1])
DATA = HERE / "data"


def secs(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def md_plain(s):
    s = re.sub(r"\[\[([^\]|]+)[^\]]*\]\]", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"\1", s)


sb = (TRAILER / "STORYBOARD.md").read_text(encoding="utf-8")
scenes, cur = [], None
for line in sb.splitlines():
    m = re.match(r"### (S\d\d[a-z]?) · (\d+:\d\d) to (\d+:\d\d) ·", line)
    if m:
        cur = {"id": m.group(1), "start": secs(m.group(2)), "end": secs(m.group(3))}
        scenes.append(cur)
        continue
    m = re.match(r"- \*\*A\.\*\* (.*)", line)
    if m and cur is not None and "A" not in cur:
        cur["A"] = md_plain(m.group(1)).strip()

vo = (TRAILER / "VOICEOVER.md").read_text(encoding="utf-8")
pat = r"\*\*(S\d\d[a-z]?)\*\* \[[^\]]*\]\n([^\n]+)"
spoken = {m.group(1): untag(m.group(2)) for m in re.finditer(pat, vo.split("## Script A")[1].split("## Script B")[0])}
for sc in scenes:
    assert sc["A"] == spoken[sc["id"]], f"{sc['id']}: the storyboard's narration is not what VOICEOVER.md reads\n  {sc['A']}\n  {spoken[sc['id']]}"

pj = json.loads((DATA / "placed.json").read_text(encoding="utf-8"))
placed, parts = pj["placed"], pj.get("parts", {})


def read_wav(path):
    with wave.open(str(path)) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
        if w.getnchannels() > 1:
            a = a.reshape(-1, w.getnchannels())[:, 0]
    return a, sr


def speech_and_gaps(a, sr, thr=0.012, min_gap=0.1):
    """(first speech second, last speech second, [(gap start, gap end)]) of one take."""
    h = int(0.01 * sr)
    env = np.array([np.sqrt(np.mean(a[i:i + h] ** 2)) for i in range(0, len(a) - h, h)])
    on = np.where(env > thr)[0]
    t0, t1 = on[0] / 100.0, (on[-1] + 1) / 100.0
    gaps, run = [], None
    for i in range(on[0], on[-1] + 1):
        if env[i] <= thr:
            run = i if run is None else run
        elif run is not None:
            if (i - run) / 100.0 >= min_gap:
                gaps.append((run / 100.0, i / 100.0))
            run = None
    return t0, t1, gaps


def snap(sents, t0, t1, gaps):
    """Boundaries between the sentences of one take as [(end of sentence i, start of sentence i+1)], and how it was found."""
    k = len(sents)
    if k == 1:
        return [], "single"
    chars = np.cumsum([len(s) for s in sents])
    expect = [t0 + (t1 - t0) * chars[j] / chars[-1] for j in range(k - 1)]
    best, best_score = None, -1e9
    for combo in itertools.combinations(range(len(gaps)), k - 1):
        score = 0.0
        for j, g in enumerate(combo):
            mid = (gaps[g][0] + gaps[g][1]) / 2
            score += (gaps[g][1] - gaps[g][0]) - 0.15 * abs(mid - expect[j])
        if score > best_score:
            best, best_score = combo, score
    need = 0.25 if k <= 3 else 0.1          # a list of short sentences ("Audiences. Brands. Roles.") has short pauses
    if best is not None and all(gaps[g][1] - gaps[g][0] >= need and abs((gaps[g][0] + gaps[g][1]) / 2 - expect[j]) <= max(1.2, 0.25 * (t1 - t0))
                                for j, g in enumerate(best)):
        return [gaps[g] for g in best], "snapped"
    return [(e - 0.05, e + 0.05) for e in expect], "proportional"


def srt_time(x):
    h, r = divmod(x, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def wrap(t):
    if len(t) <= 42:
        return t
    mid = len(t) // 2
    sp = min((m.start() for m in re.finditer(" ", t)), key=lambda k: abs(k - mid))
    return t[:sp] + "\n" + t[sp + 1:]


cues, sents_out, report = [], {}, []
for sc in scenes:
    sid = sc["id"]
    texts = takes(sid, sc["A"])
    where = [tuple(p) for p in parts[sid]] if sid in SPLIT else [tuple(placed[sid])]
    assert len(texts) == len(where), f"{sid}: {len(texts)} takes, {len(where)} placed"
    sents_out[sid] = []
    for i, (txt, (st, du)) in enumerate(zip(texts, where)):
        wav = NAR / (f"{sid}_{i + 1}.wav" if sid in SPLIT else f"{sid}.wav")
        a, sr = read_wav(wav)
        t0, t1, gaps = speech_and_gaps(a, sr)
        ss = sentences(txt)
        bounds, how = snap(ss, t0, t1, gaps)
        report.append((sid if sid not in SPLIT else f"{sid}_{i + 1}", len(ss), how))
        edges = [t0] + [x for b in bounds for x in b] + [t1]       # sentence i runs edges[2i] .. edges[2i+1]
        for j, s in enumerate(ss):
            a0, b0 = st + edges[2 * j], st + edges[2 * j + 1]
            sents_out[sid].append({"text": s, "t0": round(a0, 3), "t1": round(b0, 3), "take": i})
# cues: a long sentence is cut at the comma nearest its middle, in proportion to its characters
for sid, ss in sents_out.items():
    for n, s in enumerate(ss):
        pieces = [s["text"]]
        if len(s["text"]) > 74 and "," in s["text"]:
            mid = len(s["text"]) // 2
            cut = min((m.start() for m in re.finditer(r",\s", s["text"])), key=lambda k: abs(k - mid))
            pieces = [s["text"][:cut + 1].strip(), s["text"][cut + 1:].strip()]
        tot = sum(len(p) for p in pieces)
        acc = 0
        for p in pieces:
            a0 = s["t0"] + (s["t1"] - s["t0"]) * acc / tot
            acc += len(p)
            b0 = s["t0"] + (s["t1"] - s["t0"]) * acc / tot
            cues.append({"s": a0, "e": b0, "t": p})
cues.sort(key=lambda c: c["s"])
for i, c in enumerate(cues):                  # read time: at least 1.2 s where there is room, never into the next cue
    nxt = cues[i + 1]["s"] - 0.05 if i + 1 < len(cues) else c["e"] + 1.2
    c["e"] = max(c["e"] - 0.05, min(c["s"] + 1.2, nxt))
    c["e"] = min(c["e"], nxt)
(DATA / "captions.srt").write_text("\n".join(f"{i + 1}\n{srt_time(c['s'])} --> {srt_time(c['e'])}\n{wrap(c['t'])}\n" for i, c in enumerate(cues)), encoding="utf-8")
(DATA / "sentences.json").write_text(json.dumps(sents_out, ensure_ascii=False, indent=1), encoding="utf-8")
weak = [r for r in report if r[1] > 1 and r[2] != "snapped"]
print(f"{len(cues)} cues, {sum(len(v) for v in sents_out.values())} sentences; takes with several sentences: "
      f"{sum(1 for r in report if r[1] > 1)} (snapped to real pauses: {sum(1 for r in report if r[1] > 1 and r[2] == 'snapped')})")
if weak:
    print("cut in proportion (no pause fitted):", ", ".join(f"{r[0]} ({r[1]} sentences)" for r in weak))
