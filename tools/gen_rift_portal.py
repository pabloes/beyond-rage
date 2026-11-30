"""Generate the layered rift portal textures (assets/images/fx/rift_*.png).

Layers (names and sizes are a contract with src/riftFx.ts):
  rift_core.png   512x1024  void inside the tear, cut to its silhouette
  rift_rim_a.png  512x1024  white-hot edge, red glow, violet halo, shards, bolts
  rift_rim_b.png  512x1024  same contour, other shards/bolts (alternate to flicker)
  rift_halo.png   256x256   soft radial red-magenta glow
  rift_flash.png  256x256   starburst for opening / Wolx vanishing
  rift_ground.png 256x256   elliptical floor glow with cracks
  rift_spark.png  64x64     soft ember

The engine only alpha-blends, so RGB stays saturated everywhere and only alpha
fades (straight alpha). Everything is drawn at 2x and box-downsampled with
premultiplied averaging. Fixed seeds: output is deterministic.
Style reference: tools/ref/concepts/rift/rift_tear.png.

Usage: python3 tools/gen_rift_portal.py [--preview]
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/images/fx"
PREVIEW = ROOT / ".tmp/rift-portal/preview.png"

W, H = 512, 1024  # tear layers, final size
SS = 2  # supersampling factor
HW_MAX = 0.305 * W  # envelope; notches leave a measured max half-width of ~29%

WHITE = (1.0, 0.94, 0.86)
RED = (1.0, 0.1, 0.15)
MAGENTA = (0.92, 0.1, 0.55)
VIOLET = (0.62, 0.14, 1.0)

# Heat -> colour ramp shared by every emissive layer.
RAMP_E = [0.0, 0.12, 0.32, 0.55, 0.8, 1.0]
RAMP_C = [VIOLET, MAGENTA, RED, (1.0, 0.32, 0.28), (1.0, 0.75, 0.66), WHITE]


# ---------------------------------------------------------------- helpers

def ramp(e):
    e = np.clip(e, 0, 1)
    return np.stack([np.interp(e, RAMP_E, [c[i] for c in RAMP_C]) for i in range(3)], -1)


def noise(rng, shape, sigma):
    """Smooth value noise in [0, 1]."""
    n = gaussian_filter(rng.random(shape), sigma, mode="wrap")
    return (n - n.min()) / (n.max() - n.min() + 1e-9)


def upscale(a, shape):
    img = Image.fromarray((a * 255).astype(np.uint8)).resize((shape[1], shape[0]), Image.BICUBIC)
    return np.asarray(img, np.float32) / 255


def layer(shape):
    img = Image.new("L", (shape[1], shape[0]), 0)
    return img, ImageDraw.Draw(img)


def arr(img):
    return np.asarray(img, dtype=np.float32) / 255


def border_window(h, w, margin):
    """1 in the middle, smoothly 0 at the texture borders."""
    y = np.minimum(np.arange(h), h - 1 - np.arange(h))[:, None]
    x = np.minimum(np.arange(w), w - 1 - np.arange(w))[None, :]
    t = np.clip(np.minimum(x, y) / margin, 0, 1)
    return t * t * (3 - 2 * t)


def downsample(rgb, alpha, f=SS):
    """Premultiplied box filter; transparent pixels keep the plain colour average."""
    h, w = alpha.shape
    a = alpha.reshape(h // f, f, w // f, f).mean((1, 3))
    pm = (rgb * alpha[..., None]).reshape(h // f, f, w // f, f, 3).mean((1, 3))
    plain = rgb.reshape(h // f, f, w // f, f, 3).mean((1, 3))
    col = np.where(a[..., None] > 1e-4, pm / np.maximum(a, 1e-4)[..., None], plain)
    return col, a


def save(name, rgb, alpha):
    out = np.dstack([np.clip(rgb, 0, 1), np.clip(alpha, 0, 1)])
    Image.fromarray((out * 255).round().astype(np.uint8), "RGBA").save(OUT / name, optimize=True)


def polyline_strokes(draw, pts, w0, w1, v0, v1):
    """Tapered stroke: width and intensity interpolate along the polyline."""
    n = len(pts) - 1
    for k in range(n):
        t = k / max(n - 1, 1)
        draw.line([pts[k], pts[k + 1]], fill=int(255 * (v0 + (v1 - v0) * t)),
                  width=max(1, round(w0 + (w1 - w0) * t)))


def bolt(draw, rng, x, y, ang, length, width, value, depth, step=7.0, spread=0.5):
    """Branching lightning / crack drawn as tapered jittered polylines."""
    if depth == 0 or length < 10:
        return
    pts = [(x, y)]
    n = max(2, int(length / step))
    for _ in range(n):
        ang += rng.uniform(-spread, spread)
        x += np.cos(ang) * length / n
        y += np.sin(ang) * length / n
        pts.append((x, y))
    polyline_strokes(draw, pts, width, max(1, width * 0.45), value, value * 0.55)
    for _ in range(rng.integers(1, 3)):
        k = rng.integers(len(pts) // 3, len(pts))
        bx, by = pts[k]
        bolt(draw, rng, bx, by, ang + rng.choice([-1, 1]) * rng.uniform(0.35, 0.9),
             length * rng.uniform(0.4, 0.65), width * 0.7, value * 0.85, depth - 1, step, spread)


# ---------------------------------------------------------------- tear contour

def tear_polygon(rng):
    """Jagged tear outline (final-res coords): angular zigzag with deep notches."""
    y0, y1 = 0.035 * H, 0.965 * H
    n = 34
    knots = np.linspace(0, 1, 7)
    wobble = rng.uniform(-22, 22, knots.size) * np.sin(np.pi * knots)

    def side(sign):
        # Irregular vertical spacing: long diagonal runs mixed with tight kinks.
        steps = rng.uniform(0.3, 1.7, n + 1) ** 1.6
        t = np.cumsum(steps)[:-1] / steps.sum()
        env = HW_MAX * np.sin(np.pi * t) ** 0.62
        cx = W / 2 + np.interp(t, knots, wobble)
        pts, outs = [], []
        for i, ti in enumerate(t):
            out = i % 2 == 0
            if out:
                notch = rng.uniform(0.0, 0.07)
            elif rng.random() < 0.2:
                notch = rng.uniform(0.0, 0.05)  # no bite: the run continues
            else:
                notch = rng.uniform(0.08, 0.3) if rng.random() < 0.8 else rng.uniform(0.34, 0.46)
            p = (cx[i] + sign * env[i] * (1 - notch), y0 + (y1 - y0) * ti)
            pts.append(p)
            if out:
                outs.append(p)
        return pts, outs

    (left, lo), (right, ro) = side(-1), side(1)
    top = (W / 2 + rng.uniform(-10, 10), y0 - 14)
    bottom = (W / 2 + rng.uniform(-8, 8), y1 + 12)
    poly = [top] + right + [bottom] + left[::-1]
    return poly, lo + ro, (top, bottom)


def tear_fields(poly):
    """Supersampled mask and signed distance (2x px, >0 outside)."""
    img, draw = layer((H * SS, W * SS))
    draw.polygon([(x * SS, y * SS) for x, y in poly], fill=255)
    mask = arr(img) > 0.5
    sd = distance_transform_edt(~mask) - distance_transform_edt(mask)
    return mask, sd.astype(np.float32)


# ---------------------------------------------------------------- core

def thorn_tree(draw, rng, x, y, height, width):
    """Thorny bare tree: trunk splitting into upward branches with thorn spikes."""
    def branch(x, y, ang, length, w, depth):
        if depth == 0 or length < 6:
            return
        pts = [(x, y)]
        for _ in range(4):
            ang += rng.uniform(-0.18, 0.18)
            x += np.cos(ang) * length / 4
            y += np.sin(ang) * length / 4
            pts.append((x, y))
            if depth <= 3 and rng.random() < 0.6:  # thorn
                ta = ang + rng.choice([-1, 1]) * rng.uniform(0.6, 1.1)
                tl = length * rng.uniform(0.12, 0.22)
                draw.line([(x, y), (x + np.cos(ta) * tl, y + np.sin(ta) * tl)], fill=255, width=1)
        polyline_strokes(draw, pts, w, max(1, w * 0.6), 1, 1)
        for _ in range(2 if depth > 1 else 1):
            branch(x, y, ang + rng.uniform(-0.75, 0.75), length * rng.uniform(0.58, 0.75), w * 0.62, depth - 1)

    branch(x, y, -np.pi / 2 + rng.uniform(-0.12, 0.12), height * 0.38, width, 6)


def make_core(rng, mask, sd):
    h, w = mask.shape
    din = np.maximum(-sd, 0) / SS  # final-res px inside the tear
    yy = np.linspace(0, 1, h)[:, None]

    # Void: crimson glow hugging the edge, falling to near-black depth.
    edge_glow = np.exp(-din / 18.0)
    deep = np.exp(-din / 90.0)
    rgb = np.zeros((h, w, 3), np.float32) + np.array([0.02, 0.0, 0.012])
    rgb += deep[..., None] * np.array([0.12, 0.0, 0.03])
    rgb += edge_glow[..., None] * np.array([0.5, 0.02, 0.07])

    # Distant horizon haze and red fog rolling at the bottom.
    horizon = np.exp(-((yy - 0.67) / 0.06) ** 2)
    fog_n = upscale(noise(rng, (h // 8, w // 8), 3.0), (h, w))
    fog = np.clip((yy - 0.66) / 0.3, 0, 1) ** 1.6 * (0.3 + 0.9 * fog_n)
    rgb += (horizon * 0.3)[..., None] * np.array([0.7, 0.02, 0.1])
    # Faint mottled crimson sky rising from the horizon.
    clouds = upscale(noise(rng, (h // 16, w // 16), 1.5), (h, w))
    sky = np.exp(-np.maximum(0.67 - yy, 0) / 0.22) * (yy < 0.67) * (0.5 + 0.8 * clouds)
    rgb += (sky * 0.13)[..., None] * np.array([0.8, 0.02, 0.12])

    # Thorn forest: three depth bands, far = small, dim, fogged.
    bands = [(np.linspace(0.12, 0.88, 13), 0.67, 0.07, 0.3, 0.8),
             (np.array([0.3, 0.45, 0.6, 0.72]), 0.73, 0.15, 0.5, 0.5),
             (np.array([0.38, 0.63]), 0.82, 0.42, 0.75, 0.35)]
    for xs, base_y, size, val, blur_r in bands:
        img, draw = layer((h, w))
        for x in xs + rng.uniform(-0.03, 0.03, xs.size):
            thorn_tree(draw, rng, x * w, (base_y + rng.uniform(-0.01, 0.01)) * h,
                       size * h * rng.uniform(0.8, 1.15), max(2, size * 34))
        trees = gaussian_filter(arr(img), blur_r * SS)
        trees *= np.clip((base_y - yy) / 0.07 + 0.15, 0, 1)  # bases sink into the fog
        rgb += (trees * val * (1 - 0.4 * np.clip(fog, 0, 1)))[..., None] * np.array([0.95, 0.05, 0.1])

    rgb += (fog * 0.3)[..., None] * np.array([0.8, 0.03, 0.08])
    # Darken the deep centre so the tear reads as a hole, not a painting.
    rgb *= (1 - 0.35 * np.exp(-((yy - 0.4) / 0.25) ** 2) * (1 - edge_glow))[..., None]
    # Outside the silhouette keep the edge colour, so filtering never fringes dark.
    rgb = np.where(mask[..., None], rgb, np.array([0.55, 0.02, 0.07]))
    return downsample(np.clip(rgb, 0, 1), mask.astype(np.float32) * 0.98)


# ---------------------------------------------------------------- rim

def make_rim(seed, mask, sd, outward, tips):
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    d = sd / SS  # final-res px, >0 outside

    # White-hot edge: thin, thickness and brightness wander along the contour.
    thick = 0.9 + 1.6 * upscale(noise(rng, (h // 4, w // 4), 4), (h, w))
    bright = 0.75 + 0.35 * upscale(noise(rng, (h // 4, w // 4), 3), (h, w))
    edge = np.exp(-(np.where(d > 0, d / thick, -d / (thick * 0.6))) ** 2) * bright

    shards_img, sdraw = layer((h, w))
    bolts_img, bdraw = layer((h, w))
    pts = [outward[i] for i in rng.permutation(len(outward))]
    # Shards: thin white spikes thrown outward from the tear's outer corners.
    for x, y in pts[: int(len(pts) * 0.6)]:
        sign = 1 if x > W / 2 else -1
        ang = (0 if sign > 0 else np.pi) + sign * rng.uniform(-0.9, 0.6) * (1 if y > H / 2 else -1)
        ln = rng.uniform(20, 85) * SS
        line = [(x * SS + np.cos(ang) * ln * k / 10, y * SS + np.sin(ang) * ln * k / 10) for k in range(11)]
        polyline_strokes(sdraw, line, rng.uniform(4, 7) * SS / 2, 1, 1.0, 0.45)
    # Fine branching bolts crawling away from the edge (red, not white).
    for x, y in pts[: int(len(pts) * 0.6)]:
        sign = 1 if x > W / 2 else -1
        ang = (0 if sign > 0 else np.pi) + sign * rng.uniform(-0.9, 0.9)
        bolt(bdraw, rng, x * SS, y * SS, ang, rng.uniform(40, 110) * SS, 2.2 * SS / 2 + 1, 0.85, 3, 6 * SS, 0.55)
    for (x, y), up in zip(tips, (-1, 1)):
        bolt(bdraw, rng, x * SS, y * SS, up * np.pi / 2 + rng.uniform(-0.3, 0.3), 26 * SS, 2, 0.8, 2, 5 * SS, 0.6)

    shards = gaussian_filter(arr(shards_img), 0.5 * SS)
    bolts = gaussian_filter(arr(bolts_img), 0.45 * SS) * 0.62
    hot = np.maximum(np.maximum(edge, shards), bolts)

    # Bloom (final-res px radii) plus a broad violet aura tied to the contour.
    bloom = (0.5 * gaussian_filter(hot, 3 * SS) + 0.42 * gaussian_filter(hot, 9 * SS)
             + 0.3 * gaussian_filter(hot, 24 * SS))
    aura = 0.2 * np.exp(-np.maximum(d, 0) / 34.0)
    inner = np.exp(-np.maximum(-d, 0) / 6.0)  # keep the glow off the void
    e = hot + (bloom + aura) * inner
    e = np.where(d < 0, np.maximum(e * inner, edge), e)

    alpha = np.clip(e * 1.35, 0, 1) ** 0.95 * border_window(h, w, 18 * SS)
    return downsample(ramp(e), alpha)


# ---------------------------------------------------------------- small sprites

def radial(n):
    c = (n - 1) / 2
    y, x = np.mgrid[0:n, 0:n]
    return np.hypot(x - c, y - c) / (n / 2), np.arctan2(y - c, x - c)


def make_halo():
    r, _ = radial(256 * SS)
    e = 0.62 * np.exp(-(r / 0.42) ** 2) + 0.18 * np.exp(-(r / 0.75) ** 2)
    rgb = ramp(np.clip(e * 0.55 + 0.08, 0, 0.4))  # never white: red centre to violet rim
    alpha = np.clip(e, 0, 1) * np.clip((1 - r) / 0.25, 0, 1) ** 2
    return downsample(rgb, alpha)


def make_spark():
    r, th = radial(64 * SS)
    glint = np.exp(-(r / 0.5) ** 2) * (np.abs(np.cos(th * 2)) ** 24) * 0.5
    e = np.exp(-(r / 0.13) ** 2) + 0.45 * np.exp(-(r / 0.38) ** 2) + glint
    alpha = np.clip(e * 1.4, 0, 1) * np.clip((1 - r) / 0.3, 0, 1) ** 2
    return downsample(ramp(e), alpha)


def make_flash(rng):
    n = 256 * SS
    c = n / 2
    r, _ = radial(n)
    img, draw = layer((n, n))
    for i in range(30):
        a = 2 * np.pi * i / 30 + rng.uniform(-0.08, 0.08)
        ln = rng.uniform(0.45, 0.9) * c * 0.92
        half = rng.uniform(0.07, 0.18)
        b1 = (c + np.cos(a + half) * c * 0.06, c + np.sin(a + half) * c * 0.06)
        b2 = (c + np.cos(a - half) * c * 0.06, c + np.sin(a - half) * c * 0.06)
        draw.polygon([b1, (c + np.cos(a) * ln, c + np.sin(a) * ln), b2, (c, c)], fill=int(255 * rng.uniform(0.55, 1.0)))
    bolt_img, bdraw = layer((n, n))
    for i in range(7):
        bolt(bdraw, rng, c, c, 2 * np.pi * i / 7 + rng.uniform(-0.3, 0.3), c * 0.8, 3 * SS, 0.9, 3, 9 * SS, 0.45)
    # Rays dim toward their tips: radial falloff multiplies the ray mask.
    rays = gaussian_filter(arr(img), 0.6 * SS) * np.clip(1 - r * 1.05, 0, 1) ** 1.3
    bolts = gaussian_filter(arr(bolt_img), 0.5 * SS) * 0.7 * np.clip(1 - r, 0, 1)
    hot = np.maximum(np.maximum(rays, bolts), np.exp(-(r / 0.12) ** 2))
    e = hot + 0.5 * gaussian_filter(hot, 6 * SS) + 0.35 * np.exp(-(r / 0.45) ** 2)
    alpha = np.clip(e * 1.3, 0, 1) * np.clip((1 - r) / 0.15, 0, 1) ** 2
    return downsample(ramp(e), alpha)


def make_ground(rng):
    n = 256 * SS
    c = (n - 1) / 2
    y, x = np.mgrid[0:n, 0:n]
    re = np.hypot((x - c) / (0.47 * n), (y - c) / (0.3 * n))  # 1 at the ellipse edge
    img, draw = layer((n, n))
    for i in range(14):
        a = 2 * np.pi * i / 14 + rng.uniform(-0.2, 0.2)
        r0 = rng.uniform(0.02, 0.12) * n * 0.47
        # Drawn in circle space, squashed into the ellipse afterwards.
        bolt(draw, rng, c + np.cos(a) * r0, c + np.sin(a) * r0, a, rng.uniform(0.25, 0.42) * n, 2.4 * SS, 0.95, 3, 8 * SS, 0.35)
    cracks = arr(img.resize((n, int(n * 0.64)), Image.BILINEAR))
    pad = (n - cracks.shape[0]) // 2
    cracks = np.pad(cracks, ((pad, n - cracks.shape[0] - pad), (0, 0)))
    cracks = gaussian_filter(cracks, 0.5 * SS) * np.clip(1 - re, 0, 1) ** 0.8
    glow = 0.55 * np.exp(-(re / 0.5) ** 2) + 0.2 * np.exp(-(re / 0.85) ** 2)
    e = 0.85 * cracks + 0.35 * gaussian_filter(cracks, 3 * SS) + glow * 0.8
    alpha = np.clip(e * 1.2, 0, 1) * np.clip((1 - re) / 0.35, 0, 1) ** 1.5 * border_window(n, n, 4 * SS)
    return downsample(ramp(np.minimum(e, 0.9)), alpha)


# ---------------------------------------------------------------- preview

def stone_bg(w, h, rng):
    img = np.zeros((h, w, 3), np.float32) + np.array([0.40, 0.36, 0.47])
    img *= (0.85 + 0.3 * noise(rng, (h, w), 2.0))[..., None]
    bh, bw = 46, 92
    for row in range(h // bh + 1):
        y0 = row * bh
        img[y0:y0 + 3] *= 0.55
        for x0 in range(-(row % 2) * bw // 2, w, bw):
            if x0 >= 0:
                img[y0:y0 + bh, x0:x0 + 3] *= 0.55
    img[int(h * 0.82):] = np.array([0.42, 0.08, 0.12])  # carpet
    return img


def over(dst, src, x, y):
    """Straight-alpha 'over' of an RGBA float image onto an RGB canvas."""
    h, w = src.shape[:2]
    a = src[..., 3:4]
    region = dst[y:y + h, x:x + w]
    region[:] = src[..., :3] * a + region * (1 - a)


def load(name, size):
    return np.asarray(Image.open(OUT / name).resize(size, Image.BICUBIC), np.float32) / 255


def panel(bg, rim_name, extra=False):
    p = bg.copy()
    ph, pw = p.shape[:2]
    tw, th = 360, 720
    floor = int(ph * 0.84)
    x0, y0 = (pw - tw) // 2, floor - int(th * 0.965)
    over(p, load("rift_ground.png", (520, 180)), (pw - 520) // 2, floor - 90)
    over(p, load("rift_halo.png", (520, 760)), (pw - 520) // 2, y0 - 20)
    over(p, load("rift_core.png", (tw, th)), x0, y0)
    over(p, load(rim_name, (tw, th)), x0, y0)
    if extra:
        over(p, load("rift_flash.png", (420, 420)), (pw - 420) // 2, y0 + th // 2 - 210)
        for sx, sy, s in [(40, 300, 40), (440, 220, 28), (460, 520, 48), (60, 600, 32)]:
            over(p, load("rift_spark.png", (s, s)), sx, sy)
    return p


def preview():
    rng = np.random.default_rng(7)
    pw, ph = 540, 900
    dark = np.zeros((ph, pw, 3), np.float32) + np.array([0.05, 0.04, 0.07])
    rows = [np.hstack([panel(bg, "rift_rim_a.png"), panel(bg, "rift_rim_b.png"), panel(bg, "rift_rim_a.png", True)])
            for bg in (stone_bg(pw, ph, rng), dark)]
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(np.vstack(rows), 0, 1) * 255).astype(np.uint8)).save(PREVIEW)


# ---------------------------------------------------------------- main

def main():
    rng = np.random.default_rng(119)
    poly, outward, tips = tear_polygon(rng)
    mask, sd = tear_fields(poly)
    save("rift_core.png", *make_core(np.random.default_rng(1191), mask, sd))
    save("rift_rim_a.png", *make_rim(1192, mask, sd, outward, tips))
    save("rift_rim_b.png", *make_rim(1193, mask, sd, outward, tips))
    save("rift_halo.png", *make_halo())
    save("rift_spark.png", *make_spark())
    save("rift_flash.png", *make_flash(np.random.default_rng(1194)))
    save("rift_ground.png", *make_ground(np.random.default_rng(1195)))
    if "--preview" in sys.argv:
        preview()


if __name__ == "__main__":
    main()
