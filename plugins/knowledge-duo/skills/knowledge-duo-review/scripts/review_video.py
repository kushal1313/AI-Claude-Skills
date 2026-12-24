#!/usr/bin/env python3
"""
review_video.py - read-only QC on a finished reel/Short mp4. Prints findings and a
contact sheet so a reviewer can eyeball shot-matching and camera clipping.

  python3 -I review_video.py <video.mp4> [--sheet sheet.jpg] [--cols 8]

Checks:
  - duration (flags > 50 s)
  - integrated loudness (flags outside -15.5 .. -13 LUFS; target ~-14)
  - black / near-black frames via ffmpeg blackdetect AND a mean-brightness scan
    (the camera passing through a wall shows up as a dark frame mid-shot)
  - writes a labelled contact sheet (one frame per ~1.5 s) to --sheet
  - bottom safe area: flags bright pixels below y = 1620/1920 (captions must stay above
    the bottom 300 px so Instagram's buttons never cover them)
Then the reviewer visually confirms: each card matches its line, no card shows an answer
before the voice says it, captions readable, characters not covered, cover readable. numpy, opencv (cv2), Pillow, ffmpeg.
"""
import argparse, os, re, subprocess, tempfile
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--sheet", default="review_sheet.jpg")
ap.add_argument("--cols", type=int, default=8)
args = ap.parse_args()

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
    "format=duration", "-of", "csv=p=0", args.video],
    capture_output=True, text=True).stdout.strip() or 0)

eb = subprocess.run(["ffmpeg", "-nostats", "-i", args.video, "-af", "ebur128",
    "-f", "null", "-"], capture_output=True, text=True).stderr
Lm = re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)
L = float(Lm[-1]) if Lm else 0.0

bd = subprocess.run(["ffmpeg", "-nostats", "-i", args.video, "-vf",
    "blackdetect=d=0.05:pix_th=0.06", "-f", "null", "-"],
    capture_output=True, text=True).stderr
black = re.findall(r"black_start:([\d.]+)", bd)

# frame brightness scan + contact sheet
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", args.video, "-vf", "fps=8",
        "-q:v", "4", os.path.join(td, "%04d.jpg")], check=True)
    fs = sorted(os.listdir(td))
    dark = []; low = []
    for n, f in enumerate(fs):
        im = cv2.imread(os.path.join(td, f))
        if im is not None and im.mean() < 14:
            dark.append(round(n / 8, 2))
        if im is not None:
            hh = im.shape[0]
            if (im[int(hh * 1620 / 1920):].max(axis=2) > 170).mean() > 0.004:
                low.append(round(n / 8, 2))
    # sheet: one every ~1.5 s
    step = max(1, int(1.5 * 8))
    picks = fs[::step]
    ims = [Image.open(os.path.join(td, f)).convert("RGB").resize((180, 320)) for f in picks]
    cols = args.cols
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (180 * cols, (320 + 22) * rows), (18, 18, 22))
    d = ImageDraw.Draw(S); fnt = ImageFont.truetype(FONT, 14)
    for i, im in enumerate(ims):
        x, y = (i % cols) * 180, (i // cols) * (320 + 22)
        S.paste(im, (x, y))
        d.text((x + 4, y + 320 + 3), f"{i*step/8:.1f}s", fill="yellow", font=fnt)
    S.save(args.sheet, quality=88)

print(f"duration: {dur:.1f}s")
print(f"loudness: {L:.1f} LUFS")
print(f"blackdetect starts: {black or 'none'}")
print(f"near-black frames (mean<14): {dark or 'none'}")
print(f"content in bottom 300 px at: {low[:8] or 'none'}")
print(f"contact sheet: {args.sheet}")
print("\nVERDICT:")
if dur > 50:
    print(f"  - long ({dur:.0f}s); aim for 30-45s")
if not (-15.5 <= L <= -13):
    print(f"  - loudness {L:.1f} LUFS outside -15.5..-13 (target ~-14)")
if black or dark:
    print(f"  - dark/black frames at {sorted(set(black and [float(b) for b in black] or []) | set(dark))}"
          f" - check the render")
if low:
    print(f"  - something is drawn in the bottom 300 px at {low[:5]} s; Instagram buttons will cover it")
if dur <= 50 and -15.5 <= L <= -13 and not black and not dark:
    print("  no automatic issues. Now look at the sheet: card matches line, no early reveals,"
          " captions readable, cover readable.")
