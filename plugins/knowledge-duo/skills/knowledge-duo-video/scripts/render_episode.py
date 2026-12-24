#!/usr/bin/env python3
"""render_episode.py - draw one KnowledgeDuo episode (2D, two characters) and mux its audio.

  python3 -I render_episode.py --ep <episode_dir> --out <out.mp4>
        [--voice <dir with <id>.wav + durations.json>] [--variant B]
        [--music auto|none|<file.wav>] [--stills <dir>] [--cover <cover.jpg>] [--fps 30]

<episode_dir>/lines.json is the single source for script, voice and video (see the
knowledge-duo-script skill, references/episode-format.md). Characters and colours come from
../assets/characters.json, so renaming a character is a one-file change.

What it draws (1080x1920, everything inside the safe area: nothing below y=1620):
  progress line + chapter label + step count      (top)
  pinned title                                    (on screen from frame 0)
  two-column scoreboard                           (REAL SCIENCE / IMAGINATION, or CONFIRMED / NOT CONFIRMED)
  card stage: big number, icon, or versus card    (revealed only when the voice reaches it)
  two characters with mouth, blink, arm and bounce driven by the voice
  speaker-coloured caption chunks (2-4 words, one highlighted) + English subtitle

Without --voice it renders an ANIMATIC: silent, timed from text length, for checking the
look before any voice quota is spent. With --voice it lays the lines on the timeline,
adds a soft music bed and small sound effects, and normalises to -14 LUFS.
--stills writes one PNG per line (at its reveal) instead of relying on playback.

Needs: cairocffi (pip), Pillow with raqm, numpy, ffmpeg. Run with -I.
"""
import argparse, json, math, os, re, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
try:
    import cairocffi as cairo
except ImportError:
    import cairo

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
FONTS = os.path.join(ASSETS, "fonts")
W, H = 1080, 1920
SAFE_BOTTOM = 1620
SR = 44100
BG0, BG1 = (0.043, 0.059, 0.129), (0.075, 0.098, 0.208)
YELLOW, WHITE, INK = (1.0, 0.82, 0.25), (1, 1, 1), (0.05, 0.07, 0.14)
GREEN, PURPLE = (0.30, 0.90, 0.55), (0.72, 0.58, 1.0)
PANEL = (0.10, 0.13, 0.26)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


# ---------------------------------------------------------------- text sprites
_FONT, _SPRITE = {}, {}


def font(te, size, weight=800):
    k = (te, size, weight)
    if k not in _FONT:
        name = "BalooTammudu2-Te-800.ttf" if te else f"Poppins-{weight}.ttf"
        _FONT[k] = ImageFont.truetype(os.path.join(FONTS, name), size,
                                      layout_engine=ImageFont.Layout.RAQM)
    return _FONT[k]


def is_te(c):
    return "\u0c00" <= c <= "\u0c7f"


def runs(s):
    out = []
    for c in s:
        te = is_te(c)
        if c in " \u200c\u200d" and out:
            out[-1][1] += c
            continue
        if out and out[-1][0] == te:
            out[-1][1] += c
        else:
            out.append([te, c])
    return out


def measure(s, size, weight=800):
    return sum(font(te, size, weight).getlength(t) for te, t in runs(s))


def sprite(text, size, color=WHITE, hl=(), hl_color=YELLOW, max_w=None, weight=800):
    """Mixed Telugu/Latin text as a cairo surface. Words in hl get hl_color."""
    text = text.replace("\u20b9", "Rs ")   # the bundled Latin font has no rupee sign
    key = (text, size, color, tuple(hl), hl_color, max_w, weight)
    if key in _SPRITE:
        return _SPRITE[key]
    while max_w and size > 22 and measure(text, size, weight) > max_w:
        size -= 2
    w = int(measure(text, size, weight)) + 8
    asc, desc = int(size * 1.05), int(size * 0.50)
    img = Image.new("RGBA", (max(w, 4), asc + desc), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 4.0
    for word in re.split(r"(\s+)", text):
        bare = word.strip(" ,.!?…'\"")
        col = hl_color if bare and any(bare == h or bare.startswith(h) for h in hl) else color
        rgba = tuple(int(c * 255) for c in col) + (255,)
        for te, t in runs(word):
            f = font(te, size, weight)
            d.text((x, asc), t, font=f, fill=rgba, anchor="ls")
            x += f.getlength(t)
    a = np.array(img, dtype=np.float32)
    al = a[..., 3:4] / 255.0
    bgra = np.dstack([a[..., 2:3] * al, a[..., 1:2] * al, a[..., 0:1] * al, a[..., 3:4]]).astype(np.uint8)
    buf = bytearray(bgra.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, img.width, img.height, img.width * 4)
    _SPRITE[key] = (surf, img.width, img.height, buf, asc)
    return _SPRITE[key]


def put(ctx, sp, x, y, anchor="c", alpha=1.0, scale=1.0):
    """Draw a sprite; anchor c=centre, l=left, r=right (y is the vertical centre)."""
    surf, w, h = sp[0], sp[1], sp[2]
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale, scale)
    ox = {"c": -w / 2, "l": 0, "r": -w}[anchor]
    ctx.set_source_surface(surf, ox, -h / 2)
    ctx.paint_with_alpha(max(0.0, min(1.0, alpha)))
    ctx.restore()


# ---------------------------------------------------------------- drawing helpers
def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t, d=0.28):
    """0 -> overshoot -> 1 scale for a pop-in that starts at t=0."""
    if t <= 0:
        return 0.0
    if t >= d:
        return 1.0
    x = t / d
    return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


# ---------------------------------------------------------------- icons (drawn, no outside art)
def icon(ctx, name, cx, cy, s, t, col):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(s, s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if name == "earth":
        ctx.arc(0, 0, 120, 0, 2 * math.pi); ctx.set_source_rgb(0.20, 0.55, 0.95); ctx.fill()
        ctx.set_source_rgb(0.30, 0.82, 0.50)
        for (x, y, rx, ry) in ((-40, -35, 48, 36), (38, 20, 40, 52), (-55, 55, 30, 20), (30, -70, 26, 16)):
            ctx.save(); ctx.translate(x, y); ctx.scale(rx, ry); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.arc(0, 0, 120, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.25); ctx.set_line_width(8); ctx.stroke()
    elif name == "crowd":
        hop = abs(math.sin(t * 5.0)) * 26
        for row, n, y0, sc in ((0, 7, -60, 0.72), (1, 6, 0, 0.86), (2, 5, 70, 1.0)):
            for i in range(n):
                x = (i - (n - 1) / 2) * 62 * sc * 1.25
                y = y0 - hop * (1 if (i + row) % 2 == 0 else 0.6)
                shade = 0.55 + 0.15 * row
                ctx.set_source_rgb(col[0] * shade + 0.1, col[1] * shade + 0.1, col[2] * shade + 0.1)
                ctx.arc(x, y - 30 * sc, 17 * sc, 0, 2 * math.pi); ctx.fill()
                rrect(ctx, x - 20 * sc, y - 12 * sc, 40 * sc, 52 * sc, 16 * sc); ctx.fill()
    elif name == "quake":
        ctx.set_source_rgb(*col); ctx.set_line_width(10)
        ctx.move_to(-190, 0)
        for i in range(-190, 191, 10):
            amp = 95 * math.exp(-((i - 10) / 70.0) ** 2)
            ctx.line_to(i, math.sin(i * 0.33 + t * 9) * amp)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.25); ctx.set_line_width(4)
        ctx.move_to(-200, 0); ctx.line_to(200, 0); ctx.stroke()
    elif name == "atom":
        ctx.set_line_width(8)
        for k in range(3):
            ctx.save(); ctx.rotate(k * math.pi / 3 + t * 0.4); ctx.scale(1, 0.38)
            ctx.arc(0, 0, 125, 0, 2 * math.pi); ctx.restore()
            ctx.set_source_rgb(*col); ctx.stroke()
        ctx.arc(0, 0, 26, 0, 2 * math.pi); ctx.set_source_rgb(*YELLOW); ctx.fill()
    elif name == "chai":
        ctx.set_source_rgb(0.80, 0.84, 0.90)
        ctx.move_to(-62, -70); ctx.line_to(62, -70); ctx.line_to(46, 90); ctx.line_to(-46, 90); ctx.close_path(); ctx.fill()
        ctx.set_source_rgb(0.72, 0.45, 0.22)
        ctx.move_to(-56, -40); ctx.line_to(56, -40); ctx.line_to(46, 82); ctx.line_to(-46, 82); ctx.close_path(); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.75); ctx.set_line_width(8)
        for k in (-28, 0, 28):
            ctx.move_to(k, -95)
            ctx.curve_to(k + 18 * math.sin(t * 3 + k), -120, k - 18 * math.sin(t * 3 + k), -145, k, -170)
            ctx.stroke()
    elif name == "jam":
        for i, (x, y, c) in enumerate(((-150, -70, col), (0, -70, YELLOW), (150, -70, PURPLE),
                                       (-150, 40, YELLOW), (0, 40, PURPLE), (150, 40, col))):
            jig = math.sin(t * 8 + i) * 3
            ctx.set_source_rgb(*c); rrect(ctx, x - 58 + jig, y - 26, 116, 52, 16); ctx.fill()
            rrect(ctx, x - 34 + jig, y - 52, 68, 34, 12); ctx.fill()
            ctx.set_source_rgb(0.08, 0.09, 0.14)
            ctx.arc(x - 30 + jig, y + 28, 15, 0, 2 * math.pi); ctx.fill()
            ctx.arc(x + 30 + jig, y + 28, 15, 0, 2 * math.pi); ctx.fill()
    elif name == "rocket":
        ctx.rotate(-0.5); ctx.translate(0, -8 * math.sin(t * 6))
        ctx.set_source_rgb(0.93, 0.95, 1.0)
        ctx.move_to(0, -150); ctx.curve_to(60, -80, 55, 40, 45, 90); ctx.line_to(-45, 90)
        ctx.curve_to(-55, 40, -60, -80, 0, -150); ctx.fill()
        ctx.set_source_rgb(*col)
        ctx.move_to(-45, 40); ctx.line_to(-95, 110); ctx.line_to(-45, 90); ctx.fill()
        ctx.move_to(45, 40); ctx.line_to(95, 110); ctx.line_to(45, 90); ctx.fill()
        ctx.arc(0, -40, 24, 0, 2 * math.pi); ctx.set_source_rgb(0.20, 0.55, 0.95); ctx.fill()
        ctx.set_source_rgb(*YELLOW)
        ctx.move_to(-30, 92); ctx.line_to(0, 150 + 25 * abs(math.sin(t * 14))); ctx.line_to(30, 92); ctx.fill()
    elif name == "pin":
        b = abs(math.sin(t * 3)) * 18
        ctx.set_source_rgba(0, 0, 0, 0.35); ctx.save(); ctx.translate(0, 120); ctx.scale(1, 0.3)
        ctx.arc(0, 0, 60, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.translate(0, -b)
        ctx.set_source_rgb(*col)
        ctx.arc(0, -40, 80, math.pi * 0.85, math.pi * 2.15); ctx.line_to(0, 110); ctx.close_path(); ctx.fill()
        ctx.arc(0, -40, 30, 0, 2 * math.pi); ctx.set_source_rgb(*INK); ctx.fill()
    elif name == "factory":
        ctx.set_source_rgb(*col)
        ctx.move_to(-170, 100); ctx.line_to(-170, -10); ctx.line_to(-90, -60); ctx.line_to(-90, -10)
        ctx.line_to(-10, -60); ctx.line_to(-10, -10); ctx.line_to(70, -60); ctx.line_to(70, 100); ctx.close_path(); ctx.fill()
        rrect(ctx, 90, -130, 50, 230, 8); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.55)
        for k in range(3):
            ph = (t * 0.5 + k / 3) % 1
            ctx.arc(115 + 30 * ph, -150 - 80 * ph, 18 + 22 * ph, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(*YELLOW)
        for x in (-140, -60, 20):
            rrect(ctx, x, 30, 40, 40, 6); ctx.fill()
    elif name == "calendar":
        ctx.set_source_rgb(0.95, 0.96, 1.0); rrect(ctx, -120, -110, 240, 230, 26); ctx.fill()
        ctx.set_source_rgb(*col); rrect(ctx, -120, -110, 240, 70, 26); ctx.fill()
        ctx.rectangle(-120, -70, 240, 30); ctx.fill()
        ctx.set_source_rgb(*INK)
        for x in (-60, 60):
            rrect(ctx, x - 10, -135, 20, 50, 10); ctx.fill()
    elif name == "city":
        for i, (x, w_, h_) in enumerate(((-170, 70, 150), (-90, 80, 230), (0, 70, 180), (80, 90, 260))):
            ctx.set_source_rgb(*(col if i % 2 == 0 else PURPLE)); rrect(ctx, x, 110 - h_, w_, h_, 10); ctx.fill()
            ctx.set_source_rgba(1, 0.9, 0.4, 0.9)
            for yy in range(int(130 - h_), 80, 44):
                for xx in (x + 14, x + w_ - 34):
                    ctx.rectangle(xx, yy, 20, 22); ctx.fill()
    elif name == "briefcase":
        ctx.set_source_rgb(*col); rrect(ctx, -140, -60, 280, 180, 26); ctx.fill()
        ctx.set_line_width(18); rrect(ctx, -55, -110, 110, 70, 20); ctx.stroke()
        ctx.set_source_rgb(*INK); ctx.rectangle(-140, 10, 280, 14); ctx.fill()
        ctx.set_source_rgb(*YELLOW); rrect(ctx, -22, -4, 44, 40, 8); ctx.fill()
    elif name == "laddu":
        for (x, y, r) in ((-95, 40, 78), (95, 40, 78), (0, -70, 82)):
            g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r)
            g.add_color_stop_rgb(0, 1.0, 0.84, 0.36); g.add_color_stop_rgb(1, 0.86, 0.52, 0.10)
            ctx.set_source(g); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgba(0.55, 0.28, 0.05, 0.55)
            for k in range(7):
                ang = k * 0.9 + x * 0.01
                ctx.arc(x + math.cos(ang) * r * 0.55, y + math.sin(ang * 1.3) * r * 0.5, 5, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(0.98, 0.95, 0.85); ctx.arc(x + r * 0.2, y - r * 0.15, 8, 0, 2 * math.pi); ctx.fill()
    elif name == "meal":
        ctx.set_source_rgb(0.16, 0.56, 0.26); rrect(ctx, -150, -90, 300, 190, 50); ctx.fill()
        ctx.set_source_rgba(0.10, 0.40, 0.18, 0.9); ctx.set_line_width(6); ctx.move_to(-140, 5); ctx.line_to(140, 5); ctx.stroke()
        ctx.set_source_rgb(0.98, 0.98, 0.94); ctx.save(); ctx.translate(-30, 10); ctx.scale(1, 0.75); ctx.arc(0, 0, 70, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        for (x, y, r, c) in ((80, -40, 28, (0.92, 0.62, 0.14)), (92, 40, 24, (0.74, 0.24, 0.12)), (-110, -50, 20, (0.95, 0.85, 0.30))):
            ctx.set_source_rgb(*c); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()
    elif name == "hundi_icon":
        ctx.set_source_rgb(0.98, 0.96, 0.90)
        ctx.move_to(-10, -150); ctx.curve_to(-30, -80, -110, -10, -130, 80); ctx.curve_to(-130, 120, -80, 130, 0, 130)
        ctx.curve_to(80, 130, 130, 120, 130, 80); ctx.curve_to(110, -10, 30, -80, 10, -150); ctx.close_path(); ctx.fill()
        ctx.set_source_rgb(0.85, 0.20, 0.16); rrect(ctx, -132, 70, 264, 16, 8); ctx.fill()
        ctx.set_source_rgb(0.12, 0.06, 0.05)
        for sd in (-1, 1):
            ctx.save(); ctx.translate(sd * 62, 10); ctx.rotate(sd * 0.25); ctx.scale(0.4, 1); ctx.arc(0, 0, 34, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_source_rgb(1.0, 0.82, 0.25); ctx.arc(120 - 40 * ((t * 0.9) % 1), -60 + 50 * ((t * 0.9) % 1), 12, 0, 2 * math.pi); ctx.fill()
    else:  # question
        sp = sprite("?", 300, col, weight=800)
        put(ctx, sp, 0, 10 + 10 * math.sin(t * 3), scale=1.0)
    ctx.restore()


# ---------------------------------------------------------------- characters (original designs)
def character(ctx, ch, cx, fy, s, t, speaking, mouth, asking, face, emo="neutral", act="", since=9.0):
    """Flat 2D character. face=+1 looks right, -1 looks left. mouth 0..1. Feet at (cx, fy).
    emo: neutral | happy | laugh | shock | curious | think | worry | proud
    act: wave (default when speaking) | point_up | hands_up | chin | namaste
    since: seconds since this emotion started (drives the little hop and the pop of marks)."""
    col = hexrgb(ch["color"])
    skin = hexrgb(ch.get("skin", "#E3A478"))
    hair = hexrgb(ch.get("hair", "#1B1B25"))
    bob = (math.sin(t * 9.0) * 7 if speaking else math.sin(t * 2.0 + cx) * 3)
    hop = 0.0
    if emo in ("shock", "laugh") and since < 0.45:
        hop = -46 * math.sin(math.pi * since / 0.45)
    if emo == "laugh":
        bob += math.sin(t * 16) * 5
    ctx.save()
    ctx.translate(cx, fy)
    ctx.scale(s, s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.save(); ctx.scale(1, 0.22); ctx.arc(0, 0, 120 - min(30, -hop * 0.5), 0, 2 * math.pi); ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.35); ctx.fill()
    ctx.translate(0, hop)
    ctx.set_source_rgb(0.13, 0.15, 0.27)
    for lx in (-48, 12):
        rrect(ctx, lx, -78, 36, 78, 14); ctx.fill()
    ctx.set_source_rgb(0.95, 0.95, 0.98)
    for lx in (-56, 6):
        rrect(ctx, lx, -18, 52, 22, 11); ctx.fill()
    ctx.translate(0, bob)
    if not act:
        act = "wave" if speaking else ""
    inner, outer = face, -face

    def arm(side, pose):
        sx = side * 92
        if pose == "wave":
            ang = -0.95 + 0.30 * math.sin(t * 7.0)
            hx, hy = sx + side * 78 * math.cos(ang), -250 + 120 * math.sin(ang)
        elif pose == "point_up":
            hx, hy = sx + side * 62, -400 + 8 * math.sin(t * 5)
        elif pose == "hands_up":
            hx, hy = sx + side * 58, -420 + 10 * math.sin(t * 10 + side)
        elif pose == "chin":
            hx, hy = side * 30, -318
        elif pose == "namaste":
            hx, hy = side * 12, -232
        else:
            hx, hy = sx + side * 26, -120 + 4 * math.sin(t * 2)
        return sx, hx, hy

    def draw_arm(sx, hx, hy):
        ctx.set_source_rgb(*col); ctx.set_line_width(34)
        ctx.move_to(sx, -262); ctx.line_to(hx, hy); ctx.stroke()
        ctx.set_source_rgb(*skin); ctx.arc(hx, hy, 21, 0, 2 * math.pi); ctx.fill()

    both = act in ("hands_up", "namaste")
    o_pose = act if both else ""
    i_pose = act
    osx, ox, oy = arm(outer, o_pose)
    isx, ix, iy = arm(inner, i_pose)
    front = act in ("chin", "namaste")
    if not front:
        draw_arm(osx, ox, oy); draw_arm(isx, ix, iy)
    elif act == "chin":
        draw_arm(osx, ox, oy)
    # body
    ctx.set_source_rgb(*col); rrect(ctx, -100, -300, 200, 232, 62); ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.16); rrect(ctx, -100, -300, 200, 80, 62); ctx.fill()
    # prop (only when the outer hand is free)
    if not both and ch.get("prop") == "chai":
        ctx.save(); ctx.translate(ox + outer * 4, oy - 30)
        ctx.set_source_rgb(0.80, 0.84, 0.90)
        ctx.move_to(-20, -30); ctx.line_to(20, -30); ctx.line_to(15, 26); ctx.line_to(-15, 26); ctx.close_path(); ctx.fill()
        ctx.set_source_rgb(0.72, 0.45, 0.22)
        ctx.move_to(-18, -18); ctx.line_to(18, -18); ctx.line_to(15, 22); ctx.line_to(-15, 22); ctx.close_path(); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.7); ctx.set_line_width(5)
        ctx.move_to(0, -38); ctx.curve_to(10 * math.sin(t * 3), -52, -10 * math.sin(t * 3), -62, 0, -76); ctx.stroke()
        ctx.restore()
    elif not both and ch.get("prop") == "tablet":
        ctx.save(); ctx.translate(ox + outer * 6, oy - 26); ctx.rotate(outer * 0.12)
        ctx.set_source_rgb(0.93, 0.95, 1.0); rrect(ctx, -30, -40, 60, 80, 10); ctx.fill()
        ctx.set_source_rgb(*INK); rrect(ctx, -23, -32, 46, 60, 5); ctx.fill()
        ctx.set_source_rgb(*YELLOW)
        for k in range(3):
            ctx.rectangle(-16, -22 + k * 16, 32 - k * 8, 6); ctx.fill()
        ctx.restore()
    if act == "namaste":
        draw_arm(osx, ox, oy); draw_arm(isx, ix, iy)
    # head
    tilt = 0.05 * face * (1 if not speaking else math.sin(t * 4.5))
    if emo == "curious":
        tilt = 0.16 * face
    if emo == "proud":
        tilt = -0.07 * face
    ctx.save(); ctx.translate(0, -392); ctx.rotate(tilt)
    ctx.set_source_rgb(*skin); ctx.arc(0, 0, 104, 0, 2 * math.pi); ctx.fill()
    ctx.arc(-102, 8, 18, 0, 2 * math.pi); ctx.fill(); ctx.arc(102, 8, 18, 0, 2 * math.pi); ctx.fill()
    if emo in ("happy", "laugh", "proud"):                                   # cheeks
        ctx.set_source_rgba(0.95, 0.45, 0.40, 0.35)
        for ex in (-62, 62):
            ctx.arc(ex, 34, 20, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(*hair)
    if ch.get("hairstyle") == "bun":
        ctx.arc(0, -118, 44, 0, 2 * math.pi); ctx.fill()
        ctx.arc(0, -6, 108, math.pi * 1.03, math.pi * 1.97); ctx.curve_to(60, -60, -20, -78, -108, -10); ctx.fill()
        for sx_ in (-1, 1):
            rrect(ctx, sx_ * 100 - 16, -20, 32, 110, 16); ctx.fill()
    elif ch.get("hairstyle") == "sideswept":           # neat short hair, side part, soft quiff toward the way he faces
        f_ = face
        ctx.move_to(-108, 4); ctx.arc(0, -4, 110, math.pi * 0.985, math.pi * 2.015)         # cap over the top of the head
        ctx.curve_to(f_ * 96 if f_ > 0 else 96, -40, 70, -62, 30 * 1, -66)                      # fringe, right side
        ctx.curve_to(-10, -70, -60, -58, -84, -34); ctx.curve_to(-96, -22, -104, -8, -108, 4)
        ctx.close_path(); ctx.fill()
        ctx.save(); ctx.translate(f_ * 26, -104); ctx.rotate(-0.16 * f_); ctx.scale(1, 0.46)    # quiff volume
        ctx.arc(0, 0, 80, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.save(); ctx.translate(f_ * 70, -84); ctx.scale(1, 0.7); ctx.arc(0, 0, 34, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.10); ctx.set_line_width(6)                                # a soft shine line
        ctx.arc(f_ * 10, -40, 84, math.pi * (1.30 if f_ > 0 else 1.45), math.pi * (1.55 if f_ > 0 else 1.70)); ctx.stroke()
        ctx.set_source_rgb(*hair)
    else:
        ctx.arc(0, -8, 108, math.pi * 1.05, math.pi * 1.95)
        for k in range(5, -1, -1):
            x = -96 + k * 38
            ctx.line_to(x + 22, -46 - (10 if k % 2 else 0)); ctx.line_to(x, -112 - (26 if k % 2 == 0 else 6))
        ctx.close_path(); ctx.fill()
    # eyes
    blink = (t * 1.0 + (0.37 if face > 0 else 0.0)) % 3.2 < 0.12 and emo not in ("shock", "laugh")
    es = 1.28 if emo == "shock" else 1.0
    for ex in (-38, 38):
        if emo == "laugh":
            ctx.set_source_rgb(*hair); ctx.set_line_width(9)
            ctx.arc(ex, 8, 20, math.pi * 1.15, math.pi * 1.85); ctx.stroke()
        elif blink:
            ctx.set_source_rgb(*hair); ctx.set_line_width(7)
            ctx.move_to(ex - 20, 2); ctx.line_to(ex + 20, 2); ctx.stroke()
        else:
            ctx.set_source_rgb(1, 1, 1); ctx.save(); ctx.translate(ex, 0); ctx.scale(es, 1.18 * es)
            ctx.arc(0, 0, 24, 0, 2 * math.pi); ctx.restore(); ctx.fill()
            px, py, pr = ex + face * 8, 3, 12
            if emo == "shock":
                px, pr = ex + face * 4, 7
            if emo == "think":
                px, py = ex + face * 6, -10
            ctx.set_source_rgb(0.08, 0.08, 0.12); ctx.arc(px, py, pr, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(1, 1, 1); ctx.arc(px + 4, py - 5, max(2.5, pr / 3), 0, 2 * math.pi); ctx.fill()
            if emo == "proud":                                               # relaxed upper lid
                ctx.set_source_rgb(*skin); ctx.rectangle(ex - 30, -34, 60, 26); ctx.fill()
                ctx.set_source_rgb(*hair); ctx.set_line_width(6); ctx.move_to(ex - 24, -8); ctx.line_to(ex + 24, -8); ctx.stroke()
    # brows
    ctx.set_source_rgb(*hair); ctx.set_line_width(9)
    for ex in (-38, 38):
        sgn = 1 if ex > 0 else -1
        y0 = y1 = -40
        if emo == "shock":
            y0 = y1 = -66
        elif emo == "worry":
            y0, y1 = (-36, -52) if sgn < 0 else (-52, -36)
        elif emo == "curious" or (asking and emo == "neutral"):
            y0 = y1 = -56 if (sgn == face) else -40
            if sgn == face:
                y1 -= 6 * sgn * face
        elif emo == "think":
            y0, y1 = (-52, -46) if sgn == face else (-38, -40)
        elif emo in ("happy", "laugh", "proud"):
            y0 = y1 = -48
        ctx.move_to(ex - 22, y0); ctx.line_to(ex + 22, y1); ctx.stroke()
    if ch.get("glasses"):
        ctx.set_source_rgb(0.08, 0.08, 0.12); ctx.set_line_width(7)
        for ex in (-38, 38):
            ctx.arc(ex, 2, 34 * (1.08 if emo == "shock" else 1), 0, 2 * math.pi); ctx.stroke()
        ctx.move_to(-4, 2); ctx.line_to(4, 2); ctx.stroke()
    # mouth
    m = max(0.0, min(1.0, mouth))
    mx = face * 4
    if emo == "laugh":
        ctx.set_source_rgb(0.35, 0.10, 0.12)
        ctx.arc(mx, 40, 34, 0, math.pi); ctx.close_path(); ctx.fill()
        ctx.set_source_rgb(0.95, 0.45, 0.45); ctx.arc(mx, 60, 14, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(1, 1, 1); ctx.rectangle(mx - 24, 40, 48, 8); ctx.fill()
    elif m > 0.08:
        ctx.set_source_rgb(0.35, 0.10, 0.12); ctx.save(); ctx.translate(mx, 52); ctx.scale(1, 0.25 + 0.85 * m)
        ctx.arc(0, 0, 26, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_source_rgb(0.95, 0.45, 0.45); ctx.save(); ctx.translate(mx, 52 + 12 * m); ctx.scale(1, 0.5 * m)
        ctx.arc(0, 0, 15, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    elif emo == "shock":
        ctx.set_source_rgb(0.35, 0.10, 0.12); ctx.save(); ctx.translate(mx, 54); ctx.scale(0.8, 1.15)
        ctx.arc(0, 0, 18, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    elif emo == "worry":
        ctx.set_source_rgb(0.35, 0.10, 0.12); ctx.set_line_width(8)
        ctx.arc(mx, 74, 24, math.pi * 1.25, math.pi * 1.75); ctx.stroke()
    elif emo == "think":
        ctx.set_source_rgb(0.35, 0.10, 0.12); ctx.set_line_width(8)
        ctx.move_to(mx - 16, 52); ctx.line_to(mx + 18, 48); ctx.stroke()
    else:
        wd = 38 if emo in ("happy", "proud") else 30
        ctx.set_source_rgb(0.35, 0.10, 0.12); ctx.set_line_width(8)
        ctx.arc(mx, 36 - (wd - 30), wd, math.pi * 0.2, math.pi * 0.8); ctx.stroke()
    # marks around the head
    k = pop(since, 0.2)
    if emo == "shock" and k > 0:
        ctx.set_source_rgb(*YELLOW); ctx.set_line_width(9)
        for a_ in (-2.3, -1.9, -1.57, -1.24, -0.84):
            r0, r1 = 128, 128 + 34 * k
            ctx.move_to(r0 * math.cos(a_), r0 * math.sin(a_)); ctx.line_to(r1 * math.cos(a_), r1 * math.sin(a_)); ctx.stroke()
    elif emo == "worry":
        ctx.set_source_rgb(0.45, 0.78, 0.98)
        dy = 10 * ((t * 1.2) % 1.0)
        ctx.move_to(-face * 92, -70 + dy); ctx.curve_to(-face * 108, -44 + dy, -face * 76, -44 + dy, -face * 92, -70 + dy); ctx.fill()
        ctx.arc(-face * 92, -50 + dy, 11, 0, 2 * math.pi); ctx.fill()
    elif emo == "laugh":
        ctx.set_source_rgb(*YELLOW); ctx.set_line_width(7)
        for a_ in (-0.5, -0.2, 0.1):
            ctx.move_to(face * 126 * math.cos(a_), 126 * math.sin(a_) - 20); ctx.line_to(face * 150 * math.cos(a_), 150 * math.sin(a_) - 20); ctx.stroke()
    elif emo in ("curious", "think") and k > 0:
        sp = sprite("?", 86, YELLOW, weight=800)
        put(ctx, sp, -face * 112, -118 + 6 * math.sin(t * 4), scale=k)
    elif emo == "proud":
        ctx.set_source_rgb(*YELLOW)
        for (x_, y_, r_) in ((face * 124, -96, 12), (face * 148, -60, 7)):
            rr = r_ * (0.7 + 0.3 * math.sin(t * 6 + x_))
            ctx.move_to(x_, y_ - rr * 2); ctx.line_to(x_ + rr * 0.5, y_ - rr * 0.5); ctx.line_to(x_ + rr * 2, y_); ctx.line_to(x_ + rr * 0.5, y_ + rr * 0.5)
            ctx.line_to(x_, y_ + rr * 2); ctx.line_to(x_ - rr * 0.5, y_ + rr * 0.5); ctx.line_to(x_ - rr * 2, y_); ctx.line_to(x_ - rr * 0.5, y_ - rr * 0.5); ctx.close_path(); ctx.fill()
    ctx.restore()
    if act == "chin":
        draw_arm(isx, ix, iy)
    ctx.restore()


# ---------------------------------------------------------------- timeline
def chunks(text, max_words=3):
    """Caption chunks: break at '…' and punctuation, else every max_words words."""
    out, cur = [], []
    for w in text.split():
        cur.append(w)
        if w.endswith("…") or w.endswith("...") or len(cur) >= max_words or re.search(r"[.!?,]$", w):
            out.append(" ".join(cur)); cur = []
    if cur:
        if out and len(cur) == 1 and not re.search(r"[…?!.]$", out[-1]):
            out[-1] += " " + cur[0]
        else:
            out.append(" ".join(cur))
    return out


def weight(chunk):
    return len(re.sub(r"\s", "", chunk)) + (7 if chunk.endswith("…") or chunk.endswith("...") else 0) + 2


def est_duration(text):
    return len(re.sub(r"\s", "", text)) / 13.5 + 0.38 * text.count("…") + 0.25


def build_timeline(ep, durs):
    t = 0.12
    L = []
    for ln in ep["lines"]:
        d = durs.get(ln["id"]) or est_duration(ln["text"])
        ch = chunks(ln["text"])
        ws = [weight(c) for c in ch]
        tot = float(sum(ws))
        cs, acc = [], 0.0
        for c, w in zip(ch, ws):
            cs.append((t + d * acc / tot, c)); acc += w
        # reveal: after the last pause chunk, else at line start
        rev = t + 0.05
        pauses = [i for i, c in enumerate(ch) if c.endswith("…") or c.endswith("...")]
        if pauses and pauses[-1] + 1 < len(ch):
            rev = cs[pauses[-1] + 1][0]
        elif pauses:
            rev = t + d * 0.82
        if ln.get("card", {}).get("reveal") == "start":
            rev = t + 0.05
        en_parts = [p.strip() for p in re.split(r"…|\.\.\.", ln.get("en", "")) if p.strip()]
        L.append(dict(ln=ln, start=t, dur=d, end=t + d, chunks=cs, reveal=rev, en=en_parts,
                      pause_end=(cs[pauses[-1] + 1][0] if pauses and pauses[-1] + 1 < len(ch) else None)))
        t += d + ln.get("gap", 0.22)
    total = t + 1.1
    return L, total


# ---------------------------------------------------------------- one-take voice track -> line timings
def _f0_track(x, hop):
    """Rough pitch per frame (0 when unvoiced), by autocorrelation."""
    fr = int(0.04 * SR); out = []
    lo, hi = int(SR / 420), int(SR / 70)
    for i in range(0, len(x) - fr, hop):
        sg = x[i:i + fr]
        if np.sqrt((sg ** 2).mean()) < 0.02:
            out.append(0.0); continue
        sg = sg - sg.mean()
        c = np.correlate(sg, sg, "full")[fr - 1:]
        k = lo + int(np.argmax(c[lo:hi]))
        out.append(SR / k if c[k] > 0.45 * c[0] else 0.0)
    return np.array(out)


def segment_track(x, ep, align=None, report=True):
    """Find when each line is spoken inside one continuous voice track.
    Uses the silences between lines, the expected length of each line, and the pitch of the
    two voices (most line changes are also speaker changes). 'align' (from gemini_align.py)
    is used as a hint when present. Returns [(start, end, pause_start, pause_end)] in seconds."""
    lines = ep["lines"]; n = len(lines)
    hop = int(0.01 * SR)
    env = np.sqrt(np.convolve(x ** 2, np.ones(hop * 2) / (hop * 2), "same"))[::hop]
    thr = max(0.012, 0.07 * np.percentile(env, 95))
    loud = env > thr
    idx = np.where(loud)[0]
    t0, t1 = idx[0] * 0.01, (idx[-1] + 1) * 0.01
    gaps = []                                   # (start, end) of silences inside the speech
    i = idx[0]
    while i < idx[-1]:
        if not loud[i]:
            j = i
            while j < idx[-1] and not loud[j]:
                j += 1
            if (j - i) * 0.01 >= 0.09:
                gaps.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    f0 = _f0_track(x, hop * 2); ft = np.arange(len(f0)) * 0.02
    voiced = f0 > 0
    who = [l["who"] for l in lines]
    names = sorted(set(who))
    split_hz = None
    if len(names) == 2 and voiced.sum() > 20:
        lf = np.log(f0[voiced]); a, b = np.percentile(lf, 25), np.percentile(lf, 75)
        for _ in range(12):
            m = np.abs(lf - a) < np.abs(lf - b)
            if m.all() or (~m).all():
                break
            a, b = lf[m].mean(), lf[~m].mean()
        if abs(b - a) > 0.18:
            split_hz = float(np.exp((a + b) / 2))
    est = np.array([est_duration(l.get("say") or l["text"]) for l in lines])
    exp_d = est / est.sum() * (t1 - t0)
    hint = None
    if align and len(align) == n:
        hint = [(align[k]["end"] + align[k + 1]["start"]) / 2 for k in range(n - 1)]
    cands = [(g[0] + g[1]) / 2 for g in gaps]; glen = [g[1] - g[0] for g in gaps]
    if len(cands) < n - 1:
        if report:
            print(f"only {len(cands)} silences for {n - 1} line changes; using proportional timing")
        cuts = list(np.cumsum(exp_d)[:-1] + t0)
    else:
        # which voice each line should be: decide which name is the lower voice from the whole track
        low_name = None
        if split_hz:
            def share_low(a_, b_):
                m = voiced & (ft >= a_) & (ft < b_)
                return (f0[m] < split_hz).mean() if m.sum() else 0.5
            # try both assignments with proportional cuts and keep the better one
            pc = [t0] + list(np.cumsum(exp_d)[:-1] + t0) + [t1]
            sc = {nm: np.mean([share_low(pc[k], pc[k + 1]) for k in range(n) if who[k] == nm]) for nm in names}
            low_name = max(sc, key=sc.get)

        def seg_cost(a_, b_, k):
            d = b_ - a_
            c = ((d - exp_d[k]) / max(0.6, exp_d[k])) ** 2
            if split_hz and low_name:
                m = voiced & (ft >= a_) & (ft < b_)
                if m.sum() >= 3:
                    lowshare = (f0[m] < split_hz).mean()
                    wrong = (1 - lowshare) if who[k] == low_name else lowshare
                    c += 2.5 * wrong
            return c
        M = len(cands); INF = 1e9
        best = np.full((n, M + 1), INF); back = np.zeros((n, M + 1), dtype=int)
        pts = cands + [t1]
        for j in range(M + 1):
            best[0][j] = seg_cost(t0, pts[j], 0)
        for k in range(1, n):
            for j in range(k, M + 1):
                for i2 in range(k - 1, j):
                    c = best[k - 1][i2] + seg_cost(pts[i2], pts[j], k) - 0.6 * min(glen[i2], 0.6)
                    if hint:
                        c += 0.8 * min(1.5, abs(pts[i2] - hint[k - 1]))
                    if c < best[k][j]:
                        best[k][j] = c; back[k][j] = i2
        cuts = []; j = M
        for k in range(n - 1, 0, -1):
            j = back[k][j]; cuts.append(pts[j])
        cuts = cuts[::-1]
    if hint and all(l.get("lock") for l in align):   # hand-checked boundaries: use them as they are
        cuts = list(hint)
    edges = [t0] + list(cuts) + [t1]
    out = []
    for k in range(n):
        a_, b_ = edges[k], edges[k + 1]
        ii = np.where(loud[int(a_ * 100):int(b_ * 100)])[0]
        st = a_ + ii[0] * 0.01 if len(ii) else a_
        en = a_ + (ii[-1] + 1) * 0.01 if len(ii) else b_
        ps = pe = None
        txt = lines[k].get("say") or lines[k]["text"]
        if "…" in txt or "..." in txt:
            inner = [g for g in gaps if g[0] > st + 0.15 and g[1] < en - 0.15]
            if inner:
                frac = len(re.split(r"…|\.\.\.", txt)[0]) / max(1, len(txt))
                target = st + frac * (en - st)
                g = min(inner, key=lambda g: abs((g[0] + g[1]) / 2 - target) - 0.8 * (g[1] - g[0]))
                ps, pe = g
        if align and len(align) == n and align[k].get("pause"):
            ps, pe = align[k]["pause"]
        out.append((st, en, ps, pe))
    if report:
        print(f"track {len(x) / SR:.1f} s, speech {t0:.2f}-{t1:.2f} s, {len(gaps)} silences, voices split at {split_hz and round(split_hz)} Hz")
        for k, (st, en, ps, pe) in enumerate(out):
            m = voiced & (ft >= st) & (ft < en)
            med = np.median(f0[m]) if m.sum() else 0
            print(f"  line {lines[k]['id']:>3} {who[k]:6s} {st:6.2f}-{en:6.2f}  {en - st:4.1f}s (exp {exp_d[k]:4.1f})  pitch {med:4.0f} Hz" + (f"  pause {ps:.2f}-{pe:.2f}" if ps else ""))
        if split_hz and len(cands) >= n - 1 and low_name:
            bad = []
            for k, (st, en, ps, pe) in enumerate(out):
                m = voiced & (ft >= st) & (ft < en)
                if m.sum() < 8:
                    continue
                lowshare = (f0[m] < split_hz).mean()
                if (who[k] == low_name and lowshare < 0.30) or (who[k] != low_name and lowshare > 0.70):
                    bad.append(lines[k]["id"])
            if bad:
                print(f"  WARNING: lines {', '.join(bad)} sound like the OTHER character's voice. The one-request voice model can "
                      "swap speakers (seen after two lines in a row by the same character). Either swap 'who' on those lines so the "
                      "picture matches the sound, or merge same-speaker neighbours into one line and record again.")
            else:
                print("  voices match the script on every line (by pitch).")
    return out


def build_timeline_track(ep, segs, lead=0.12):
    L = []
    for ln, (st, en, ps, pe) in zip(ep["lines"], segs):
        start, end = st + lead, en + lead
        d = end - start
        ch = chunks(ln["text"]); ws = [weight(c) for c in ch]
        pidx = [i for i, c in enumerate(ch) if c.endswith("…") or c.endswith("...")]
        cs = []
        if ps and pidx and pidx[-1] + 1 < len(ch):
            k = pidx[-1] + 1
            a_ws, b_ws = ws[:k], ws[k:]
            acc = 0.0
            for c, w in zip(ch[:k], a_ws):
                cs.append((start + (ps + lead - start) * acc / sum(a_ws), c)); acc += w
            acc = 0.0
            for c, w in zip(ch[k:], b_ws):
                cs.append((pe + lead + (end - pe - lead) * acc / sum(b_ws), c)); acc += w
            rev = pe + lead; pause_end = pe + lead
        else:
            acc = 0.0; tot = float(sum(ws))
            for c, w in zip(ch, ws):
                cs.append((start + d * acc / tot, c)); acc += w
            pause_end = cs[pidx[-1] + 1][0] if pidx and pidx[-1] + 1 < len(ch) else None
            rev = pause_end if pause_end else start + 0.05
            if pidx and not pause_end:
                rev = start + d * 0.82
        if ln.get("card", {}).get("reveal") == "start":
            rev = start + 0.05
        en_parts = [p.strip() for p in re.split(r"…|\.\.\.", ln.get("en", "")) if p.strip()]
        L.append(dict(ln=ln, start=start, dur=d, end=end, chunks=cs, reveal=rev, en=en_parts, pause_end=pause_end))
    return L, L[-1]["end"] + 1.3


def build_audio_track(L, total, x, music, out_wav, events, lead=0.12):
    """Use the one-take track as it is (no cutting), add effects and the music bed, level once."""
    n = int(SR * (total + 0.2))
    v = np.zeros(n); i = int(lead * SR)
    v[i:i + len(x)] = x[:n - i]
    env = {it["ln"]["id"]: v[int(it["start"] * SR):int(it["end"] * SR)] for it in L}
    sfx = np.zeros(n)
    for (t, kind) in events:
        s_ = {"pop": blip(700, 1300, 0.12, 22) * 0.32, "ding": (blip(1318, 1318, 0.5, 7) + 0.5 * blip(1975, 1975, 0.5, 9)) * 0.22,
              "whoosh": blip(300, 900, 0.22, 9) * 0.10}[kind]
        j = int(t * SR)
        sfx[j:j + len(s_)] += s_[:max(0, n - j)]
    pk = np.max(np.abs(v)) or 1
    v = v / pk * 0.7
    mus = music_bed(total)[:n] if music == "auto" else (np.resize(read_wav(music), n) if music not in ("none", "") and os.path.exists(music) else np.zeros(n))
    lvl = np.sqrt(np.convolve(v ** 2, np.ones(4410) / 4410, "same"))
    duck = 1.0 - 0.72 * np.clip(lvl / 0.05, 0, 1)
    mix = np.clip(v + sfx * 0.8 + mus * 0.11 * duck, -1, 1)
    fade = int(0.9 * SR); mix[-fade:] *= np.linspace(1, 0, fade)
    tmp = out_wav + ".raw.wav"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767 * 0.9).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ac", "2", "-ar", "44100", out_wav], check=True)
    os.remove(tmp)
    return env


# ---------------------------------------------------------------- audio
def read_wav(path):
    with wave.open(path, "rb") as w:
        n, sr, chn, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    x = np.frombuffer(raw, dtype={1: np.int8, 2: np.int16, 4: np.int32}[sw]).astype(np.float64)
    x /= float(2 ** (8 * sw - 1))
    if chn > 1:
        x = x.reshape(-1, chn).mean(1)
    if sr != SR:
        idx = np.linspace(0, len(x) - 1, int(len(x) * SR / sr))
        x = np.interp(idx, np.arange(len(x)), x)
    return x


def blip(f0, f1, d, decay):
    n = np.arange(int(SR * d)) / SR
    f = f0 + (f1 - f0) * n / d
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-n * decay)


def music_bed(total):
    """Soft Am-F-C-G pad with a light pulse; built with numpy."""
    def note(m):
        return 440 * 2 ** ((m - 69) / 12)
    chords = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
    step = 2.4
    n = int(SR * (total + 1))
    out = np.zeros(n)
    for i in range(int(total / step) + 2):
        chd = chords[i % 4]; s = int(i * step * SR); Ln = int((step + 0.6) * SR)
        if s >= n:
            break
        m = np.arange(Ln) / SR
        tone = sum(np.sin(2 * np.pi * note(k) * m) + 0.2 * np.sin(4 * np.pi * note(k) * m) for k in chd)
        seg = tone * np.sin(np.pi * np.clip(m / (step + 0.6), 0, 1)) ** 1.2 * 0.5
        for b in range(4):  # light pluck on each beat
            ps = int(b * step / 4 * SR); pm = np.arange(int(0.35 * SR)) / SR
            pl = np.sin(2 * np.pi * note(chd[b % 4] + 12) * pm) * np.exp(-pm * 11) * 0.9
            seg[ps:ps + len(pl)] += pl[:max(0, len(seg) - ps)]
        e = min(n, s + Ln)
        out[s:e] += seg[:e - s]
    return out / (np.max(np.abs(out)) or 1)


def build_audio(L, total, voice_dir, music, out_wav, events):
    n = int(SR * (total + 0.2))
    v = np.zeros(n)
    env = {}
    for it in L:
        p = os.path.join(voice_dir, it["ln"].get("voice_id", it["ln"]["id"]) + ".wav")
        x = read_wav(p)
        i = int(it["start"] * SR)
        v[i:i + len(x)] += x[:n - i]
        env[it["ln"]["id"]] = x
    sfx = np.zeros(n)
    for (t, kind) in events:
        s = {"pop": blip(700, 1300, 0.12, 22) * 0.32, "ding": (blip(1318, 1318, 0.5, 7) + 0.5 * blip(1975, 1975, 0.5, 9)) * 0.22,
             "whoosh": blip(300, 900, 0.22, 9) * 0.10}[kind]
        i = int(t * SR)
        sfx[i:i + len(s)] += s[:max(0, n - i)]
    mus = np.zeros(n)
    if music == "auto":
        mus = music_bed(total)[:n]
    elif music not in ("none", "") and os.path.exists(music):
        m = read_wav(music)
        mus = np.resize(m, n)
    # duck the music under the voice
    lvl = np.sqrt(np.convolve(v ** 2, np.ones(4410) / 4410, "same"))
    duck = 1.0 - 0.72 * np.clip(lvl / 0.05, 0, 1)
    mix = v + sfx + mus * 0.11 * duck
    fade = int(0.9 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = np.clip(mix, -1, 1)
    tmp = out_wav + ".raw.wav"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767 * 0.9).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ac", "2", "-ar", "44100", out_wav], check=True)
    os.remove(tmp)
    return env


def mouth_fn(L, env, fps):
    """Per-line mouth openness per frame: from the voice level, or a text-timed flap."""
    table = {}
    for it in L:
        lid = it["ln"]["id"]
        nfr = int(it["dur"] * fps) + 2
        if lid in env:
            x = env[lid]; hop = SR // fps
            r = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) if i * hop < len(x) else 0 for i in range(nfr)])
            r = r / (np.percentile(r, 92) or 1)
            table[lid] = np.clip(r, 0, 1)
        else:
            f = np.arange(nfr) / fps
            flap = np.abs(np.sin(f * 2 * math.pi * 3.1)) * 0.8 + 0.1
            if it["pause_end"]:
                pi = [c for c in it["chunks"] if c[1].endswith("…") or c[1].endswith("...")]
                ps = it["pause_end"] - 0.34 - it["start"]; pe = it["pause_end"] - it["start"]
                flap[(f > ps) & (f < pe)] = 0
            table[lid] = flap
    return table


# ---------------------------------------------------------------- frame
def make_bg():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *BG1); g.add_color_stop_rgb(0.55, *BG0); g.add_color_stop_rgb(1, *BG0)
    c.set_source(g); c.paint()
    c.set_source_rgba(1, 1, 1, 0.045)
    for y in range(40, H, 60):
        for x in range(30 + (y // 60 % 2) * 30, W, 60):
            c.arc(x, y, 2.2, 0, 2 * math.pi); c.fill()
    rg = cairo.RadialGradient(W / 2, 1250, 60, W / 2, 1250, 620)
    rg.add_color_stop_rgba(0, 0.25, 0.35, 0.75, 0.30); rg.add_color_stop_rgba(1, 0.25, 0.35, 0.75, 0.0)
    c.set_source(rg); c.paint()
    # floor line
    c.set_source_rgba(1, 1, 1, 0.10); c.set_line_width(4); c.move_to(90, 1404); c.line_to(W - 90, 1404); c.stroke()
    return s



# ---------------------------------------------------------------- illustrated scenes (drawn, never footage)
def _person(ctx, x, y, sc, col, cap=None):
    ctx.set_source_rgb(*col); rrect(ctx, x - 13 * sc, y - 4 * sc, 26 * sc, 34 * sc, 10 * sc); ctx.fill()
    ctx.set_source_rgb(0.86, 0.62, 0.44); ctx.arc(x, y - 14 * sc, 10 * sc, 0, 2 * math.pi); ctx.fill()
    if cap:
        ctx.set_source_rgb(*cap); ctx.arc(x, y - 17 * sc, 10 * sc, math.pi, 2 * math.pi); ctx.fill()


def _laddu(ctx, x, y, r):
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r)
    g.add_color_stop_rgb(0, 1.0, 0.84, 0.36); g.add_color_stop_rgb(1, 0.84, 0.50, 0.10)
    ctx.set_source(g); ctx.arc(x, y, r, 0, 2 * math.pi); ctx.fill()


def scene(ctx, name, t, w, h):
    """Draw an illustrated place into a w x h window at the origin. Stylised on purpose:
    these are drawings, not copies of real footage, and never show a deity or an emblem."""
    PAL = [(0.96, 0.55, 0.35), (0.20, 0.78, 0.72), (0.98, 0.82, 0.30), (0.72, 0.58, 1.0), (0.95, 0.95, 0.98), (0.45, 0.75, 0.95)]
    if name == "temple":                      # map-style view from above
        g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgb(0, 0.10, 0.36, 0.25); g.add_color_stop_rgb(1, 0.07, 0.27, 0.20)
        ctx.set_source(g); ctx.rectangle(0, 0, w, h); ctx.fill()
        for i in range(46):                   # forest on the hills
            x = (i * 137.5) % w; y = (i * 71.3) % h
            if 150 < x < 730 and 30 < y < 300:
                continue
            ctx.set_source_rgba(0.05, 0.22 + 0.05 * (i % 3), 0.14, 0.9); ctx.arc(x, y, 16 + (i % 4) * 5, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.80, 0.72, 0.56); rrect(ctx, 150, 26, 590, 284, 18); ctx.fill()        # streets around the temple
        ctx.set_source_rgb(0.93, 0.88, 0.76); rrect(ctx, 228, 66, 400, 204, 10); ctx.fill()        # outer wall
        ctx.set_source_rgb(0.84, 0.77, 0.62); rrect(ctx, 246, 84, 364, 168, 6); ctx.fill()         # courtyard
        ctx.set_source_rgb(0.93, 0.88, 0.76); rrect(ctx, 300, 112, 236, 112, 6); ctx.fill()        # inner wall
        ctx.set_source_rgb(0.78, 0.70, 0.55); rrect(ctx, 314, 126, 208, 84, 4); ctx.fill()
        glow = cairo.RadialGradient(400, 168, 6, 400, 168, 74)                                     # golden dome
        glow.add_color_stop_rgba(0, 1, 0.86, 0.35, 0.75 + 0.15 * math.sin(t * 3)); glow.add_color_stop_rgba(1, 1, 0.8, 0.2, 0)
        ctx.set_source(glow); ctx.arc(400, 168, 74, 0, 2 * math.pi); ctx.fill()
        for r, c in ((34, (0.93, 0.66, 0.12)), (24, (1.0, 0.80, 0.25)), (12, (1.0, 0.93, 0.60))):
            ctx.set_source_rgb(*c); rrect(ctx, 400 - r, 168 - r, 2 * r, 2 * r, r * 0.45); ctx.fill()
        for k, (gx, gw) in enumerate(((604, 54), (520, 34))):                                      # entrance towers, seen from above
            for j in range(4):
                ctx.set_source_rgb(0.98 - j * 0.05, 0.93 - j * 0.07, 0.80 - j * 0.10)
                rrect(ctx, gx + j * 5, 168 - (gw - j * 8) / 2, gw - j * 10, gw - j * 8, 4); ctx.fill()
        ctx.set_source_rgb(0.16, 0.50, 0.72); rrect(ctx, 176, 48, 40, 78, 8); ctx.fill()           # temple tank
        ctx.set_source_rgba(1, 1, 1, 0.25); rrect(ctx, 184, 56 + 6 * math.sin(t * 2), 24, 4, 2); ctx.fill()
        path = [(w + 10, 290), (700, 290), (700, 168), (660, 168)]                                 # queue walking in
        seg = [math.hypot(path[i + 1][0] - path[i][0], path[i + 1][1] - path[i][1]) for i in range(len(path) - 1)]
        tot = sum(seg)
        for i in range(34):
            d = ((i / 34.0) * tot + t * 26) % tot
            for j, sl in enumerate(seg):
                if d <= sl:
                    f = d / sl; x = path[j][0] + (path[j + 1][0] - path[j][0]) * f; y = path[j][1] + (path[j + 1][1] - path[j][1]) * f
                    break
                d -= sl
            ctx.set_source_rgb(*PAL[i % 6]); ctx.arc(x, y + (i % 3 - 1) * 5, 5.5, 0, 2 * math.pi); ctx.fill()
    elif name == "laddu_kitchen":
        g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgb(0, 0.30, 0.18, 0.10); g.add_color_stop_rgb(1, 0.18, 0.10, 0.06)
        ctx.set_source(g); ctx.rectangle(0, 0, w, h); ctx.fill()
        ctx.set_source_rgba(1, 0.9, 0.7, 0.06)
        for x in range(0, int(w), 80):
            ctx.rectangle(x, 0, 40, 150); ctx.fill()
        ctx.set_source_rgb(0.22, 0.22, 0.25); ctx.save(); ctx.translate(120, 205); ctx.scale(1, 0.42)    # big pan
        ctx.arc(0, 0, 112, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_source_rgb(0.95, 0.72, 0.20); ctx.save(); ctx.translate(120, 200); ctx.scale(1, 0.40)
        ctx.arc(0, 0, 98, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35); ctx.set_line_width(7); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for k in (-50, 0, 50):
            ctx.move_to(120 + k, 170); ctx.curve_to(120 + k + 22 * math.sin(t * 2.5 + k), 130, 120 + k - 22 * math.sin(t * 2.5 + k), 95, 120 + k, 55); ctx.stroke()
        for i, x in enumerate((330, 470, 610, 750)):                                                    # workers rolling laddus
            bob = 4 * math.sin(t * 6 + i)
            _person(ctx, x, 150 + bob, 2.1, (0.95, 0.95, 0.92), cap=(0.98, 0.98, 0.98))
            ctx.set_source_rgb(0.86, 0.62, 0.44)
            ctx.arc(x - 16 + 8 * math.sin(t * 8 + i), 208, 9, 0, 2 * math.pi); ctx.fill()
            ctx.arc(x + 16 - 8 * math.sin(t * 8 + i), 208, 9, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.42, 0.44, 0.50); rrect(ctx, 240, 214, w - 220, 70, 12); ctx.fill()         # belt
        ctx.set_source_rgb(0.30, 0.31, 0.36)
        for x in range(250, int(w), 36):
            ctx.rectangle(x + (t * 60) % 36, 214, 6, 70); ctx.fill()
        for i in range(12):
            x = 250 + ((i * 62 + t * 60) % (w - 230))
            _laddu(ctx, x, 238 + (i % 2) * 22, 17)
    elif name == "laddu_counter":
        g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgb(0, 0.93, 0.85, 0.66); g.add_color_stop_rgb(1, 0.80, 0.70, 0.50)
        ctx.set_source(g); ctx.rectangle(0, 0, w, h); ctx.fill()
        ctx.set_source_rgb(0.62, 0.30, 0.14); ctx.rectangle(0, 0, w, 36); ctx.fill()
        for i in range(4):
            x = 40 + i * 212
            ctx.set_source_rgb(0.36, 0.20, 0.10); rrect(ctx, x, 50, 176, 150, 14); ctx.fill()
            ctx.set_source_rgb(1.0, 0.95, 0.80); rrect(ctx, x + 12, 62, 152, 126, 10); ctx.fill()
            _person(ctx, x + 88, 108, 2.0, (0.95, 0.95, 0.92), cap=(0.98, 0.98, 0.98))
            ctx.set_source_rgb(0.75, 0.77, 0.82); rrect(ctx, x + 22, 150, 132, 34, 8); ctx.fill()       # tray
            for k in range(5):
                _laddu(ctx, x + 38 + k * 25, 158 + 3 * math.sin(t * 3 + k + i), 12)
            ctx.set_source_rgb(0.30, 0.30, 0.34); ctx.rectangle(x - 18, 200, 5, 110); ctx.fill()        # lane rail
            for j in range(4):                                                                          # queue, seen from behind
                y = 232 + j * 26 - ((t * 14) % 26)
                _person(ctx, x + 88 + (j % 2) * 8 - 4, y, 1.7 + j * 0.12, PAL[(i * 2 + j) % 6])
        ctx.set_source_rgb(0.36, 0.20, 0.10); ctx.rectangle(0, 198, w, 10); ctx.fill()
    elif name == "annaprasadam":                 # dining hall from above
        ctx.set_source_rgb(0.90, 0.82, 0.66); ctx.rectangle(0, 0, w, h); ctx.fill()
        ctx.set_source_rgba(0.60, 0.48, 0.30, 0.25)
        for x in range(0, int(w), 55):
            ctx.rectangle(x, 0, 2, h); ctx.fill()
        for r in range(3):
            y = 46 + r * 100
            ctx.set_source_rgb(0.72, 0.60, 0.42); rrect(ctx, 20, y + 12, w - 40, 14, 6); ctx.fill()     # long mat
            for i in range(11):
                x = 52 + i * 78
                ctx.set_source_rgb(0.16, 0.56, 0.26); rrect(ctx, x - 27, y - 14, 54, 38, 10); ctx.fill()  # leaf
                ctx.set_source_rgb(0.98, 0.98, 0.94); ctx.arc(x - 4, y + 4, 11, 0, 2 * math.pi); ctx.fill()
                ctx.set_source_rgb(0.92, 0.62, 0.14); ctx.arc(x + 13, y - 3, 5, 0, 2 * math.pi); ctx.fill()
                ctx.set_source_rgb(0.74, 0.24, 0.12); ctx.arc(x + 14, y + 11, 4, 0, 2 * math.pi); ctx.fill()
                c = PAL[(i + r * 2) % 6]                                                              # diner, from above
                ctx.set_source_rgb(*c); rrect(ctx, x - 20, y + 30, 40, 22, 10); ctx.fill()
                ctx.set_source_rgb(0.20, 0.14, 0.10); ctx.arc(x, y + 36 + 1.5 * math.sin(t * 5 + i + r), 11, 0, 2 * math.pi); ctx.fill()
        for k in range(2):                                                                             # servers walking the aisle
            x = ((t * 70 + k * 430) % (w + 60)) - 30; y = 118 + k * 100
            ctx.set_source_rgb(0.95, 0.95, 0.92); rrect(ctx, x - 16, y - 12, 32, 24, 10); ctx.fill()
            ctx.set_source_rgb(0.20, 0.14, 0.10); ctx.arc(x, y, 10, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(0.70, 0.72, 0.78); ctx.arc(x + 22, y, 10, 0, 2 * math.pi); ctx.fill()
            ctx.set_source_rgb(0.98, 0.98, 0.94); ctx.arc(x + 22, y, 6, 0, 2 * math.pi); ctx.fill()
    elif name == "temple_front":               # front view: white five-tier tower over the main gate, wall, gold dome behind
        ctx.set_source_rgb(0.10, 0.16, 0.38); ctx.rectangle(0, 0, w, 110); ctx.fill()
        ctx.translate(0, 100); h = h - 100
        g = cairo.LinearGradient(0, 0, 0, 330); g.add_color_stop_rgb(0, 0.10, 0.16, 0.38); g.add_color_stop_rgb(0.7, 0.55, 0.36, 0.48); g.add_color_stop_rgb(1, 0.98, 0.66, 0.36)
        ctx.set_source(g); ctx.rectangle(0, 0, w, 340); ctx.fill()
        for i in range(26):                                                              # stars fading at dawn
            ctx.set_source_rgba(1, 1, 1, 0.25 + 0.25 * math.sin(t * 2 + i)); ctx.arc((i * 97.3) % w, (i * 41.7) % 150, 1.8, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.10, 0.26, 0.20)                                             # hills
        ctx.move_to(0, 330); ctx.curve_to(120, 190, 260, 240, 360, 280); ctx.curve_to(480, 200, 640, 170, 760, 250); ctx.curve_to(820, 270, 850, 250, w, 230)
        ctx.line_to(w, 340); ctx.line_to(0, 340); ctx.close_path(); ctx.fill()
        vx = 210                                                                         # gold dome over the inner shrine, seen behind the wall
        glow = cairo.RadialGradient(vx, 250, 10, vx, 250, 150)
        glow.add_color_stop_rgba(0, 1, 0.85, 0.35, 0.55 + 0.12 * math.sin(t * 3)); glow.add_color_stop_rgba(1, 1, 0.8, 0.2, 0)
        ctx.set_source(glow); ctx.arc(vx, 250, 150, 0, 2 * math.pi); ctx.fill()
        for k, (ww, yy, hh) in enumerate(((150, 262, 52), (112, 222, 44), (76, 188, 38))):
            gg = cairo.LinearGradient(vx - ww / 2, 0, vx + ww / 2, 0)
            gg.add_color_stop_rgb(0, 0.80, 0.52, 0.08); gg.add_color_stop_rgb(0.45, 1.0, 0.86, 0.36); gg.add_color_stop_rgb(1, 0.78, 0.50, 0.08)
            ctx.set_source(gg); rrect(ctx, vx - ww / 2, yy, ww, hh, 10); ctx.fill()
        ctx.set_source_rgb(1.0, 0.84, 0.30); ctx.arc(vx, 188, 34, math.pi, 2 * math.pi); ctx.fill()
        ctx.rectangle(vx - 4, 128, 8, 30); ctx.fill(); ctx.arc(vx, 126, 9, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.95, 0.78, 0.25); ctx.rectangle(668, 196, 9, 130); ctx.fill()                  # flag pillar
        ctx.arc(672, 192, 10, 0, 2 * math.pi); ctx.fill()
        wall = cairo.LinearGradient(0, 300, 0, 440); wall.add_color_stop_rgb(0, 0.97, 0.95, 0.90); wall.add_color_stop_rgb(1, 0.84, 0.80, 0.72)
        ctx.set_source(wall); ctx.rectangle(0, 304, w, 136); ctx.fill()                                    # outer wall
        ctx.set_source_rgb(0.74, 0.69, 0.60); ctx.rectangle(0, 304, w, 9); ctx.fill(); ctx.rectangle(0, 356, w, 4); ctx.fill()
        for x in range(18, int(w), 58):
            if 300 < x < 560:
                continue
            ctx.set_source_rgb(0.78, 0.73, 0.64); rrect(ctx, x, 372, 26, 54, 12); ctx.fill()
        cxg = w / 2                                                                      # main gate tower
        ctx.set_source_rgb(0.80, 0.72, 0.58); ctx.rectangle(cxg - 128, 250, 256, 190); ctx.fill()
        ctx.set_source_rgb(0.66, 0.58, 0.45)
        for x in (-112, -72, 56, 96):
            ctx.rectangle(cxg + x, 258, 16, 182); ctx.fill()
        tiers = [(232, 204, 50), (202, 162, 44), (172, 124, 40), (144, 90, 36), (118, 60, 32)]
        for k, (ww, yy, hh) in enumerate(tiers):
            tg = cairo.LinearGradient(cxg - ww / 2, 0, cxg + ww / 2, 0)
            tg.add_color_stop_rgb(0, 0.86, 0.84, 0.80); tg.add_color_stop_rgb(0.5, 1, 1, 0.98); tg.add_color_stop_rgb(1, 0.84, 0.82, 0.78)
            ctx.set_source(tg); ctx.rectangle(cxg - ww / 2, yy, ww, hh); ctx.fill()
            ctx.set_source_rgb(0.72, 0.70, 0.66); ctx.rectangle(cxg - ww / 2 - 6, yy + hh - 7, ww + 12, 7); ctx.fill()
            n = 7 - k
            for j in range(n):                                                           # plain niches, no figures
                x = cxg - ww / 2 + (j + 0.5) * ww / n
                ctx.set_source_rgb(0.80, 0.78, 0.74); rrect(ctx, x - 7, yy + 8, 14, hh - 20, 6); ctx.fill()
        ctx.set_source_rgb(0.97, 0.96, 0.93); rrect(ctx, cxg - 62, 30, 124, 34, 16); ctx.fill()            # barrel roof
        for j in range(7):                                                               # seven gold finials
            x = cxg - 51 + j * 17
            ctx.set_source_rgb(1.0, 0.82, 0.28); ctx.rectangle(x - 2, 14, 4, 18); ctx.fill(); ctx.arc(x, 13, 5, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.20, 0.10, 0.06); rrect(ctx, cxg - 44, 316, 88, 124, 40); ctx.fill()           # doorway
        ctx.rectangle(cxg - 44, 380, 88, 60); ctx.fill()
        dg = cairo.RadialGradient(cxg, 400, 4, cxg, 400, 70); dg.add_color_stop_rgba(0, 1, 0.85, 0.4, 0.9); dg.add_color_stop_rgba(1, 1, 0.7, 0.2, 0)
        ctx.set_source(dg); ctx.rectangle(cxg - 40, 330, 80, 110); ctx.fill()
        for i in range(60):                                                              # festival flower strings and lights
            x = i * w / 59.0
            y = 300 + 12 * abs(math.sin(i * 0.52))
            ctx.set_source_rgb(*((0.98, 0.62, 0.10) if i % 2 else (1.0, 0.86, 0.20))); ctx.arc(x, y, 5, 0, 2 * math.pi); ctx.fill()
        for k, (ww, yy, hh) in enumerate(tiers):
            for sd in (-1, 1):
                tw = 0.5 + 0.5 * math.sin(t * 5 + k * 1.3 + sd)
                ctx.set_source_rgba(1.0, 0.9, 0.5, 0.35 + 0.6 * tw); ctx.arc(cxg + sd * (ww / 2 + 2), yy + 6, 4.5, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(0.72, 0.66, 0.56); ctx.rectangle(0, 440, w, h - 440); ctx.fill()               # plaza
        ctx.set_source_rgba(0.55, 0.50, 0.42, 0.5)
        for y in range(456, int(h), 26):
            ctx.rectangle(0, y, w, 2); ctx.fill()
        for lane, yq in enumerate((468, 498)):                                           # queue lines walking to the gate
            ctx.set_source_rgb(0.40, 0.40, 0.44); ctx.rectangle(0, yq + 14, w, 4); ctx.fill()
            for i in range(30):
                x = (i * 31 + t * (16 + lane * 5) + lane * 13) % (w + 30) - 15
                if abs(x - cxg) < 40 and lane == 0:
                    continue
                _person(ctx, x, yq - 2, 1.0 + lane * 0.15, PAL[(i + lane) % 6])
    elif name == "hundi":                         # brass vessel wrapped in white cloth that rises to the ceiling
        g = cairo.LinearGradient(0, 0, 0, h); g.add_color_stop_rgb(0, 0.20, 0.10, 0.07); g.add_color_stop_rgb(1, 0.32, 0.18, 0.10)
        ctx.set_source(g); ctx.rectangle(0, 0, w, h); ctx.fill()
        for x in (60, 230, w - 270, w - 100):                                            # stone pillars
            pg = cairo.LinearGradient(x, 0, x + 40, 0); pg.add_color_stop_rgb(0, 0.36, 0.26, 0.18); pg.add_color_stop_rgb(0.5, 0.52, 0.40, 0.28); pg.add_color_stop_rgb(1, 0.34, 0.24, 0.16)
            ctx.set_source(pg); ctx.rectangle(x, 30, 40, 430); ctx.fill()
            ctx.set_source_rgb(0.44, 0.33, 0.22); ctx.rectangle(x - 10, 30, 60, 18); ctx.fill(); ctx.rectangle(x - 10, 442, 60, 18); ctx.fill()
        ctx.set_source_rgb(0.14, 0.07, 0.05); ctx.rectangle(0, 0, w, 32); ctx.fill()     # ceiling beam
        cx = w / 2
        lamp = cairo.RadialGradient(cx, 210, 20, cx, 210, 330); lamp.add_color_stop_rgba(0, 1, 0.85, 0.55, 0.30); lamp.add_color_stop_rgba(1, 1, 0.8, 0.4, 0)
        ctx.set_source(lamp); ctx.rectangle(0, 0, w, h); ctx.fill()
        ctx.set_source_rgb(0.85, 0.20, 0.16); ctx.rectangle(cx - 5, 28, 10, 26); ctx.fill()               # tie at the ceiling
        cg = cairo.LinearGradient(cx - 170, 0, cx + 170, 0)
        cg.add_color_stop_rgb(0, 0.80, 0.78, 0.72); cg.add_color_stop_rgb(0.5, 1.0, 0.99, 0.95); cg.add_color_stop_rgb(1, 0.78, 0.76, 0.70)
        ctx.set_source(cg)
        ctx.move_to(cx - 12, 50); ctx.curve_to(cx - 30, 120, cx - 120, 250, cx - 168, 360)
        ctx.curve_to(cx - 172, 410, cx - 120, 432, cx, 434); ctx.curve_to(cx + 120, 432, cx + 172, 410, cx + 168, 360)
        ctx.curve_to(cx + 120, 250, cx + 30, 120, cx + 12, 50); ctx.close_path(); ctx.fill()
        ctx.set_source_rgba(0.62, 0.58, 0.50, 0.55); ctx.set_line_width(3)
        for k in (-0.75, -0.4, 0.0, 0.4, 0.75):
            ctx.move_to(cx + k * 10, 56); ctx.curve_to(cx + k * 60, 180, cx + k * 170, 280, cx + k * 180, 420); ctx.stroke()
        ctx.set_source_rgb(0.85, 0.20, 0.16); rrect(ctx, cx - 172, 352, 344, 16, 8); ctx.fill()           # cloth band
        ctx.set_source_rgb(0.78, 0.55, 0.16); ctx.save(); ctx.translate(cx, 438); ctx.scale(1, 0.2); ctx.arc(0, 0, 150, 0, math.pi); ctx.restore(); ctx.fill()   # brass rim below
        for sd in (-1, 1):                                                               # openings on the sides
            ctx.set_source_rgb(0.12, 0.06, 0.05); ctx.save(); ctx.translate(cx + sd * 96, 286); ctx.rotate(sd * 0.22); ctx.scale(0.42, 1)
            ctx.arc(0, 0, 44, 0, 2 * math.pi); ctx.restore(); ctx.fill()
            for i in range(6):                                                           # offerings going in
                ph = (t * 0.8 + i / 6.0) % 1.0
                x = cx + sd * (300 - 204 * ph); y = 330 - 110 * math.sin(math.pi * ph) - 44 * ph
                if i % 2:
                    ctx.set_source_rgba(0.55, 0.82, 0.55, 1); ctx.save(); ctx.translate(x, y); ctx.rotate(i + t * 3); rrect(ctx, -14, -8, 28, 16, 3); ctx.fill(); ctx.restore()
                else:
                    ctx.set_source_rgb(1.0, 0.82, 0.25); ctx.arc(x, y, 9, 0, 2 * math.pi); ctx.fill()
            for i in range(3):                                                           # devotees on both sides
                x = cx + sd * (300 + i * 46); y = 392 + (i % 2) * 16
                _person(ctx, x, y, 2.3, PAL[(i + (0 if sd < 0 else 3)) % 6])
                ctx.set_source_rgb(0.86, 0.62, 0.44); ctx.set_line_width(10); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.move_to(x - sd * 20, y + 4); ctx.line_to(x - sd * 52, y - 40 + 6 * math.sin(t * 4 + i)); ctx.stroke()
        ctx.set_source_rgb(0.40, 0.28, 0.16); ctx.rectangle(0, 460, w, h - 460); ctx.fill()               # floor
    else:
        ctx.set_source_rgb(*PANEL); ctx.rectangle(0, 0, w, h); ctx.fill()


def draw_card(ctx, card, t, age, col, alpha=1.0, qt=None):
    """Card stage y 428..852. age = seconds since reveal."""
    if not card or card.get("type", "none") == "none":
        return
    sc = pop(age)
    if sc <= 0.04:                               # also avoids a near-zero scale, which makes cairo fail
        return
    cx, cy = W / 2, 640
    ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy)
    ctx.set_source_rgba(*PANEL, 0.96 * alpha); rrect(ctx, 100, 428, 880, 424, 46); ctx.fill()
    ctx.set_source_rgba(*col, 0.95 * alpha); ctx.set_line_width(7); rrect(ctx, 100, 428, 880, 424, 46); ctx.stroke()
    ty = card.get("type", "big")
    label = card.get("label", "")
    if ty == "scene":
        name = card.get("scene", "")
        floor = {"laddu_kitchen": (0.16, 0.09, 0.05), "laddu_counter": (0.74, 0.64, 0.46), "annaprasadam": (0.90, 0.82, 0.66), "temple": (0.07, 0.27, 0.20)}
        SH = 592
        ctx.save(); rrect(ctx, 104, 432, 872, SH, 42); ctx.clip()
        ctx.translate(104, 432)
        if name in floor:
            ctx.set_source_rgb(*floor[name]); ctx.rectangle(0, 0, 872, SH); ctx.fill()
            scene(ctx, name, t, 872, 416)
            fade = cairo.LinearGradient(0, 380, 0, 440); fade.add_color_stop_rgba(0, *floor[name], 0); fade.add_color_stop_rgba(1, *floor[name], 1)
            ctx.set_source(fade); ctx.rectangle(0, 380, 872, 60); ctx.fill()
        else:
            scene(ctx, name, t, 872, SH)
        ctx.restore()
        ctx.save(); rrect(ctx, 104, 432, 872, SH, 42); ctx.clip()
        isp = sprite("illustration", 22, (1, 1, 1), weight=600)
        ctx.set_source_rgba(0.04, 0.05, 0.12, 0.55); rrect(ctx, 952 - isp[1] - 12, 446, isp[1] + 24, 34, 14); ctx.fill()
        put(ctx, isp, 952, 463, "r", alpha=0.85)
        ctx.restore()
        if card.get("big"):
            bsp = sprite(card["big"], 96, YELLOW, max_w=560)
            lsp = sprite(label, 32, WHITE, max_w=560, weight=700) if label else None
            bw = max(bsp[1], lsp[1] if lsp else 0) + 48
            bh = 176 if lsp else 124
            ctx.set_source_rgba(0.04, 0.05, 0.12, 0.90); rrect(ctx, 124, 452, bw, bh, 26); ctx.fill()
            put(ctx, bsp, 148, 512, "l", alpha=alpha)
            if lsp:
                put(ctx, lsp, 150, 592, "l", alpha=alpha)
        elif label:
            lsp = sprite(label, 44, WHITE, max_w=780)
            ctx.set_source_rgba(0.04, 0.05, 0.12, 0.88); rrect(ctx, cx - lsp[1] / 2 - 26, 452, lsp[1] + 52, 82, 24); ctx.fill()
            put(ctx, lsp, cx, 494, alpha=alpha)
        ctx.set_source_rgba(*col, 0.95 * alpha); ctx.set_line_width(7); rrect(ctx, 100, 428, 880, SH + 8, 46); ctx.stroke()
        ctx.restore()
        return
    if ty == "quad":                               # up to four question tiles that pop in one by one
        items = card.get("items", [])[:4]
        if label and qt and t < qt[0]:
            put(ctx, sprite(label, 64, WHITE, max_w=780), cx, 640, alpha=alpha)
        for i, itm in enumerate(items):
            ti = qt[i] if qt and i < len(qt) else None
            k = pop(t - ti, 0.22) if ti is not None else 1.0
            k = min(k, 9.0)
            if k <= 0.03:
                continue
            tx = 126 + (i % 2) * 422; ty_ = 452 + (i // 2) * 190
            ctx.save(); ctx.translate(tx + 203, ty_ + 86); ctx.scale(k, k); ctx.translate(-(tx + 203), -(ty_ + 86))
            ctx.set_source_rgba(1, 1, 1, 0.07); rrect(ctx, tx, ty_, 406, 172, 30); ctx.fill()
            ctx.set_source_rgba(*col, 0.8); ctx.set_line_width(4); rrect(ctx, tx, ty_, 406, 172, 30); ctx.stroke()
            icon(ctx, itm.get("icon", "question"), tx + 84, ty_ + 88, 0.42, t, col)
            put(ctx, sprite(itm.get("label", ""), 44, WHITE, max_w=200), tx + 170, ty_ + 62, "l", alpha=alpha)
            put(ctx, sprite(itm.get("q", "?"), 60, YELLOW, max_w=200, weight=800), tx + 170, ty_ + 124, "l", alpha=alpha)
            ctx.restore()
        ctx.restore()
        return
    if ty == "big":
        put(ctx, sprite(card.get("big", ""), 210, YELLOW, max_w=780), cx, 590 if label else 640, alpha=alpha)
    elif ty == "icon":
        icon(ctx, card.get("icon", "question"), cx, 592 if label else 640, 1.0, t, col)
    elif ty == "versus":
        for side, x in (("left", 320), ("right", 760)):
            v = card.get(side, {})
            put(ctx, sprite(v.get("big", ""), 120, YELLOW if side == "right" else WHITE, max_w=380), x, 570, alpha=alpha)
            put(ctx, sprite(v.get("label", ""), 40, WHITE, max_w=380, weight=700), x, 668, alpha=alpha * 0.9)
        ctx.set_source_rgba(1, 1, 1, 0.25); ctx.set_line_width(4); ctx.move_to(cx, 470); ctx.line_to(cx, 700); ctx.stroke()
        ctx.set_source_rgb(*PANEL); ctx.arc(cx, 580, 40, 0, 2 * math.pi); ctx.fill()
        put(ctx, sprite("VS", 40, col, weight=800), cx, 582, alpha=alpha)
    if label:
        put(ctx, sprite(label, 54, WHITE, max_w=800, hl=card.get("hl", ())), cx, 782, alpha=alpha)
    ctx.restore()


def render(ep, chars, L, total, mouths, out, fps, audio=None, stills=None, cover=None):
    order = list(chars.keys())
    left = next(k for k in order if chars[k].get("side") == "left")
    right = next(k for k in order if chars[k].get("side") == "right")
    board = ep.get("board") or (["CONFIRMED", "NOT CONFIRMED"] if ep.get("format") == "trending" else ["REAL SCIENCE", "IMAGINATION"])
    tagmap = {"real": 0, "confirmed": 0, "imagination": 1, "unconfirmed": 1, "rumour": 1}
    chapters = []
    for it in L:
        c = it["ln"].get("chapter")
        if c and (not chapters or chapters[-1][1] != c):
            chapters.append((it["start"], c))
    bg = make_bg()
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    title_sp = sprite(ep["title"], 76, INK, max_w=860)
    nfr = int(total * fps)

    def frame(t, is_cover=False):
        ctx.set_source_surface(bg, 0, 0); ctx.paint()
        cur = next((it for it in L if it["start"] <= t < it["end"] + 0.0), None)
        last = max((it for it in L if it["start"] <= t), key=lambda it: it["start"], default=L[0])
        spk = cur["ln"]["who"] if cur else None
        # progress + chapter
        ctx.set_source_rgba(1, 1, 1, 0.12); rrect(ctx, 60, 118, W - 120, 10, 5); ctx.fill()
        ctx.set_source_rgb(*YELLOW); rrect(ctx, 60, 118, max(10, (W - 120) * min(1, t / (total - 1.0))), 10, 5); ctx.fill()
        ci = max((i for i, c in enumerate(chapters) if c[0] <= t), default=0) if chapters else 0
        if chapters:
            put(ctx, sprite(f"{ci + 1:02d} · {chapters[ci][1]}", 30, (0.72, 0.78, 0.95), weight=600), 62, 160, "l")
            put(ctx, sprite(f"{ci + 1}/{len(chapters)}", 30, YELLOW, weight=700), W - 62, 160, "r")
        # pinned title
        tw = title_sp[1] + 70
        ctx.set_source_rgb(*YELLOW); rrect(ctx, (W - tw) / 2, 192, tw, 112, 30); ctx.fill()
        put(ctx, title_sp, W / 2, 252)
        # scoreboard
        counts = [0, 0]; pulse = [9.0, 9.0]
        n_tagged = sum(1 for it in L if tagmap.get(it["ln"].get("tag", "")) == 0)
        for it in L:
            k = tagmap.get(it["ln"].get("tag", ""))
            if k is not None and it["reveal"] <= t:
                counts[k] += 1; pulse[k] = min(pulse[k], t - it["reveal"])
                if ep.get("board_mode") == "countdown":
                    pulse[1] = min(pulse[1], t - it["reveal"])
        for k, (bx, bc) in enumerate(((70, GREEN), (550, PURPLE))):
            p = 1 + 0.10 * max(0, 1 - pulse[k] / 0.35)
            ctx.save(); ctx.translate(bx + 230, 366); ctx.scale(p, p); ctx.translate(-(bx + 230), -366)
            ctx.set_source_rgba(*PANEL, 0.95); rrect(ctx, bx, 330, 460, 72, 36); ctx.fill()
            ctx.set_source_rgba(*bc, 0.9); ctx.set_line_width(4); rrect(ctx, bx, 330, 460, 72, 36); ctx.stroke()
            ctx.set_source_rgb(*bc); ctx.arc(bx + 40, 366, 13, 0, 2 * math.pi); ctx.fill()
            put(ctx, sprite(board[k], 30, WHITE, weight=700, max_w=300), bx + 66, 368, "l")
            ctx.set_source_rgb(*bc); ctx.arc(bx + 414, 366, 26, 0, 2 * math.pi); ctx.fill()
            shown_n = counts[k]
            if k == 1 and ep.get("board_mode") == "countdown":
                shown_n = n_tagged - counts[0]
            put(ctx, sprite(str(shown_n), 34, INK, weight=800), bx + 414, 368)
            ctx.restore()
        # card: the newest revealed one
        shown = [it for it in L if it["ln"].get("card") and it["reveal"] <= t]
        if shown:
            it = shown[-1]
            qt_ = [c0 for c0, c in it["chunks"] if c.rstrip().endswith("?")]
            draw_card(ctx, it["ln"]["card"], t, t - it["reveal"], hexrgb(chars[it["ln"]["who"]]["color"]), qt=qt_)
        elif L and L[0]["ln"].get("card"):
            draw_card(ctx, L[0]["ln"]["card"], t, t + 0.3, hexrgb(chars[L[0]["ln"]["who"]]["color"]))
        # characters
        ref = cur or last
        for who, cx, face in ((left, 300, 1), (right, 780, -1)):
            sp_ = spk == who
            m = 0.0
            if sp_:
                tb = mouths[cur["ln"]["id"]]; fi = int((t - cur["start"]) * fps)
                m = float(tb[min(fi, len(tb) - 1)])
            asking = sp_ and "?" in cur["ln"]["text"]
            ln_ = ref["ln"]; is_spk = ln_["who"] == who
            role = chars[who].get("role")
            emo = (ln_.get("emo") or {}).get(who); act = (ln_.get("act") or {}).get(who, "")
            since = t - ref["start"]
            revealed = t >= ref["reveal"] and ln_.get("card")
            if not emo:                                   # automatic acting when the script gives none
                if is_spk and role == "asker":
                    emo = "curious" if "?" in ln_["text"] else "happy"
                elif is_spk:
                    emo = "proud" if (ln_.get("tag") and revealed) else "happy"
                    since = t - ref["reveal"] if emo == "proud" else since
                elif role == "asker" and ln_.get("tag") and revealed:
                    emo = "shock"; since = t - ref["reveal"]
                else:
                    emo = "neutral"
            elif emo in ("shock", "laugh", "proud") and not is_spk and ln_.get("card"):
                since = t - ref["reveal"]
                if not revealed:
                    emo, act = "neutral", ""
            if not act:
                if is_spk and role == "knower" and revealed and ln_["card"].get("type") != "none" and t < ref["end"]:
                    act = "point_up"
                elif emo == "shock" and since < 1.3:
                    act = "hands_up"
                elif emo == "think":
                    act = "chin"
            character(ctx, chars[who], cx, 1400, 0.98 if sp_ else 0.90, t, sp_, m, asking, face, emo, act, max(0.0, since))
            nm = sprite(chars[who]["name"], 30, hexrgb(chars[who]["color"]), weight=700)
            put(ctx, nm, cx, 1446 - 0, alpha=0.0)  # name tags off by default (kept for layouts that want them)
        # captions (never below SAFE_BOTTOM)
        if is_cover:
            en = sprite(ep.get("title_en", ""), 50, INK, max_w=820, weight=800)
            bw = en[1] + 60
            ctx.set_source_rgb(*WHITE); rrect(ctx, W / 2 - bw / 2, 1436, bw, 92, 28); ctx.fill()
            put(ctx, en, W / 2, 1484)
        elif cur:
            col = hexrgb(chars[spk]["color"])
            ck = [c for c in cur["chunks"] if c[0] <= t]
            if ck:
                c0, txt = ck[-1]
                txt = txt.replace("...", "…")
                sp = sprite(txt, 74, INK, hl=cur["ln"].get("hl", ()), hl_color=(0.55, 0.05, 0.10), max_w=800)
                s = 0.86 + 0.14 * pop(t - c0, 0.16)
                bw, bh = sp[1] + 64, 118
                ctx.save(); ctx.translate(W / 2 - 20, 1472); ctx.scale(s, s)
                ctx.set_source_rgb(*col); rrect(ctx, -bw / 2, -bh / 2, bw, bh, 30); ctx.fill()
                put(ctx, sp, 0, 2)
                ctx.restore()
            # English subtitle: only the part the voice has reached
            en = cur["en"]
            if en:
                show = en[0] if (cur["pause_end"] and t < cur["pause_end"] and len(en) > 1) else " ".join(en) if not cur["pause_end"] else "… ".join(en)
                words, rows = show.split(), [show]
                if measure(show, 38, 600) > 820 and len(words) > 3:
                    best = min(range(1, len(words)), key=lambda i: abs(measure(" ".join(words[:i]), 38, 600) - measure(" ".join(words[i:]), 38, 600)))
                    rows = [" ".join(words[:best]), " ".join(words[best:])]
                for ri, row in enumerate(rows):
                    put(ctx, sprite(row, 38, WHITE, max_w=840, weight=600), W / 2 - 20, (1556 if len(rows) == 2 else 1572) + ri * 44, alpha=0.95)
        return surf

    if cover:
        it = max(L, key=lambda it: (it["ln"].get("card", {}).get("cover", 0), -it["start"]))
        frame(it["reveal"] + 0.6, True)
        surf.write_to_png(cover + ".png")
        Image.open(cover + ".png").convert("RGB").save(cover, quality=92); os.remove(cover + ".png")
        print("cover ->", cover)
    if stills:
        os.makedirs(stills, exist_ok=True)
        for it in L:
            frame(min(it["end"] - 0.05, it["reveal"] + 0.45))
            surf.write_to_png(os.path.join(stills, f"line_{it['ln']['id']}.png"))
        print("stills ->", stills)
    if not out:
        return
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(nfr):
        frame(i / fps)
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close(); p.wait()
    print(f"wrote {out}  {nfr} frames  {total:.1f} s")


def apply_variant(ep, name):
    v = ep.get("variants", {}).get(name)
    if not v:
        sys.exit(f"variant {name} not in lines.json")
    for k in ("title", "title_en"):
        if k in v:
            ep[k] = v[k]
    by = {l["id"]: l for l in ep["lines"]}
    for lid, patch in v.get("lines", {}).items():
        by[lid].update(patch)
    return ep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", required=True); ap.add_argument("--out", default="")
    ap.add_argument("--voice", default=""); ap.add_argument("--variant", default="")
    ap.add_argument("--music", default="auto"); ap.add_argument("--stills", default="")
    ap.add_argument("--cover", default=""); ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--characters", default=os.path.join(ASSETS, "characters.json"))
    ap.add_argument("--track", default="", help="one-take voice track (voice_block/full.wav) for the whole script")
    ap.add_argument("--align", default="", help="optional align.json from gemini_align.py, used as a hint")
    ap.add_argument("--timings", default="", help="only print/write the line timings found in --track, no video")
    a = ap.parse_args()
    ep = json.load(open(os.path.join(a.ep, "lines.json"), encoding="utf-8"))
    if a.variant:
        ep = apply_variant(ep, a.variant)
    chars = json.load(open(a.characters, encoding="utf-8"))["characters"]
    durs = {}
    if a.voice:
        dp = os.path.join(a.voice, "durations.json")
        durs = json.load(open(dp)) if os.path.exists(dp) else {}
        for ln in ep["lines"]:
            p = os.path.join(a.voice, ln.get("voice_id", ln["id"]) + ".wav")
            if not os.path.exists(p):
                sys.exit(f"missing voice file {p}")
            with wave.open(p, "rb") as w:
                durs[ln["id"]] = w.getnframes() / w.getframerate()
    track = None
    if a.track:
        track = read_wav(a.track)
        al = None
        if a.align and os.path.exists(a.align):
            al = json.load(open(a.align)); al = al.get("lines", al) if isinstance(al, dict) else al
        segs = segment_track(track, ep, al)
        L, total = build_timeline_track(ep, segs)
        if a.timings:
            json.dump([{"id": it["ln"]["id"], "who": it["ln"]["who"], "start": round(it["start"], 2), "end": round(it["end"], 2),
                        "reveal": round(it["reveal"], 2)} for it in L], open(a.timings, "w"), indent=1)
    else:
        L, total = build_timeline(ep, durs)
    env, audio = {}, None
    if track is not None and a.out:
        events = []; seen = None
        for it in L:
            if it["ln"].get("card"):
                events.append((it["reveal"], "pop"))
            if it["ln"].get("tag"):
                events.append((it["reveal"] + 0.08, "ding"))
            if it["ln"].get("chapter") and it["ln"]["chapter"] != seen:
                seen = it["ln"]["chapter"]; events.append((max(0, it["start"] - 0.05), "whoosh"))
        audio = os.path.splitext(a.out)[0] + "_mix.wav"
        env = build_audio_track(L, total, track, a.music, audio, events)
    if a.voice and a.out and track is None:
        events = []
        seen = None
        for it in L:
            if it["ln"].get("card"):
                events.append((it["reveal"], "pop"))
            if it["ln"].get("tag"):
                events.append((it["reveal"] + 0.08, "ding"))
            if it["ln"].get("chapter") and it["ln"]["chapter"] != seen:
                seen = it["ln"]["chapter"]; events.append((max(0, it["start"] - 0.05), "whoosh"))
        audio = os.path.splitext(a.out)[0] + "_mix.wav"
        env = build_audio(L, total, a.voice, a.music, audio, events)
    mouths = mouth_fn(L, env, a.fps)
    timing = {"total": round(total, 2), "lines": [{"id": it["ln"]["id"], "who": it["ln"]["who"], "start": round(it["start"], 2),
              "end": round(it["end"], 2), "reveal": round(it["reveal"], 2)} for it in L]}
    if a.out:
        json.dump(timing, open(os.path.splitext(a.out)[0] + "_timing.json", "w"), indent=1)
    render(ep, chars, L, total, mouths, a.out, a.fps, audio, a.stills, a.cover)
    print(f"length {total:.1f} s, {len(L)} lines, hook ends at {L[0]['end']:.1f} s")


if __name__ == "__main__":
    main()
