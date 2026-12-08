#!/usr/bin/env python3
"""Astral Age Sprint — builds video.mp4 (60 s, 720x1280, 24 fps) from scratch.

All visuals are procedural PIL/numpy art (nebula gradients, star fields,
chrome geometry, glowing runes, hooded-traveller silhouette). All audio is
numpy-synthesized pad chords + sparkle arpeggio. No external assets, no
sampled music, no borrowed footage/art, no real people.

Run:  python3 generate_video.py
Needs: Python 3, PIL, numpy, ffmpeg on PATH.
Outputs (next to this file): video.mp4 (H.264 + AAC, vertical 720x1280).
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
SHOT_LEN = 7.5            # 8 shots of 7.5 s
FADE = 0.5                # crossfade seconds at shot boundaries
HERE = os.path.dirname(os.path.abspath(__file__))

rng = np.random.default_rng(20261208)

# ---------------------------------------------------------------- palette
INK = (6, 5, 14)          # silhouette near-black
CYAN = (90, 220, 255)
MAGENTA = (255, 90, 200)
VIOLET = (170, 110, 255)
GOLD = (255, 200, 120)
SILVER_HI = (235, 242, 255)
SILVER_MID = (150, 160, 195)
SILVER_LO = (58, 66, 96)

# ---------------------------------------------------------------- nebula base
def _radial_blob(yy, xx, cx, cy, r, color):
    d2 = ((xx - cx) ** 2 + (yy - cy) ** 2) / (r * r)
    g = np.exp(-d2 * 2.2)[..., None]
    return g * np.array(color, dtype=np.float64)

def make_nebula():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    # vertical sky gradient: deep indigo top -> violet -> warm magenta bottom
    t = (yy / H)[..., None]
    top = np.array([16, 8, 42], dtype=np.float64)
    mid = np.array([52, 16, 88], dtype=np.float64)
    bot = np.array([96, 22, 78], dtype=np.float64)
    base = np.where(t < 0.55,
                    top + (mid - top) * (t / 0.55),
                    mid + (bot - mid) * ((t - 0.55) / 0.45))
    base += _radial_blob(yy, xx, 200, 300, 420, (150, 40, 130))   # magenta cloud
    base += _radial_blob(yy, xx, 560, 620, 460, (30, 90, 160))    # teal cloud
    base += _radial_blob(yy, xx, 360, 950, 500, (120, 40, 150))   # violet low cloud
    base += _radial_blob(yy, xx, 620, 180, 300, (90, 60, 170))    # violet top-right
    base += _radial_blob(yy, xx, 120, 1050, 380, (150, 70, 60))   # warm ember low-left
    # fine mottling so gradients never band
    base += rng.normal(0, 3.0, (H, W, 1))
    return np.clip(base, 0, 255).astype(np.uint8)

NEBULA = make_nebula()

# ---------------------------------------------------------------- stars
NSTARS = 420
STAR_X = rng.integers(0, W, NSTARS)
STAR_Y = rng.integers(0, H, NSTARS)
STAR_R = rng.choice([1, 1, 1, 2, 2, 3], NSTARS)
STAR_PH = rng.uniform(0, 2 * math.pi, NSTARS)
STAR_SP = rng.uniform(0.3, 1.6, NSTARS)
STAR_C = rng.choice([0, 1, 2], NSTARS)  # 0 white, 1 cyan tint, 2 warm tint

def star_layer(t):
    """Twinkling star field as an RGB image (black background)."""
    br = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * math.pi * STAR_SP * t + STAR_PH))
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    vals = (br * 255).astype(np.uint8)
    for ci, col in enumerate([(255, 255, 255), (170, 225, 255), (255, 225, 190)]):
        m = STAR_C == ci
        xs, ys = STAR_X[m], STAR_Y[m]
        v = vals[m]
        arr[ys, xs, 0] = (v.astype(int) * col[0] // 255).astype(np.uint8)
        arr[ys, xs, 1] = (v.astype(int) * col[1] // 255).astype(np.uint8)
        arr[ys, xs, 2] = (v.astype(int) * col[2] // 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB")
    return img.filter(ImageFilter.GaussianBlur(0.6))

def apply_glow(img, glow_layer, radius=6, strength=1.0):
    """Screen-blend a blurred copy of glow_layer (RGBA) onto img."""
    if glow_layer is None:
        return img
    g = glow_layer.filter(ImageFilter.GaussianBlur(radius))
    rgb = Image.new("RGB", img.size, (0, 0, 0))
    rgb.paste(g, (0, 0), g)
    out = ImageChops.screen(img, rgb)
    if strength != 1.0:
        out = Image.blend(img, out, strength)
    return out

def vignette(img):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    dx = (xx - W / 2) / (W / 2)
    dy = (yy - H / 2) / (H / 2)
    d = np.sqrt(dx * dx + dy * dy)
    mask = np.clip(1.0 - 0.38 * np.clip(d - 0.55, 0, None) ** 1.6, 0.55, 1.0)
    arr = np.asarray(img).astype(np.float64) * mask[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

# ---------------------------------------------------------------- chrome
def chrome_poly(img, pts, glow=None):
    """Fill a polygon with a vertical chrome gradient + bright edge."""
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
    if x1 <= x0 or y1 <= y0:
        return
    grad = np.zeros((y1 - y0, x1 - x0, 3), dtype=np.uint8)
    tt = np.linspace(0, 1, y1 - y0)[:, None, None]
    # chrome bands: bright - dark - bright - dark
    band = np.array([SILVER_HI, SILVER_LO, SILVER_HI, SILVER_MID, SILVER_LO],
                    dtype=np.float64)
    pos = np.array([0.0, 0.28, 0.5, 0.74, 1.0])
    for c in range(3):
        grad[:, :, c] = np.interp(tt[:, 0, 0], pos, band[:, c])[:, None]
    gimg = Image.fromarray(grad, "RGB")
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - x0, y - y0) for x, y in pts], fill=255)
    img.paste(gimg, (x0, y0), mask)
    d = ImageDraw.Draw(img)
    d.line(pts + [pts[0]], fill=(255, 255, 255), width=2)
    if glow is not None:
        gd = ImageDraw.Draw(glow)
        gd.line(pts + [pts[0]], fill=CYAN + (160,), width=3)

# ---------------------------------------------------------------- runes
# Invented angular glyphs: each is a list of segments in unit coords (0..1).
RUNES = [
    [(0.5, 0.05), (0.5, 0.95), (0.5, 0.35), (0.85, 0.15)],
    [(0.2, 0.1), (0.2, 0.9), (0.2, 0.1), (0.8, 0.5), (0.2, 0.9), (0.8, 0.9)],
    [(0.5, 0.05), (0.15, 0.95), (0.85, 0.95), (0.5, 0.05)],
    [(0.15, 0.2), (0.85, 0.2), (0.85, 0.8), (0.15, 0.8), (0.15, 0.2)],
    [(0.5, 0.05), (0.5, 0.95), (0.15, 0.3), (0.85, 0.3)],
    [(0.2, 0.9), (0.5, 0.1), (0.8, 0.9), (0.2, 0.55), (0.8, 0.55)],
    [(0.5, 0.1), (0.85, 0.5), (0.5, 0.9), (0.15, 0.5), (0.5, 0.1)],
    [(0.2, 0.15), (0.8, 0.85), (0.8, 0.15), (0.2, 0.85)],
    [(0.5, 0.05), (0.5, 0.95), (0.5, 0.5), (0.9, 0.2), (0.5, 0.5), (0.1, 0.2)],
    [(0.15, 0.15), (0.85, 0.15), (0.5, 0.5), (0.85, 0.85), (0.15, 0.85)],
    [(0.5, 0.05), (0.85, 0.95), (0.15, 0.95), (0.85, 0.35), (0.15, 0.35)],
    [(0.2, 0.2), (0.2, 0.8), (0.8, 0.8), (0.8, 0.2), (0.5, 0.5)],
]

def draw_rune(d, glow_d, cx, cy, size, angle, color, width=3):
    """Draw one glyph rotated by angle (radians) on draw + glow draw."""
    glyph = RUNES[int(abs(hash((round(cx), round(cy)))) % len(RUNES))]
    ca, sa = math.cos(angle), math.sin(angle)
    pts = []
    for (ux, uy) in glyph:
        x = (ux - 0.5) * size
        y = (uy - 0.5) * size
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    for i in range(0, len(pts) - 1, 2):
        pass
    # segments are pairs (p0,p1),(p2,p3),...
    for i in range(0, len(pts) - 1, 2):
        p0, p1 = pts[i], pts[i + 1]
        if glow_d is not None:
            glow_d.line([p0, p1], fill=color + (170,), width=width + 4)
        d.line([p0, p1], fill=color, width=width)

def rune_ring(d, glow_d, cx, cy, radius, t, n=12, size=46, spin=0.12):
    for k in range(n):
        a = 2 * math.pi * k / n + t * spin
        x = cx + radius * math.cos(a)
        y = cy + radius * 0.62 * math.sin(a)  # squashed ellipse for perspective
        col = CYAN if k % 3 else (MAGENTA if k % 3 == 1 else GOLD)
        draw_rune(d, glow_d, x, y, size, a + math.pi / 2, col, width=3)

# ---------------------------------------------------------------- traveller
def draw_traveller(img, glow, cx, feet_y, h, pose="back", t=0.0, rim=CYAN):
    """Original hooded-traveller silhouette. pose: back | front | side | reach."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA") if glow is not None else None
    s = h / 480.0
    # robe
    robe = [
        (cx - 0.16 * h, feet_y - 0.80 * h),
        (cx + 0.16 * h, feet_y - 0.80 * h),
        (cx + 0.13 * h, feet_y - 0.45 * h),
        (cx + 0.24 * h, feet_y - 0.02 * h),
        (cx + 0.20 * h, feet_y),
        (cx - 0.20 * h, feet_y),
        (cx - 0.24 * h, feet_y - 0.02 * h),
        (cx - 0.13 * h, feet_y - 0.45 * h),
    ]
    if pose == "side":
        # one leg stepping forward, robe split at the hem
        robe = [
            (cx - 0.14 * h, feet_y - 0.80 * h),
            (cx + 0.15 * h, feet_y - 0.80 * h),
            (cx + 0.12 * h, feet_y - 0.45 * h),
            (cx + 0.30 * h, feet_y - 0.05 * h),
            (cx + 0.26 * h, feet_y),
            (cx + 0.05 * h, feet_y - 0.10 * h),
            (cx - 0.10 * h, feet_y),
            (cx - 0.16 * h, feet_y - 0.40 * h),
        ]
    d.polygon(robe, fill=INK + (255,))
    # hood: rounded head + pointed tip
    hx, hy = cx, feet_y - 0.88 * h
    if pose == "side":
        hx += 0.03 * h
    d.ellipse([hx - 0.135 * h, hy - 0.15 * h, hx + 0.135 * h, hy + 0.13 * h],
              fill=INK + (255,))
    tip = (hx + (0.05 * h if pose == "side" else 0.0), hy - 0.24 * h)
    d.polygon([(hx - 0.10 * h, hy - 0.10 * h), tip, (hx + 0.10 * h, hy - 0.10 * h)],
              fill=INK + (255,))
    # face shadow + glowing eyes for the front pose only (back/reach stay faceless)
    if pose == "front":
        d.ellipse([hx - 0.085 * h, hy - 0.10 * h, hx + 0.085 * h, hy + 0.09 * h],
                  fill=(2, 2, 8, 255))
        if gd is not None:
            for ex in (-0.035, 0.035):
                gd.ellipse([hx + ex * h - 7, hy - 0.03 * h - 7,
                            hx + ex * h + 7, hy - 0.03 * h + 7],
                           fill=CYAN + (220,))
        d.ellipse([hx - 0.035 * h - 3, hy - 0.03 * h - 3,
                   hx - 0.035 * h + 3, hy - 0.03 * h + 3], fill=CYAN)
        d.ellipse([hx + 0.035 * h - 3, hy - 0.03 * h - 3,
                   hx + 0.035 * h + 3, hy - 0.03 * h + 3], fill=CYAN)
    # rim light: left edge cyan, right edge magenta
    if gd is not None:
        gd.line([(cx - 0.135 * h, hy - 0.10 * h), (cx - 0.16 * h, feet_y - 0.80 * h),
                 (cx - 0.13 * h, feet_y - 0.45 * h), (cx - 0.235 * h, feet_y - 0.02 * h)],
                fill=rim + (200,), width=4)
        gd.line([(cx + 0.135 * h, hy - 0.10 * h), (cx + 0.16 * h, feet_y - 0.80 * h),
                 (cx + 0.13 * h, feet_y - 0.45 * h), (cx + 0.235 * h, feet_y - 0.02 * h)],
                fill=MAGENTA + (170,), width=3)
    # staff with glowing orb, held close to the robe's edge
    sx = cx + 0.175 * h
    d.line([(sx, feet_y - 0.55 * h), (sx + 0.02 * h, feet_y - 1.06 * h)],
           fill=INK + (255,), width=max(3, int(5 * s)))
    ox, oy = sx + 0.02 * h, feet_y - 1.10 * h
    if gd is not None:
        gd.ellipse([ox - 26, oy - 26, ox + 26, oy + 26], fill=GOLD + (200,))
    d.ellipse([ox - 13, oy - 13, ox + 13, oy + 13], fill=GOLD)
    d.ellipse([ox - 6, oy - 6, ox + 6, oy + 6], fill=(255, 250, 220))
    if pose == "reach":
        # raised arm toward the sky
        d.line([(cx - 0.14 * h, feet_y - 0.72 * h), (cx - 0.30 * h, feet_y - 1.02 * h)],
               fill=INK + (255,), width=max(4, int(9 * s)))

# ---------------------------------------------------------------- shots
def base_frame(t):
    """Nebula background with slow drift + twinkling stars."""
    dx = int(10 * math.sin(t * 0.05))
    dy = int(14 * math.sin(t * 0.031 + 1.0))
    bg = np.roll(np.roll(NEBULA, dy, axis=0), dx, axis=1)
    img = Image.fromarray(bg, "RGB")
    stars = star_layer(t)
    img = ImageChops.screen(img, stars)
    return img

def shot1(img, glow, lt, t):
    """Opening: hooded traveller, back to camera, on a chrome disc, rune ring."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    # glowing orb low in the sky
    ox, oy = 150, 260
    gd.ellipse([ox - 60, oy - 60, ox + 60, oy + 60], fill=(200, 120, 255, 160))
    d.ellipse([ox - 34, oy - 34, ox + 34, oy + 34], fill=(235, 200, 255))
    # chrome disc platform
    d.ellipse([110, 1030, 610, 1120], fill=(20, 18, 40, 255))
    chrome_poly(img, [(130, 1062), (590, 1062), (610, 1085), (110, 1085)], glow)
    # rune ring lying on the disc
    for k in range(8):
        a = 2 * math.pi * k / 8 + lt * 0.15
        x = 360 + 215 * math.cos(a)
        y = 1075 + 26 * math.sin(a)
        draw_rune(d, gd, x, y, 34, a, CYAN if k % 2 else MAGENTA, width=3)
    draw_traveller(img, glow, 360, 1060, 470, pose="back", t=t)

def _octahedron(cx, cy, r, t):
    verts = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    edges = [(0, 2), (0, 3), (0, 4), (0, 5), (1, 2), (1, 3), (1, 4), (1, 5),
             (2, 4), (2, 5), (3, 4), (3, 5)]
    a, b = t * 0.55, t * 0.32
    pts = []
    for (x, y, z) in verts:
        x1 = x * math.cos(a) - z * math.sin(a)
        z1 = x * math.sin(a) + z * math.cos(a)
        y1 = y * math.cos(b) - z1 * math.sin(b)
        z2 = y * math.sin(b) + z1 * math.cos(b)
        pts.append((cx + x1 * r, cy + y1 * r * 0.9))
    return pts, edges

def shot2(img, glow, lt, t):
    """Chrome octahedron over a synthwave sun and grid horizon."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    horizon = 820
    # synthwave sun: striped disc
    sx, sy, sr = 360, 700, 210
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 120, 60, 255))
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], outline=(255, 220, 150, 255), width=4)
    for i, yy in enumerate(range(sy - 40, sy + sr, 26)):
        wdt = 4 + i * 3
        sd.rectangle([sx - sr - 10, yy, sx + sr + 10, yy + wdt], fill=(16, 8, 42, 255))
    img.paste(Image.alpha_composite(img.convert("RGBA"), sun).convert("RGB"), (0, 0))
    gd.ellipse([sx - sr - 30, sy - sr - 30, sx + sr + 30, sy + sr + 30],
               outline=MAGENTA + (120,), width=10)
    # perspective grid
    for k in range(-9, 10):
        d.line([(360 + k * 42, horizon), (360 + k * 150, H)], fill=(120, 60, 180, 200), width=2)
    yy = horizon
    gap = 14
    while yy < H:
        d.line([(0, yy), (W, yy)], fill=(150, 80, 220, 170), width=2)
        gap *= 1.35
        yy += gap
    # chrome octahedron
    pts, edges = _octahedron(360, 470, 190, t)
    for (i, j) in edges:
        gd.line([pts[i], pts[j]], fill=CYAN + (150,), width=4)
        d.line([pts[i], pts[j]], fill=(235, 245, 255), width=3)
    for p in pts:
        d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=GOLD)

def shot3(img, glow, lt, t):
    """Rotating rune ring around a glowing orb; traveller reaching up."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    cx, cy = 360, 540
    # light beams
    for k in range(6):
        a = math.pi * k / 3 + lt * 0.1
        x2 = cx + 620 * math.cos(a)
        y2 = cy + 620 * math.sin(a)
        d.line([(cx, cy), (x2, y2)], fill=(170, 110, 255, 60), width=14)
    # central orb
    gd.ellipse([cx - 130, cy - 130, cx + 130, cy + 130], fill=(190, 120, 255, 170))
    d.ellipse([cx - 88, cy - 88, cx + 88, cy + 88], fill=(245, 225, 255))
    d.ellipse([cx - 55, cy - 55, cx + 55, cy + 55], fill=(255, 255, 255))
    rune_ring(d, gd, cx, cy, 300, t, n=12, size=52)
    # inner counter-rotating ring
    rune_ring(d, gd, cx, cy, 185, -t, n=8, size=34, spin=0.2)
    draw_traveller(img, glow, 360, 1150, 300, pose="reach", t=t)

def shot4(img, glow, lt, t):
    """Chrome crystal monolith with floating shards and light beams."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    cx = 360
    # beams
    for x in (240, 360, 480):
        d.polygon([(x - 18, 1280), (x + 18, 1280), (x + 40, 240), (x - 40, 240)],
                  fill=(150, 90, 255, 40))
    # monolith facets
    chrome_poly(img, [(cx - 95, 1080), (cx - 130, 620), (cx, 300), (cx + 130, 620),
                      (cx + 95, 1080)], glow)
    chrome_poly(img, [(cx, 300), (cx + 130, 620), (cx + 40, 700), (cx, 560)], glow)
    d.line([(cx, 300), (cx, 1080)], fill=(255, 255, 255), width=3)
    # glowing tip
    gd.ellipse([cx - 46, 254, cx + 46, 346], fill=MAGENTA + (200,))
    d.ellipse([cx - 20, 280, cx + 20, 320], fill=(255, 240, 250))
    # floating shards
    for k in range(7):
        a = t * 0.25 + k * 0.9
        x = cx + 230 * math.cos(a)
        y = 640 + 300 * math.sin(a * 1.3)
        s = 26 + 10 * math.sin(a * 2)
        chrome_poly(img, [(x, y - s), (x + s * 0.7, y), (x, y + s), (x - s * 0.7, y)], glow)
    # runes drifting up the monolith
    for k in range(5):
        y = 1000 - ((lt * 60 + k * 160) % 720)
        draw_rune(d, gd, cx - 170 + (k % 2) * 340, y, 40, t * 0.3 + k,
                  VIOLET if k % 2 else CYAN, width=3)

def shot5(img, glow, lt, t):
    """Traveller walking through a glowing rune portal."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    cx, cy, r = 360, 620, 330
    # bright interior
    gd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 60, 200, 120))
    d.ellipse([cx - r + 26, cy - r + 26, cx + r - 26, cy + r - 26],
              outline=(255, 200, 240, 255), width=3)
    # portal ring
    gd.ellipse([cx - r - 18, cy - r - 18, cx + r + 18, cy + r + 18],
               outline=GOLD + (190,), width=16)
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10],
              outline=(255, 235, 180), width=6)
    # runes on the ring
    for k in range(10):
        a = 2 * math.pi * k / 10 + lt * 0.2
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        draw_rune(d, gd, x, y, 44, a + math.pi / 2, GOLD if k % 2 else MAGENTA, width=3)
    # rays
    for k in range(8):
        a = math.pi * k / 4 + 0.2
        d.line([(cx, cy), (cx + 700 * math.cos(a), cy + 700 * math.sin(a))],
               fill=(255, 180, 120, 35), width=10)
    bob = 12 * math.sin(t * 2.2)
    draw_traveller(img, glow, 360 + 26 * math.sin(t * 1.1), 1000 + bob, 430,
                   pose="side", t=t)

def shot6(img, glow, lt, t):
    """Close-up: hooded traveller, face in shadow, glowing eyes, star map."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    # constellation lines around the head
    pts = []
    for k in range(9):
        a = -0.4 + k * 0.42 + lt * 0.06
        rr = 300 + 60 * math.sin(k * 2.1)
        pts.append((360 + rr * math.cos(a), 430 + rr * 0.8 * math.sin(a)))
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=(140, 200, 255, 160), width=2)
    for p in pts:
        gd.ellipse([p[0] - 12, p[1] - 12, p[0] + 12, p[1] + 12], fill=CYAN + (180,))
        d.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=(255, 255, 255))
    # orbiting runes
    rune_ring(d, gd, 360, 470, 330, t, n=9, size=40, spin=0.15)
    # big front-facing traveller, head and shoulders fill the frame
    draw_traveller(img, glow, 360, 1180, 700, pose="front", t=t, rim=MAGENTA)

def shot7(img, glow, lt, t):
    """Wide shot: traveller on a cliff edge under a huge ringed planet."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    px, py, pr = 360, 330, 240
    # planet ring (back half)
    d.ellipse([px - 380, py - 62, px + 380, py + 62], outline=(255, 210, 160, 220), width=10)
    # planet disc: radial gradient
    yy, xx = np.mgrid[0:2 * pr, 0:2 * pr].astype(np.float64)
    dd = np.sqrt((xx - pr) ** 2 + (yy - pr) ** 2) / pr
    disc = np.zeros((2 * pr, 2 * pr, 3), dtype=np.uint8)
    for c, (a, b) in enumerate([(250, 120), (170, 70), (110, 160)]):
        disc[:, :, c] = np.clip(a + (b - a) * np.clip(dd, 0, 1), 0, 255)
    disc_img = Image.fromarray(disc, "RGB")
    mask = Image.new("L", (2 * pr, 2 * pr), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 2 * pr - 1, 2 * pr - 1], fill=255)
    img.paste(disc_img, (px - pr, py - pr), mask)
    # planet bands
    for by in (-70, -20, 35, 90):
        d.arc([px - pr + 18, py + by - 26, px + pr - 18, py + by + 26],
              start=200, end=340, fill=(255, 230, 200, 160), width=8)
    # ring front half
    d.arc([px - 380, py - 62, px + 380, py + 62], start=0, end=180,
          fill=(255, 225, 170), width=12)
    gd.ellipse([px - pr - 40, py - pr - 40, px + pr + 40, py + pr + 40],
               outline=GOLD + (90,), width=14)
    # shooting star (short, high in the sky, clear of the planet)
    sx = 640 - lt * 60
    sy = 110 + lt * 30
    d.line([(sx, sy), (sx - 80, sy - 26)], fill=(255, 255, 255, 200), width=2)
    gd.line([(sx, sy), (sx - 80, sy - 26)], fill=CYAN + (120,), width=4)
    # cliff ridge
    ridge = [(0, 1280), (0, 1080), (120, 1010), (260, 1060), (420, 990),
             (560, 1040), (720, 980), (720, 1280)]
    d.polygon(ridge, fill=(10, 8, 26, 255))
    d.line(ridge[1:-1], fill=(150, 90, 220, 200), width=2)
    draw_traveller(img, glow, 520, 1010, 240, pose="back", t=t)

def shot8(img, glow, lt, t):
    """Closing: the traveller returns, front-facing, runes orbiting, bright sky."""
    d = ImageDraw.Draw(img, "RGBA")
    gd = ImageDraw.Draw(glow, "RGBA")
    # radiant beams from behind the traveller
    for k in range(10):
        a = math.pi * k / 5 + 0.3
        d.line([(360, 620), (360 + 760 * math.cos(a), 620 + 760 * math.sin(a))],
               fill=(200, 120, 255, 45), width=16)
    # bright halo
    gd.ellipse([210, 330, 510, 630], fill=(220, 140, 255, 150))
    d.ellipse([250, 370, 470, 590], fill=(250, 230, 255))
    # orbiting runes
    rune_ring(d, gd, 360, 560, 300, t, n=10, size=46, spin=0.18)
    rune_ring(d, gd, 360, 560, 190, -t, n=7, size=32, spin=0.25)
    draw_traveller(img, glow, 360, 1090, 500, pose="front", t=t, rim=CYAN)

SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]

def render_frame(fidx):
    t = fidx / FPS
    shot_i = min(int(t // SHOT_LEN), 7)
    lt = t - shot_i * SHOT_LEN
    img = base_frame(t)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    SHOTS[shot_i](img, glow, lt, t)
    # crossfade into next shot at the boundary
    if shot_i < 7 and lt > SHOT_LEN - FADE:
        w = (lt - (SHOT_LEN - FADE)) / FADE
        img2 = base_frame(t)
        glow2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        SHOTS[shot_i + 1](img2, glow2, lt - SHOT_LEN, t)
        img = Image.blend(img, img2, w)
        glow = Image.blend(glow, glow2, w)
    img = apply_glow(img, glow, radius=7)
    img = vignette(img)
    return img

# ---------------------------------------------------------------- audio
def synth_audio(path):
    """Original synth pad: slow chord changes, detuned sines, sparkle arpeggio."""
    sr = 44100
    n = sr * DUR
    t = np.arange(n, dtype=np.float64) / sr
    # chord progression, one chord per 15 s (Am9 - Fmaj7 - Cmaj7 - Gadd9)
    chords = [
        [110.00, 130.81, 164.81, 196.00, 246.94],   # A2 C3 E3 G3 B3
        [87.31, 110.00, 130.81, 164.81, 220.00],   # F2 A2 C3 E3 A3
        [130.81, 164.81, 196.00, 246.94, 293.66],  # C3 E3 G3 B3 D4
        [98.00, 123.47, 146.83, 220.00, 293.66],   # G2 B2 D3 A3 D4
    ]
    sig = np.zeros(n)
    for ci, freqs in enumerate(chords):
        seg = slice(ci * 15 * sr, (ci + 1) * 15 * sr)
        tt = t[seg]
        env = np.minimum(1.0, (tt - ci * 15) / 3.0) * np.minimum(
            1.0, ((ci + 1) * 15 - tt) / 3.0)
        # slow filter-sweep feel: higher partials breathe with a 30 s LFO
        lfo = 0.75 + 0.25 * np.sin(2 * math.pi * tt / 30.0)
        for f in freqs:
            sig[seg] += 0.16 * np.sin(2 * math.pi * f * tt)
            sig[seg] += 0.10 * np.sin(2 * math.pi * f * 1.003 * tt + 0.4)
            sig[seg] += 0.05 * lfo * np.sin(2 * math.pi * f * 2 * tt)
        sig[seg] *= env
    # sparkle arpeggio: A minor pentatonic plucks, seeded (deterministic)
    pent = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    prng = np.random.default_rng(77)
    for k in range(42):
        start = prng.uniform(1.0, DUR - 2.0)
        f = pent[prng.integers(0, len(pent))]
        i0 = int(start * sr)
        L = int(1.6 * sr)
        tt = np.arange(L, dtype=np.float64) / sr
        pluck = 0.12 * np.exp(-3.2 * tt) * np.sin(2 * math.pi * f * tt)
        sig[i0:i0 + L] += pluck
    # gentle stereo width: right channel detuned copy
    sig = sig / np.max(np.abs(sig)) * 0.55
    right = np.roll(sig, 220) * 0.97
    stereo = np.stack([sig, right], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path

# ---------------------------------------------------------------- render
def main():
    silent = os.path.join(HERE, "_silent.mp4")
    audio = os.path.join(HERE, "_audio.wav")
    out = os.path.join(HERE, "video.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-movflags", "+faststart", silent]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(NFRAMES):
        img = render_frame(f)
        try:
            proc.stdin.write(img.tobytes())
        except BrokenPipeError:
            print("ffmpeg pipe broke at frame", f, file=sys.stderr)
            proc.wait()
            sys.exit(1)
        if f % 240 == 0:
            print(f"frame {f}/{NFRAMES} ({f / FPS:.0f}s)", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        print("ffmpeg video encode failed", file=sys.stderr)
        sys.exit(1)
    print("silent video done:", silent, flush=True)
    synth_audio(audio)
    print("audio done:", audio, flush=True)
    mux = ["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", audio,
           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", out]
    r = subprocess.run(mux)
    if r.returncode != 0:
        print("mux failed", file=sys.stderr)
        sys.exit(1)
    for tmp in (silent, audio):
        try:
            os.remove(tmp)
        except OSError:
            pass
    print("wrote", out, os.path.getsize(out), "bytes")

if __name__ == "__main__":
    main()
