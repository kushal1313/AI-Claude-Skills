#!/usr/bin/env python3
"""
level_voice.py - analyse + level Gemini TTS lines for a KnowledgeDuo episode,
and build a preview track to listen to.

Run with -I so a planted module can't be imported from the cwd:
  python3 -I level_voice.py --src <staged_voice_dir> --out <out_dir> \
      --ids 1,2,3,4,5,6,7,8,9,10,11,12 \
      --yt  1,2,3,4,5,6,7,8,9,10,11,12 \
      --name ep001_preview

For each id it reads <src>/<id>.wav, prints a one-line report
(duration, median f0, fraction of voiced frames above 200 Hz, LUFS, long gaps),
then writes a levelled mono 44.1k wav to <out>/<id>.wav and records its new
duration in <out>/durations.json. With --yt/--ig/--name it concatenates the
levelled lines (0.3 s of silence between them) into <out>/<name>_YT.wav and
<out>/<name>_IG.wav for you to listen to.

What the report flags:
  - LUFS spread  -> lines that are much quieter/louder than the rest
  - f0 "hi>200"  -> a high fraction means a shrill / over-excited take
  - gaps         -> pauses > 0.35 s inside a line (often a cut-off or stall)
These are the only checks a text model can make. It CANNOT hear pronunciation,
so the human still confirms names and English words by ear (see SKILL.md).

Dependencies: numpy, soundfile, ffmpeg (all preinstalled in the workspace).
"""
import argparse, json, os, re, subprocess
import numpy as np
import soundfile as sf


def median_f0(x, sr):
    fr = int(0.04 * sr)
    ps = []
    for i in range(0, len(x) - fr, fr // 2):
        s = x[i:i + fr]
        if np.sqrt((s ** 2).mean()) < 0.03:
            continue
        c = np.correlate(s, s, "full")[fr - 1:]
        lo, hi = int(sr / 400), int(sr / 60)
        k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.5 * c[0]:
            ps.append(sr / k)
    p = np.array(ps) if ps else np.array([0.0])
    return p


def lufs(path):
    out = subprocess.run(
        ["ffmpeg", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
    return float(m[-1]) if m else 0.0


def gaps(x, sr, thresh=0.35):
    e = np.convolve(np.abs(x), np.ones(480) / 480, "same") < 0.01
    run, g = 0, []
    for j, v in enumerate(e):
        if v:
            run += 1
        else:
            if run / sr > thresh and j > run:
                g.append(round(run / sr, 2))
            run = 0
    return g


def level(src, dst, L, target):
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af",
         f"highpass=f=80,volume={target - L:.2f}dB,"
         "alimiter=limit=0.89:attack=2:release=50,aresample=44100",
         "-ac", "1", "-c:a", "pcm_s16le", dst], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", required=True, help="comma list of line ids")
    ap.add_argument("--target", type=float, default=-16.0, help="LUFS target")
    ap.add_argument("--voices", default="", help="lines.json: also report whether the two characters stay apart in pitch")
    ap.add_argument("--yt", default="", help="comma list of ids for the YT preview")
    ap.add_argument("--ig", default="", help="comma list of ids for the IG preview")
    ap.add_argument("--name", default="preview", help="preview filename prefix")
    ap.add_argument("--gap", type=float, default=0.3, help="silence between preview lines")
    args = ap.parse_args()

    ids = [i for i in args.ids.split(",") if i]
    os.makedirs(args.out, exist_ok=True)
    dur = {}
    print(f"{'id':>4}  {'sec':>5}  {'f0':>4}  hi>200  {'LUFS':>6}  gaps")
    for i in ids:
        s = os.path.join(args.src, f"{i}.wav")
        x, sr = sf.read(s)
        if x.ndim > 1:
            x = x.mean(1)
        p = median_f0(x, sr)
        L = lufs(s)
        g = gaps(x, sr)
        print(f"{i:>4}  {len(x)/sr:5.2f}  {np.median(p):4.0f}  "
              f"{(p > 200).mean():5.2f}  {L:6.1f}  {g}")
        d = os.path.join(args.out, f"{i}.wav")
        level(s, d, L, args.target)
        y, _ = sf.read(d)
        dur[i] = round(len(y) / 44100, 3)
    json.dump(dur, open(os.path.join(args.out, "durations.json"), "w"), indent=1)
    if args.voices:
        who = {l["id"]: l.get("who", "?") for l in json.load(open(args.voices, encoding="utf-8"))["lines"]}
        med = {}
        for i in ids:
            x, sr = sf.read(os.path.join(args.src, f"{i}.wav"))
            if x.ndim > 1:
                x = x.mean(1)
            med.setdefault(who.get(i, "?"), []).append(float(np.median(median_f0(x, sr))))
        avg = {k: round(float(np.mean(v))) for k, v in med.items()}
        print("median pitch by character:", avg)
        if len(avg) == 2 and abs(list(avg.values())[0] - list(avg.values())[1]) < 35:
            print("  WARNING: the two voices are close in pitch; viewers may not tell them apart. Audition another voice.")

    SR = 44100
    for tag, order in (("YT", args.yt), ("IG", args.ig)):
        order = [i for i in order.split(",") if i]
        if not order:
            continue
        parts = []
        for i in order:
            y, _ = sf.read(os.path.join(args.out, f"{i}.wav"))
            parts += [y, np.zeros(int(args.gap * SR))]
        sf.write(os.path.join(args.out, f"{args.name}_{tag}.wav"),
                 np.concatenate(parts), SR)
        print(f"wrote {args.name}_{tag}.wav  "
              f"({sum(dur[i] for i in order):.1f}s + gaps)")


if __name__ == "__main__":
    main()
