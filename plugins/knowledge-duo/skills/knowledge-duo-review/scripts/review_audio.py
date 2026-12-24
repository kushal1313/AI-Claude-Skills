#!/usr/bin/env python3
"""
review_audio.py - read-only QC on a set of voice lines. Makes no changes; prints a
report and a short verdict list. Run as an independent check (ideally a fresh reviewer
that didn't produce the audio).

  python3 -I review_audio.py --dir <voice_dir> --ids 1,2,3,4,5,6,7,8,9,10,11,12

Per line: duration, median f0, fraction voiced > 200 Hz, LUFS, long gaps. Then flags:
  - LUFS spread > 4 dB across lines (uneven loudness)
  - any line with half its voiced frames above the character's pitch_ceiling in
    characters.json (likely shrill / over-excited; the table still prints hi>200)
  - any gap > 0.5 s inside a line (possible cut-off or stall)
  - any line whose chars/second > 15 (likely rushed)  [needs --lines lines.json]
Cannot judge pronunciation (no audio model) - say so; the human confirms by ear.
numpy, soundfile, ffmpeg.
"""
import argparse, json, os, re, subprocess
import numpy as np
import soundfile as sf


def f0(x, sr):
    fr = int(0.04 * sr); ps = []
    for i in range(0, len(x) - fr, fr // 2):
        s = x[i:i + fr]
        if np.sqrt((s ** 2).mean()) < 0.03:
            continue
        c = np.correlate(s, s, "full")[fr - 1:]
        lo, hi = int(sr / 400), int(sr / 60)
        k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.5 * c[0]:
            ps.append(sr / k)
    return np.array(ps) if ps else np.array([0.0])


def lufs(p):
    o = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", o)
    return float(m[-1]) if m else 0.0


def gaps(x, sr, t=0.5):
    e = np.convolve(np.abs(x), np.ones(480) / 480, "same") < 0.01
    run, g = 0, []
    for j, v in enumerate(e):
        if v:
            run += 1
        else:
            if run / sr > t and j > run:
                g.append(round(run / sr, 2))
            run = 0
    return g


ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--ids", required=True)
ap.add_argument("--lines", help="optional lines.json for chars/sec (rushed) check")
args = ap.parse_args()
ids = [i for i in args.ids.split(",") if i]
textmap, ceil = {}, {}
if args.lines:
    HERE = os.path.dirname(os.path.abspath(__file__))
    cp = os.path.join(HERE, "..", "..", "knowledge-duo-video", "assets", "characters.json")
    chars = json.load(open(cp, encoding="utf-8"))["characters"] if os.path.exists(cp) else {}
    for l in json.load(open(args.lines, encoding="utf-8"))["lines"]:
        textmap[l["id"]] = re.sub(r"[\s,.!?…]", "", l["text"])
        ceil[l["id"]] = chars.get(l.get("who", ""), {}).get("pitch_ceiling", 200)

rows = []
print(f"{'id':>4}  {'sec':>5}  {'f0':>4}  hi>200  {'LUFS':>6}  gaps")
for i in ids:
    p = os.path.join(args.dir, f"{i}.wav")
    x, sr = sf.read(p)
    if x.ndim > 1:
        x = x.mean(1)
    pit = f0(x, sr); L = lufs(p); g = gaps(x, sr); d = len(x) / sr
    print(f"{i:>4}  {d:5.2f}  {np.median(pit):4.0f}  {(pit>200).mean():5.2f}  {L:6.1f}  {g}")
    rows.append((i, d, (pit > ceil.get(i, 200)).mean(), L, g))

Ls = [r[3] for r in rows]
print("\nVERDICT:")
issues = 0
if max(Ls) - min(Ls) > 4:
    print(f"  - loudness uneven: {min(Ls):.1f}..{max(Ls):.1f} LUFS (level before use)"); issues += 1
for i, d, hi, L, g in rows:
    if hi >= 0.5:
        print(f"  - line {i}: high pitch ({hi:.0%} above {ceil.get(i, 200)} Hz for this character) - may sound shrill"); issues += 1
    if g:
        print(f"  - line {i}: gap(s) {g} - check for cut-off"); issues += 1
    if i in textmap and d > 0 and len(textmap[i]) / d > 15:
        print(f"  - line {i}: ~{len(textmap[i])/d:.0f} chars/s - likely rushed"); issues += 1
if not issues:
    print("  no numeric issues. NOTE: pronunciation not checked - confirm names/English by ear.")
