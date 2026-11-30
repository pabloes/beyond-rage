"""Textures for Wolx's ground shockwave and landing impact (src/shockwaveFx.ts).

Plain numpy + Pillow, deterministic seed. Writes RGBA PNGs to assets/images/fx/:
  shock_crest.png    symmetric energy crest (vertical planes on the travelling wave)
  shock_trail_R/L    streak fading toward the tail (front edge on the R/L side)
  shock_swirl.png    tileable diagonal bands for the spinning cone at the crest base
  shock_ring.png     expanding ground ring with spikes
  shock_crack.png    radial ground cracks
  shock_splash.png   upward fan of energy rays, bottom-centre anchored
Colours stay magenta/pink with a pale-pink (not white) core so low emissive reads as colour.

Usage: python3 tools/gen_shockwave_fx.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'images' / 'fx'
rng = np.random.default_rng(94)

DEEP = np.array([0.62, 0.04, 0.48])
MAGENTA = np.array([1.0, 0.22, 0.82])
CORE = np.array([1.0, 0.72, 0.94])


def colorize(heat: np.ndarray, alpha: np.ndarray) -> Image.Image:
    """heat 0..1 → deep → magenta → pale pink."""
    h = np.clip(heat, 0, 1)[..., None]
    lo = DEEP + (MAGENTA - DEEP) * np.clip(h * 2, 0, 1)
    rgb = lo + (CORE - lo) * np.clip(h * 2 - 1, 0, 1)
    rgba = np.concatenate([rgb, np.clip(alpha, 0, 1)[..., None]], axis=-1)
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), 'RGBA')


def smooth_noise(n: int, cells: int, periodic: bool = False) -> np.ndarray:
    """1D value noise in 0..1 with `cells` control points."""
    pts = rng.random(cells + 1)
    if periodic:
        pts[-1] = pts[0]
    x = np.linspace(0, cells, n, endpoint=not periodic)
    i = np.minimum(x.astype(int), cells - 1)
    f = x - i
    f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[i + 1] * f


def crest(size=256) -> Image.Image:
    u = np.linspace(-1, 1, size)[None, :]
    v = np.linspace(1, 0, size)[:, None]  # row 0 = top
    jag = smooth_noise(size, 14)
    spikes = np.zeros(size)
    for c in rng.uniform(-0.7, 0.7, 7):
        spikes = np.maximum(spikes, np.clip(1 - np.abs(np.linspace(-1, 1, size) - c) / 0.09, 0, 1) * rng.uniform(0.1, 0.25))
    h = (1 - np.abs(u) ** 1.6) * (0.62 + 0.2 * jag[None, :] + spikes[None, :])
    h = np.maximum(h, 1e-3)
    inside = np.clip((h - v) / 0.04, 0, 1)
    depth = np.clip(1 - v / h, 0, 1)
    streak = 0.75 + 0.25 * smooth_noise(size, 40)[None, :]
    heat = (depth ** 0.7) * streak * (1 - 0.6 * np.abs(u))
    alpha = inside * np.clip(0.35 + heat * 1.1, 0, 1)
    return colorize(heat, alpha)


def trail(w=512, h=128) -> Image.Image:
    u = np.linspace(0, 1, w)[None, :]
    v = np.linspace(-1, 1, h)[:, None]
    rows = 0.55 + 0.45 * smooth_noise(h, 22)[:, None]
    ragged = 0.85 + 0.15 * smooth_noise(w, 30)[None, :]
    width = 0.25 + 0.5 * u  # thin tail, thick front
    body = np.exp(-(v / (width * ragged)) ** 2 * 2.2)
    fade = u ** 1.8 * np.clip((1 - u) / 0.04, 0, 1)
    heat = body * rows * (0.3 + 0.7 * u)
    alpha = body * rows * fade
    return colorize(heat, alpha)


def swirl(w=256, h=128) -> Image.Image:
    u = np.linspace(0, 1, w, endpoint=False)[None, :]
    v = np.linspace(1, 0, h)[:, None]
    band = (0.5 + 0.5 * np.sin(2 * np.pi * (5 * u + 1.5 * v))) ** 3
    flick = 0.7 + 0.3 * smooth_noise(w, 16, periodic=True)[None, :]
    up = (1 - v) ** 1.3
    heat = band * flick * up
    alpha = np.clip(0.15 * up + band * up * flick, 0, 1)
    return colorize(heat, alpha)


def ring(size=512) -> Image.Image:
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j]
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    ang = smooth_noise(720, 48, periodic=True)
    spike = ang[((a + np.pi) / (2 * np.pi) * 719).astype(int)]
    band = np.exp(-((r - 0.76) / 0.06) ** 2)
    spikes = np.clip(1 - (r - 0.76) / (0.08 + 0.16 * spike), 0, 1) * (r > 0.76) * spike
    fill = np.clip(r / 0.76, 0, 1) ** 3 * 0.35 * (r < 0.76)
    heat = np.clip(band + 0.6 * spikes + fill * 0.5, 0, 1)
    alpha = np.clip(band + spikes * 0.8 + fill, 0, 1) * (r < 0.98)
    return colorize(heat, alpha)


def crack(size=512) -> Image.Image:
    lines = Image.new('L', (size, size), 0)
    d = ImageDraw.Draw(lines)
    c = size / 2
    for i in range(11):
        ang = (i + rng.uniform(-0.3, 0.3)) / 11 * 2 * np.pi
        length = rng.uniform(0.55, 0.95) * c
        pts = [(c, c)]
        steps = 7
        for s in range(1, steps + 1):
            t = s / steps
            jitter = rng.uniform(-0.25, 0.25)
            pts.append((c + np.cos(ang + jitter) * length * t, c + np.sin(ang + jitter) * length * t))
        for s in range(steps):
            wdt = max(1, int(9 * (1 - s / steps)))
            d.line([pts[s], pts[s + 1]], fill=255, width=wdt)
            if rng.random() < 0.35:  # side branch
                bx, by = pts[s + 1]
                ba = ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.0)
                bl = length * rng.uniform(0.1, 0.22)
                d.line([(bx, by), (bx + np.cos(ba) * bl, by + np.sin(ba) * bl)], fill=200, width=max(1, wdt - 2))
    d.ellipse([c - 26, c - 26, c + 26, c + 26], fill=255)
    core = np.asarray(lines, dtype=np.float32) / 255
    glow = np.asarray(lines.filter(ImageFilter.GaussianBlur(9)), dtype=np.float32) / 255
    heat = np.clip(core * 0.9 + glow * 0.8, 0, 1)
    alpha = np.clip(core + glow * 1.6, 0, 1)
    return colorize(heat, alpha)


def splash(w=512, h=256) -> Image.Image:
    y, x = np.mgrid[0:1:h * 1j, -1:1:w * 1j]
    v = 1 - y  # 0 at bottom
    r = np.hypot(x, v * 2)
    ang = np.arctan2(v * 2, x)  # 0..pi over the upper half
    rays = np.zeros_like(r)
    for a0 in rng.uniform(0.2, np.pi - 0.2, 26):
        length = rng.uniform(0.6, 1.9)
        width = rng.uniform(0.025, 0.06)
        rays = np.maximum(rays, np.exp(-((ang - a0) / width) ** 2) * np.clip(1 - r / length, 0, 1))
    base = np.exp(-(x / 0.55) ** 2 - (v / 0.12) ** 2)
    heat = np.clip(rays * 1.1 + base, 0, 1)
    edge = np.clip((1 - np.abs(x)) / 0.08, 0, 1) * np.clip((1 - v) / 0.08, 0, 1)
    alpha = np.clip(rays * 1.3 + base, 0, 1) * edge
    return colorize(heat, alpha)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tr = trail()
    out = {
        'shock_crest.png': crest(),
        'shock_trail_R.png': tr,
        'shock_trail_L.png': tr.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
        'shock_swirl.png': swirl(),
        'shock_ring.png': ring(),
        'shock_crack.png': crack(),
        'shock_splash.png': splash(),
    }
    for name, img in out.items():
        img.save(OUT / name, optimize=True)
        print(OUT / name)


if __name__ == '__main__':
    main()
