"""Where the narration is read in more than one piece (takes), in one place: narrate_tts.py reads the takes, mix_eleven.py
places them and render/captions.py cuts the captions from them, so they cannot disagree about it.

SPLIT: the seconds into the scene at which each take starts. Changed 2026-10-18, after Diede's feedback: S01 is the three
statements, then the question (the third hit lands on it); S08 is one take per sentence, each on its screen; S20 is two
sentences, two sentences, then the invitation. Moved the same day after the Eleven v3 audition: v3 pauses between sentences,
so S01's statements take about 7 s and its question starts at 8.9 (was 7.3); S08's "Up to a limit you set" starts at 18.1
(was 17.6), when the limit card is on screen; S19's third line starts at 4.3 (was 4.0), because v3 reads "Change it with a
file." in 1.7 s, which left no breath before it. score.py (the synthetic fallback) still has the old anchors.
GROUPS: sentences per take, where a take holds more than one; a "?" ends a sentence too.
"""
import re

SPLIT = {"S01": (1.2, 8.9), "S08": (0.8, 6.2, 15.4, 18.1, 22.9), "S19": (0.4, 2.2, 4.3), "S20": (0.8, 8.0, 13.2)}
GROUPS = {"S01": (3, 1), "S20": (2, 2, 2)}

TAG = re.compile(r"\[[^\]]*\]\s*")      # an ElevenLabs audio tag such as "[curious] "; not part of the wording


def plain(s):
    """The wording without its audio tags: for word counts, captions and the neighbouring-line context."""
    return TAG.sub("", s).strip()


def sentences(line):
    """A line cut after every full stop and question mark."""
    return [x.strip() for x in re.split(r"(?<=[.?])\s+", line) if x.strip()]


def takes(sid, line):
    """The scene's line as one text per take (tags are kept if the line has them); a scene read in one piece has one."""
    if sid not in SPLIT:
        return [line]
    sents = sentences(line)
    if sid in GROUPS:
        grouped, i = [], 0
        for n in GROUPS[sid]:
            grouped.append(" ".join(sents[i:i + n]))
            i += n
        assert i == len(sents), f"{sid}: {len(sents)} sentences, groups {GROUPS[sid]}"
        sents = grouped
    assert len(sents) == len(SPLIT[sid]), f"{sid}: {len(sents)} takes for {len(SPLIT[sid])} anchors"
    return sents
