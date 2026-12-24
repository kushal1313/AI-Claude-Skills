#!/usr/bin/env python3
"""hookscore.py - quick 5-property panel for candidate opening lines.

  python3 -I hookscore.py hooks.json          # [{"id":"A","family":"number-gap","text":"...","title":"..."}]
  python3 -I hookscore.py --hook "India మొత్తం ఒకేసారి jump చేస్తే… భూకంపం వస్తుందా?"

Scores each hook 0-2 on five properties (max 10):
  speed      short enough to say in about 3 seconds
  gap        leaves a question open (a '?', a pause, or a contradiction word)
  specific   has a number, a named place or a concrete thing
  viewer     about the viewer or their world (you / your / our, or a place they know)
  clean      starts on the idea itself: no greeting, no 'today', no channel name
It separates clearly weak hooks from workable ones. It does NOT predict which good hook
wins; only trial reels and real views can do that. A low score means rewrite; a high
score is not a promise.
"""
import argparse, json, re

CPS = 13.5
GREET = ["hello", "hi ", "hey ", "welcome", "నమస్కారం", "నమస్తే", "హాయ్", "హలో", "ఈ రోజు", "ఈరోజు", "ఈ video", "friends", "knowledgeduo"]
VIEWER = ["మీ", "మీరు", "మీకు", "నువ్వు", "నీ", "నీకు", "మన", "మనం", "మనకి"]
CONTRA = ["కానీ", "అయినా", "కాదు", "నిజంగా", "నిజమా", "ఎందుకు", "ఎలా", "ఎంత", "ఏమవుతుంది", "ఏమైంది"]
NUMW = ["ఒక", "రెండు", "మూడు", "నాలుగు", "ఐదు", "పది", "వంద", "వేల", "లక్ష", "కోట్ల", "కోట్లు", "zero", "one", "ten", "hundred", "thousand", "million", "crore", "lakh", "percent"]
PLACES = ["india", "tirupati", "hyderabad", "andhra", "telangana", "vizag", "vijayawada", "amaravati", "earth", "moon", "mars", "sun", "భూమి", "చంద్రుడు", "సూర్యుడు"]


def score(text):
    low = text.lower().strip()
    sec = len(re.sub(r"\s", "", text)) / CPS + 0.38 * text.count("…") + 0.25
    words = len(text.split())
    speed = 2 if sec <= 3.0 else 1 if sec <= 4.0 else 0
    gap = min(2, ("?" in text) + ("…" in text or "..." in text) + any(c in text for c in CONTRA))
    specific = min(2, bool(re.search(r"\d", text)) + any(n in low for n in NUMW) + bool(re.search(r"[A-Z][a-z]+", text)))
    viewer = min(2, 2 * any(v in text.split() for v in VIEWER) + any(p in low for p in PLACES))
    clean = 0 if any(low.startswith(g) for g in GREET) else 2
    return dict(speed=speed, gap=gap, specific=specific, viewer=viewer, clean=clean,
                total=speed + gap + specific + viewer + clean, sec=round(sec, 1), words=words)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?"); ap.add_argument("--hook")
    a = ap.parse_args()
    hooks = [{"id": "-", "family": "", "text": a.hook}] if a.hook else json.load(open(a.file, encoding="utf-8"))
    rows = [(h, score(h["text"])) for h in hooks]
    rows.sort(key=lambda r: -r[1]["total"])
    print(f"{'id':>3} {'tot':>3}  spd gap spc you cln  {'sec':>4}  family / text")
    for h, s in rows:
        print(f"{h.get('id', ''):>3} {s['total']:>3}   {s['speed']}   {s['gap']}   {s['specific']}   {s['viewer']}   {s['clean']}   {s['sec']:>4}  [{h.get('family', '')}] {h['text']}")
    fams = [h.get("family", "") for h, _ in rows[:3]]
    if len(set(fams)) < len(fams):
        print("\nNOTE: the top 3 share a hook family. Trial reels learn more when each variant is a different family.")
    print("\nBelow 6: rewrite. 6-7: usable. 8+: strong on paper. Pick the top 3 from DIFFERENT families; only views decide the winner.")


if __name__ == "__main__":
    main()
