"""Textures for Wolx's beam, charge orb and impact flash (src/beamFx.ts).

Plain numpy + Pillow, deterministic seed. Writes RGBA PNGs to assets/images/fx/:
  beam_core.png    horizontally tileable energy band: bright core, soft halo, flowing streaks
  beam_orb.png     radial orb with soft halo (charge orb at the mouth)
  beam_ring.png    thin ring with sparks (contracting charge ring)
  beam_flash.png   ground impact flash: star burst + ring
Textures are near-neutral with alpha; hue comes from the material tint (pink duel beam,
amber warning, red giant strike), so one set serves every colour. The core stays below
pure white so a low emissive keeps the tint instead of burning to white.

Usage: python3 tools/gen_beam_fx.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'images' / 'fx'
rng = np.random.default_rng(95)


def save(rgb: np.ndarray, alpha: np.ndarray, name: str):
    rgba = np.concatenate([np.clip(rgb, 0, 1), np.clip(alpha, 0, 1)[..., None]], axis=-1)
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), 'RGBA').save(OUT / name)
    print('wrote', OUT / name)


def tint(heat: np.ndarray) -> np.ndarray:
    """heat 0..1 → mid grey (halo, takes the tint fully) → near white (core)."""
    h = np.clip(heat, 0, 1)[..., None]
    halo = np.array([0.7, 0.7, 0.7])
    core = np.array([0.95, 0.95, 0.95])
    return halo + (core - halo) * h ** 2


def periodic_noise(n: int, cells: int) -> np.ndarray:
    pts = rng.random(cells)
    x = np.arange(n) * cells / n
    i = x.astype(int) % cells
    f = x - np.floor(x)
    f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[(i + 1) % cells] * f


def beam_core(w=512, h=128):
    v = np.linspace(-1, 1, h)[:, None]
    wobble = 0.08 * (periodic_noise(w, 8) - 0.5)[None, :]
    d = np.abs(v - wobble)
    core = np.exp(-(d / 0.16) ** 2)
    halo = np.exp(-(d / 0.55) ** 2)
    streaks = np.zeros((h, w))
    for _ in range(14):
        row = rng.uniform(-0.6, 0.6)
        width = rng.uniform(0.03, 0.08)
        band = np.exp(-((v - row) / width) ** 2)
        streaks += band * periodic_noise(w, int(rng.integers(3, 9)))[None, :] ** 3
    heat = np.clip(core + 0.35 * streaks * halo, 0, 1)
    alpha = np.clip(0.85 * core + 0.55 * halo + 0.4 * streaks * halo, 0, 1)
    alpha *= np.clip((1 - np.abs(v)) / 0.08, 0, 1)
    save(tint(heat), alpha, 'beam_core.png')


def radial(size):
    u = np.linspace(-1, 1, size)
    x, y = np.meshgrid(u, u)
    return np.hypot(x, y), np.arctan2(y, x)


def angular(a, cells):
    return periodic_noise(720, cells)[((a + np.pi) / (2 * np.pi) * 719).astype(int)]


def beam_orb(size=256):
    r, a = radial(size)
    core = np.exp(-(r / 0.28) ** 2)
    halo = np.exp(-(r / 0.62) ** 2) * (0.75 + 0.25 * angular(a, 24))
    alpha = np.clip(core + 0.7 * halo, 0, 1) * np.clip((1 - r) / 0.1, 0, 1)
    save(tint(core * 1.1), alpha, 'beam_orb.png')


def beam_ring(size=256):
    r, a = radial(size)
    sparks = angular(a, 32) ** 4
    band = np.exp(-((r - 0.8) / 0.05) ** 2)
    glow = np.exp(-((r - 0.8) / 0.16) ** 2)
    spikes = np.exp(-((r - 0.8) / (0.05 + 0.12 * sparks)) ** 2) * sparks
    alpha = np.clip(band + 0.45 * glow + 0.6 * spikes, 0, 1) * np.clip((1 - r) / 0.05, 0, 1)
    save(tint(band), alpha, 'beam_ring.png')


def beam_flash(size=256):
    r, a = radial(size)
    star = np.zeros_like(r)
    for k, phase in ((4, 0.0), (4, np.pi / 4), (7, 0.3)):
        star = np.maximum(star, np.abs(np.cos(k * (a + phase) / 2)) ** 40)
    rays = star * np.exp(-(r / 0.75) ** 2)
    core = np.exp(-(r / 0.22) ** 2)
    ring = np.exp(-((r - 0.62) / 0.06) ** 2) * 0.7
    alpha = np.clip(core + 0.8 * rays + ring + 0.25 * np.exp(-(r / 0.6) ** 2), 0, 1)
    alpha *= np.clip((1 - r) / 0.08, 0, 1)
    save(tint(core + 0.4 * rays), alpha, 'beam_flash.png')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    beam_core()
    beam_orb()
    beam_ring()
    beam_flash()
