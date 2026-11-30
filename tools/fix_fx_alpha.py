"""Removes the black border of the lightning textures used by the combat effects.

The originals are grey shapes on black with a blocky alpha mask, which shows as a dark fringe.
The output keeps the shapes but takes alpha from their brightness, adds a soft glow that fades
to 0 and stores light RGB in every pixel, so the material tint gives each effect its colour.

Reads tools/ref/fx-original/, writes assets/images/fx/ (same names and sizes).

Usage: python3 tools/fix_fx_alpha.py            convert
       python3 tools/fix_fx_alpha.py --revert   restore the originals
"""
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'ref' / 'fx-original'
OUT = ROOT / 'assets' / 'images' / 'fx'

# name -> tiles horizontally
TEXTURES = {'fractured-beam': True, 'charge-crystal': False, 'fractured-ring': False, 'combat-burst': False}

NOISE = (5 / 255, 26 / 255)  # background brightness: faded out below, fully kept above
GLOW_SIGMA = 0.014           # fraction of the smaller side
GLOW_ALPHA = 0.5
EDGE_FADE = 6                # px
SEAM_BAND = 32               # px


def smoothstep(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def blur(img: np.ndarray, sigma: float, wrap_x: bool) -> np.ndarray:
    radius = int(3 * sigma + 0.5)
    k = np.exp(-0.5 * (np.arange(-radius, radius + 1) / sigma) ** 2)
    k /= k.sum()
    for axis, mode in ((0, 'constant'), (1, 'wrap' if wrap_x else 'constant')):
        pad = [(radius, radius) if a == axis else (0, 0) for a in (0, 1)]
        img = np.apply_along_axis(np.convolve, axis, np.pad(img, pad, mode=mode), k, 'valid')
    return img


def close_seam(img: np.ndarray) -> np.ndarray:
    """Spreads the left/right column difference over a band on each side."""
    out = img.copy()
    half = (img[:, -1] - img[:, 0])[:, None] / 2
    ramp = 1 - np.arange(SEAM_BAND) / SEAM_BAND
    out[:, :SEAM_BAND] += half * ramp
    out[:, -SEAM_BAND:] -= half * ramp[::-1]
    return np.clip(out, 0, 1)


def edge_ramp(n: int) -> np.ndarray:
    return smoothstep(0, EDGE_FADE, np.minimum(np.arange(n), np.arange(n)[::-1]))


def convert(name: str, tiles: bool):
    src = np.asarray(Image.open(SRC / f'{name}.png').convert('RGBA'), dtype=float) / 255
    h, w = src.shape[:2]
    # The old mask (opaque value 253) is only needed to hide stray pixels around the shapes.
    light = src[..., :3].max(-1)
    if tiles:
        light[:, -1] = light[:, -2]  # the original's last column is darker than its neighbours
    else:
        light *= np.clip(src[..., 3] * 255 / 253, 0, 1)
    light *= smoothstep(*NOISE, light)
    if tiles:
        light = close_seam(light)
    shape = np.clip(1.15 * light ** 0.75, 0, 1)
    sigma = GLOW_SIGMA * min(w, h)
    spread = 0.6 * blur(light, sigma, tiles) + 0.4 * blur(light, 2 * sigma, tiles)
    glow = GLOW_ALPHA * np.clip(1.5 * spread, 0, 1)
    alpha = 1 - (1 - shape) * (1 - glow)
    alpha *= edge_ramp(h)[:, None]
    if not tiles:
        alpha *= edge_ramp(w)[None, :]
    # Neutral and never pure white, so the tint survives the emissive.
    grey = 0.74 + 0.23 * light ** 1.5
    rgba = np.dstack([grey, grey, grey, alpha])
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), 'RGBA').save(OUT / f'{name}.png', optimize=True)
    print('wrote', OUT / f'{name}.png')


if __name__ == '__main__':
    for texture, tiles_x in TEXTURES.items():
        if '--revert' in sys.argv[1:]:
            shutil.copyfile(SRC / f'{texture}.png', OUT / f'{texture}.png')
            print('restored', OUT / f'{texture}.png')
        else:
            convert(texture, tiles_x)
