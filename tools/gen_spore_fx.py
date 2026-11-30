"""Textures for the Spitter flower's spore bomb and its burst (src/sporeFx.ts).

Plain numpy + Pillow, deterministic seed. Writes RGBA PNGs (<= 256 px) to assets/images/fx/:
  spore_core.png    spiky poison seed with a pale-pink hot core (spins in flight)
  spore_halo.png    soft neon glow with a thin rim (pulses in flight)
  spore_trail.png   tapered streak, head on the right edge, fading to the left
  spore_flash.png   short star-burst flash at the impact point
  spore_ring.png    ground ring; its bright band sits at RING_EDGE of the half-size (keep in sync with sporeFx.ts)
  spore_splash.png  upward fan of petals/droplets, bottom-centre anchored
  spore_motes.png   scattered spore motes that drift up and fade
Neon magenta with violet shadows and a pale-pink core, so low emissive reads as colour.

Usage: python3 tools/gen_spore_fx.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'images' / 'fx'
rng = np.random.default_rng(1102)
RING_EDGE = 0.9

VIOLET = np.array([0.42, 0.05, 0.62])
MAGENTA = np.array([1.0, 0.12, 0.86])
CORE = np.array([1.0, 0.78, 0.96])


def colorize(heat: np.ndarray, alpha: np.ndarray) -> Image.Image:
    """heat 0..1 → violet → neon magenta → pale pink."""
    h = np.clip(heat, 0, 1)[..., None]
    lo = VIOLET + (MAGENTA - VIOLET) * np.clip(h * 2, 0, 1)
    rgb = lo + (CORE - lo) * np.clip(h * 2 - 1, 0, 1)
    rgba = np.concatenate([rgb, np.clip(alpha, 0, 1)[..., None]], axis=-1)
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), 'RGBA')


def polar(size: int):
    y, x = np.mgrid[-1:1:size * 1j, -1:1:size * 1j]
    return np.hypot(x, y), np.arctan2(y, x)


def core(size=128) -> Image.Image:
    r, a = polar(size)
    spikes = 0.5 + 0.5 * np.cos(a * 7) ** 9 + 0.12 * np.cos(a * 14 + 0.6)
    shell = 0.42 + 0.28 * spikes  # seed silhouette radius by angle
    body = np.clip((shell - r) / 0.05, 0, 1)
    depth = np.clip(1 - r / shell, 0, 1)
    pits = (0.5 + 0.5 * np.sin(a * 5 + r * 22)) * (r > 0.18) * (r < 0.36)  # dark speckles on the shell
    glow = np.exp(-(r / 0.85) ** 2 * 3)
    heat = np.clip(depth ** 0.6 * (1 - 0.45 * pits) + 0.25 * glow, 0, 1)
    alpha = np.clip(body + glow * 0.55, 0, 1) * (r < 0.99)
    return colorize(heat, alpha)


def halo(size=128) -> Image.Image:
    r, a = polar(size)
    soft = np.exp(-(r / 0.55) ** 2 * 2.2)
    rim = np.exp(-((r - 0.78) / 0.05) ** 2) * (0.6 + 0.4 * np.cos(a * 6) ** 2)
    heat = np.clip(soft * 0.7 + rim * 0.6, 0, 1)
    alpha = np.clip(soft * 0.75 + rim * 0.8, 0, 1) * (r < 0.99)
    return colorize(heat, alpha)


def trail(w=256, h=64) -> Image.Image:
    u = np.linspace(0, 1, w)[None, :]
    v = np.linspace(-1, 1, h)[:, None]
    width = 0.15 + 0.6 * u ** 1.5
    body = np.exp(-(v / width) ** 2 * 2.5)
    dots = np.zeros((h, w))  # a few drifting spores left behind
    for cx, cy in zip(rng.uniform(0.1, 0.8, 9), rng.uniform(-0.6, 0.6, 9)):
        dots = np.maximum(dots, np.exp(-(((u - cx) * 8) ** 2 + ((v - cy) * 2.2) ** 2) * 6))
    fade = u ** 1.6 * np.clip((1 - u) / 0.03, 0, 1)
    heat = body * (0.3 + 0.7 * u) + dots * 0.5
    alpha = np.clip(body * fade + dots * (0.3 + 0.5 * u), 0, 1)
    return colorize(heat, alpha)


def flash(size=256) -> Image.Image:
    r, a = polar(size)
    rays = np.zeros_like(r)
    for a0 in np.linspace(-np.pi, np.pi, 10, endpoint=False) + rng.uniform(-0.2, 0.2, 10):
        d = np.angle(np.exp(1j * (a - a0)))
        rays = np.maximum(rays, np.exp(-(d / 0.07) ** 2) * np.clip(1 - r / rng.uniform(0.7, 0.98), 0, 1))
    disc = np.exp(-(r / 0.32) ** 2 * 2)
    heat = np.clip(disc * 1.2 + rays * 0.8, 0, 1)
    alpha = np.clip(disc + rays, 0, 1) * (r < 0.99)
    return colorize(heat, alpha)


def ring(size=256) -> Image.Image:
    r, a = polar(size)
    wob = 0.5 + 0.5 * np.cos(a * 11) ** 4
    band = np.exp(-((r - RING_EDGE) / 0.035) ** 2)
    drips = np.clip(1 - (RING_EDGE - r) / (0.05 + 0.12 * wob), 0, 1) * (r < RING_EDGE) * wob  # inward splatter
    fill = (r / RING_EDGE) ** 4 * 0.3 * (r < RING_EDGE)
    heat = np.clip(band + 0.5 * drips + fill, 0, 1)
    alpha = np.clip(band + drips * 0.7 + fill, 0, 1) * (r < 0.99)
    return colorize(heat, alpha)


def splash(w=256, h=128) -> Image.Image:
    y, x = np.mgrid[0:1:h * 1j, -1:1:w * 1j]
    v = 1 - y  # 0 at bottom
    acc = np.zeros_like(x)
    for a0 in rng.uniform(0.3, np.pi - 0.3, 11):  # teardrop petals along rays from the base
        dist = rng.uniform(0.45, 0.85)
        ux, uy = np.cos(a0), np.sin(a0)
        dx, dy = x - ux * dist, v - uy * dist
        along = dx * ux + dy * uy
        across = -dx * uy + dy * ux
        length = rng.uniform(0.12, 0.2)
        width = 0.035 + 0.03 * np.clip(along / length + 1, 0, 2)
        acc = np.maximum(acc, np.exp(-(along / length) ** 2 - (across / width) ** 2))
    base = np.exp(-(x / 0.5) ** 2 - (v / 0.14) ** 2)
    edge = np.clip((1 - np.abs(x)) / 0.06, 0, 1) * np.clip((1 - v) / 0.06, 0, 1)
    heat = np.clip(acc * 1.1 + base, 0, 1)
    alpha = np.clip(acc * 1.3 + base * 0.9, 0, 1) * edge
    return colorize(heat, alpha)


def motes(size=256) -> Image.Image:
    y, x = np.mgrid[0:1:size * 1j, -1:1:size * 1j]
    v = 1 - y
    acc = np.zeros_like(x)
    for _ in range(22):
        cx, cy = rng.uniform(-0.8, 0.8), rng.uniform(0.05, 0.9)
        s = rng.uniform(0.02, 0.05)
        acc = np.maximum(acc, np.exp(-((x - cx) ** 2 + ((v - cy) * 2) ** 2) / s ** 2))
    heat = np.clip(acc * 1.2, 0, 1)
    alpha = np.clip(acc * 1.4, 0, 1) * np.clip(1.1 - v, 0, 1)
    return colorize(heat, alpha)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    out = {
        'spore_core.png': core(),
        'spore_halo.png': halo(),
        'spore_trail.png': trail(),
        'spore_flash.png': flash(),
        'spore_ring.png': ring(),
        'spore_splash.png': splash(),
        'spore_motes.png': motes(),
    }
    for name, img in out.items():
        img.save(OUT / name, optimize=True)
        print(OUT / name, img.size)


if __name__ == '__main__':
    main()
