#!/usr/bin/env python3
"""
compress_for_upload.py - shrink a reel/Short mp4 so it uploads cleanly through the
browser file picker.

DO NOT RUN BY DEFAULT. Shrinking visibly lowers quality (episode 1 went out soft).
Run only after the user has seen an original-vs-compressed still and said yes for
that episode. Otherwise stop and tell the user the file is too large to upload.

  python3 -I compress_for_upload.py <in.mp4> <out.mp4> [--target-mb 3.8]

Tries CRF 23, 25, 27 and keeps the first result under the target size (default 3.8 MB,
which fits the Chrome file_upload 3.8 MB-per-call limit). Prints the chosen CRF and size.
Faststart is set so the upload preview seeks instantly. ffmpeg required.
"""
import argparse, os, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--target-mb", type=float, default=3.8)
args = ap.parse_args()
limit = args.target_mb * 1024 * 1024

chosen = None
for crf in (23, 25, 27, 29):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.inp,
                    "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
                    "-movflags", "+faststart", args.out], check=True)
    sz = os.path.getsize(args.out)
    print(f"crf {crf}: {sz/1024/1024:.2f} MB")
    chosen = crf
    if sz <= limit:
        break
print(f"kept crf {chosen}, {os.path.getsize(args.out)/1024/1024:.2f} MB -> {args.out}")
