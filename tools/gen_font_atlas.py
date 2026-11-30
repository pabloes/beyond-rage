"""Build the game's font atlas from the Flux (ai-studio) glyph sheets (AR-165).

Input : tools/ref/font/src/*.png  (solid white italic glyph rows on flat black, see tools/ref/font/prompts.md)
Output: assets/images/ui/font/neon_<color>.png  (one pre-tinted atlas per colour; mobile ignores tint on uvs crops)
        src/neonFontMetrics.ts                  (atlas rects, bearings and advances)
        tools/ref/font/specimen.png             (sample sheet laid out with the same rules as src/neonText.tsx)

The glyph shapes come from the sheets; this script masks, tints, composes and adds a uniform dark outline
and drop shadow around that mask. The "neon" file and symbol names are kept from AR-124.

Deterministic: no randomness, everything derives from the source PNGs.
Run: python3 tools/gen_font_atlas.py
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'tools/ref/font/src')
OUT_DIR = os.path.join(ROOT, 'assets/images/ui/font')
METRICS = os.path.join(ROOT, 'src/neonFontMetrics.ts')
SPECIMEN = os.path.join(ROOT, 'tools/ref/font/specimen.png')

CAP = 64             # cap height in atlas px
OUTLINE = 4.0        # dark outline radius around the fill
SHADOW = (2, 3)      # drop shadow offset (x, y) of the outlined shape
SHADOW_ALPHA = 0.6
PAD = 9              # transparent margin around the fill: outline + shadow + antialiasing
SLANT = 0.13         # italic lean of the sheets (x per px of height), removed to measure advances
TRACK = 10           # gap between the deslanted fills of consecutive glyphs
SPACE = 0.3 * CAP    # advance of ' '
ACCENT_SCALE = 0.75  # accent marks are drawn smaller than in their sheet
ACCENT_GAP = 0.09 * CAP
ATLAS_W = 1024
GUTTER = 3
EDGE = (96, 176)     # source luminance ramp that becomes the fill's antialiased edge
OUTLINE_RGB = (0x0A, 0x06, 0x0C)

COLORS = {
    'white': (255, 255, 255),
    'cyan': (0x59, 0xE6, 0xFF),
    'magenta': (0xFF, 0x4D, 0xFF),
    'red': (0xFF, 0x1C, 0x34),
    'gold': (0xFF, 0xC2, 0x3A),
}

# (file, glyph per column group ('_' = skip), how the sheet's cap height and baseline are found)
#  'all' : median over every glyph in the row (rows of capitals/digits)
#  int   : that glyph's box spans exactly baseline..cap
#  float : sheet has no reference glyph; cap height in source px (that of the other sheets of its size)
SHEETS = [
    ('01_ABCDEF.png', 'ABCDEF', 'all'),
    ('02_GHIJKL.png', 'GHIJKL', 'all'),
    ('03_MNOPQR.png', 'MNOPQR', 'all'),
    ('04_STUVWX.png', 'STUVWX', 'all'),
    ('05_YZ1234.png', 'YZ1234', 'all'),
    ('06_567890.png', '567890', 'all'),
    ('07_punct.png', '!?.,:;', 0),
    ('08_symbols.png', '-/%()×', 1),
    ('09_marks.png', "'\"´˜¨", 255.0),
]


@dataclass
class Glyph:
    a: np.ndarray   # alpha, float32, rows top→bottom
    x0: float       # fill box inside `a`
    x1: float
    y0: float
    y1: float
    lift: float     # height of the fill bottom above the baseline (negative = descender)

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0


def column_groups(core: np.ndarray, n: int) -> list[tuple[int, int]]:
    cols = np.where(core.any(0))[0]
    runs, start, prev = [], cols[0], cols[0]
    for c in cols[1:]:
        if c > prev + 1:
            runs.append([start, prev])
            start = c
        prev = c
    runs.append([start, prev])
    while len(runs) > n:  # merge across the narrowest gap (multi-part glyphs, stray pixels)
        i = min(range(len(runs) - 1), key=lambda k: runs[k + 1][0] - runs[k][1])
        runs[i:i + 2] = [[runs[i][0], runs[i + 1][1]]]
    assert len(runs) == n, (len(runs), n)
    return [tuple(r) for r in runs]


def resize(a: np.ndarray, k: float) -> np.ndarray:
    h, w = a.shape
    im = Image.fromarray(a.astype(np.float32), 'F')
    return np.asarray(im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)).clip(0, 1)


def load_sheet(name: str, chars: str, ref) -> dict[str, Glyph]:
    rgb = np.asarray(Image.open(os.path.join(SRC, name)).convert('RGB')).astype(np.float32)
    alpha = ((rgb.max(2) - EDGE[0]) / (EDGE[1] - EDGE[0])).clip(0, 1)
    core = alpha > 0.5
    groups = column_groups(core, len(chars))
    boxes = []
    for gx0, gx1 in groups:
        rows = np.where(core[:, gx0:gx1 + 1].any(1))[0]
        boxes.append((gx0, gx1 + 1, rows[0], rows[-1] + 1))
    if ref == 'all':
        cap = float(np.median([b[3] - b[2] for b in boxes]))
        base = float(np.median([b[3] for b in boxes]))
    elif isinstance(ref, int):
        cap, base = float(boxes[ref][3] - boxes[ref][2]), float(boxes[ref][3])
    else:
        cap, base = ref, None

    out = {}
    k = CAP / cap
    for ch, (gx0, gx1, gy0, gy1) in zip(chars, boxes):
        if ch == '_':
            continue
        m = int(np.ceil(1.5 / k))  # source margin so the antialiased edge survives the resize
        a = np.pad(resize(alpha[gy0 - m:gy1 + m, gx0 - m:gx1 + m], k), PAD)
        lift = (base - gy1) * k if base is not None else 0.0
        x0, y0 = PAD + m * k, PAD + m * k
        out[ch] = Glyph(a, x0, x0 + (gx1 - gx0) * k, y0, y0 + (gy1 - gy0) * k, lift)
    return out


def scaled(g: Glyph, s: float) -> Glyph:
    return Glyph(resize(g.a, s), g.x0 * s, g.x1 * s, g.y0 * s, g.y1 * s, g.lift * s)


def rotated(g: Glyph) -> Glyph:
    h, w = g.a.shape
    return Glyph(g.a[::-1, ::-1].copy(), w - 1 - g.x1, w - 1 - g.x0, h - 1 - g.y1, h - 1 - g.y0, g.lift)


def compose(parts: list[tuple[Glyph, float, float]]) -> Glyph:
    """parts: (glyph, x of its fill left, lift of its fill bottom). Max-blends the masks."""
    lefts = [x - g.x0 for g, x, _ in parts]
    tops = [lift + g.y1 for g, _, lift in parts]  # y-up coordinate of each glyph's row 0
    left, top = min(lefts), max(tops)
    right = max(l + g.a.shape[1] for (g, _, _), l in zip(parts, lefts))
    bottom = min(t - g.a.shape[0] for (g, _, _), t in zip(parts, tops))
    canvas = np.zeros((int(np.ceil(top - bottom)) + 1, int(np.ceil(right - left)) + 1), np.float32)
    cb = [np.inf, -np.inf, np.inf, -np.inf]
    for (g, _, _), l, t in zip(parts, lefts, tops):
        ox, oy = int(round(l - left)), int(round(top - t))
        h, w = g.a.shape
        canvas[oy:oy + h, ox:ox + w] = np.maximum(canvas[oy:oy + h, ox:ox + w], g.a)
        cb = [min(cb[0], ox + g.x0), max(cb[1], ox + g.x1), min(cb[2], oy + g.y0), max(cb[3], oy + g.y1)]
    lift = min(lift for _, _, lift in parts)
    return Glyph(canvas, cb[0], cb[1], cb[2], cb[3], lift)


def build_glyphs() -> dict[str, Glyph]:
    g: dict[str, Glyph] = {}
    for name, chars, ref in SHEETS:
        g.update(load_sheet(name, chars, ref))

    dot, colon = g['.'], g[':']
    dot.lift = colon.lift = 0.0
    g[','].lift = dot.h - g[','].h  # comma and semicolon hang their tail below the baseline
    g[';'].lift = colon.h - g[';'].h
    quote = scaled(g["'"], 0.4 * CAP / g["'"].h)
    quote.lift = CAP - quote.h
    g["'"] = g['’'] = quote
    # the sheet's double quote was lighter than its apostrophe: pair two apostrophes instead
    g['"'] = compose([(quote, 0.0, quote.lift), (quote, quote.w * 1.1, quote.lift)])
    g['·'] = Glyph(dot.a, dot.x0, dot.x1, dot.y0, dot.y1, CAP * 0.5 - dot.h / 2)
    g['¡'] = rotated(g['!'])
    g['¿'] = rotated(g['?'])

    marks = {m: scaled(g.pop(m), ACCENT_SCALE) for m in '´˜¨'}
    for ch, base, mark in [('Á', 'A', '´'), ('É', 'E', '´'), ('Í', 'I', '´'), ('Ó', 'O', '´'),
                           ('Ú', 'U', '´'), ('Ñ', 'N', '˜'), ('Ü', 'U', '¨')]:
        b, m = g[base], marks[mark]
        lean = SLANT * (b.h / 2 + ACCENT_GAP + m.h / 2)  # follow the italic axis above the letter
        g[ch] = compose([(b, 0.0, b.lift), (m, b.w / 2 - m.w / 2 + lean, b.lift + b.h + ACCENT_GAP)])
    return g


def pack(glyphs: dict[str, Glyph]):
    ascent = int(np.ceil(max(gl.lift + gl.y1 for gl in glyphs.values())))
    descent = int(np.ceil(max(gl.a.shape[0] - 1 - gl.y1 - gl.lift for gl in glyphs.values())))
    cell_h = ascent + descent + 1
    rects, x, y = {}, GUTTER, GUTTER
    for ch, gl in glyphs.items():
        w = gl.a.shape[1]
        if x + w + GUTTER > ATLAS_W:
            x, y = GUTTER, y + cell_h + GUTTER
        rects[ch] = (x, y, w)
        x += w + GUTTER
    used_h = y + cell_h + GUTTER
    atlas_h = 1 << int(np.ceil(np.log2(used_h)))
    assert atlas_h <= 2048, atlas_h
    alpha = np.zeros((atlas_h, ATLAS_W), np.float32)
    for ch, gl in glyphs.items():
        x, y, w = rects[ch]
        oy = y + int(round(ascent - (gl.lift + gl.y1)))
        h = gl.a.shape[0]
        alpha[oy:oy + h, x:x + w] = np.maximum(alpha[oy:oy + h, x:x + w], gl.a)
    return alpha, rects, cell_h, ascent


def outline_of(alpha: np.ndarray) -> np.ndarray:
    """Antialiased disk dilation of the fill mask."""
    r = int(np.ceil(OUTLINE))
    src = np.pad(alpha, r)
    h, w = alpha.shape
    out = np.zeros_like(alpha)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            weight = min(1.0, max(0.0, OUTLINE + 0.5 - float(np.hypot(dx, dy))))
            if weight > 0:
                out = np.maximum(out, src[r + dy:r + dy + h, r + dx:r + dx + w] * weight)
    return out


def tint(alpha: np.ndarray, outline: np.ndarray, rgb) -> np.ndarray:
    """Opaque coloured fill over the dark outline and its drop shadow."""
    sx, sy = SHADOW
    shadow = np.zeros_like(outline)
    shadow[sy:, sx:] = outline[:-sy, :-sx] * SHADOW_ALPHA
    back = outline + shadow * (1 - outline)
    a = alpha + back * (1 - alpha)
    mix = np.divide(alpha, a, out=np.zeros_like(a), where=a > 0)[..., None]
    edge = np.array(OUTLINE_RGB, np.float32) / 255
    col = edge + (np.array(rgb, np.float32) / 255 - edge) * mix
    out = np.concatenate([col, a[..., None]], 2)
    return (out * 255 + 0.5).astype(np.uint8)


def shear_extent(gl: Glyph) -> tuple[float, float]:
    """Left and right of the fill once the italic lean (around the baseline) is removed."""
    ys, xs = np.nonzero(gl.a > 0.5)
    x = xs - SLANT * (gl.y1 + gl.lift - (ys + 0.5))
    return float(x.min()), float(x.max() + 1)


def advance(gl: Glyph) -> int:
    x0, x1 = shear_extent(gl)
    return round(x1 - x0 + TRACK)


def bearing(gl: Glyph) -> int:
    # half the lean to the left, so a line's visual middle matches its measured box
    return -round(shear_extent(gl)[0] + SLANT * CAP / 2)


def write_metrics(rects, glyphs, cell_h, ascent, atlas_h):
    lines = [
        '// Generated by tools/gen_font_atlas.py (AR-165). Do not edit by hand.',
        '/** [x, y, width, bearing, advance] in atlas px: cell rect (y from the top, height NEON_FONT.cellH),',
        " *  offset from the pen to the cell's left edge (negative: the outline starts before the pen), pen advance. */",
        'export type NeonGlyph = readonly [number, number, number, number, number]',
        '',
        'export const NEON_FONT = {',
        f'  atlasW: {ATLAS_W},',
        f'  atlasH: {atlas_h},',
        f'  cap: {CAP},',
        f'  cellH: {cell_h},',
        f'  ascent: {ascent},',
        f'  space: {round(SPACE)},',
        f'  track: {TRACK},',
        '}',
        '',
        'export const NEON_GLYPHS: Record<string, NeonGlyph> = {',
    ]
    for ch, (x, y, w) in rects.items():
        gl = glyphs[ch]
        key = ch.replace('\\', '\\\\').replace("'", "\\'")
        lines.append(f"  '{key}': [{x}, {y}, {w}, {bearing(gl)}, {advance(gl)}],")
    lines += ['}', '']
    with open(METRICS, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))


# --- specimen: same layout rules as src/neonText.tsx ------------------------------------------

def measure(text: str, glyphs) -> int:
    return sum(advance(glyphs[c]) if c in glyphs else round(SPACE) for c in text) - TRACK


def wrap(text: str, glyphs, max_w: float | None) -> list[str]:
    lines, cur = [], ''
    for w in text.upper().split(' '):
        cand = w if not cur else cur + ' ' + w
        if max_w is not None and cur and measure(cand, glyphs) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    return lines + [cur]


def draw(canvas, atlas, rects, glyphs, cell_h, ascent, text, x, baseline, max_w=None, line_h=CAP * 1.7):
    for line in wrap(text, glyphs, max_w):
        pen = x
        for c in line:
            if c not in rects:
                pen += round(SPACE)
                continue
            ax, ay, w = rects[c]
            cell = atlas[ay:ay + cell_h, ax:ax + w].astype(np.float32) / 255
            ox, oy = int(pen + bearing(glyphs[c])), int(baseline - ascent)
            dst = canvas[oy:oy + cell_h, ox:ox + w]
            a = cell[..., 3:4]
            dst[...] = dst * (1 - a) + cell[..., :3] * a
            pen += advance(glyphs[c])
        baseline += line_h
    return baseline


def specimen(atlases, rects, glyphs, cell_h, ascent):
    W, H = 2048, 1536
    bg = np.array([7, 6, 11], np.float32) / 255
    canvas = np.ones((H, W, 3), np.float32) * bg
    canvas[990:] = np.array([112, 90, 140], np.float32) / 255  # light floor, like the castle's
    rows = [
        ('white', 'ABCDEFGHIJKLMN'),
        ('white', 'OPQRSTUVWXYZ'),
        ('white', '0123456789'),
        ('white', '. , : ; ! ? ¡ ¿ \' ’ " - · / % × ( )'),
        ('white', 'Á É Í Ó Ú Ñ Ü'),
        ('cyan', 'BEYOND RAGE · HOW TO PLAY'),
        ('red', 'WOLX IS ENRAGED'),
        ('magenta', 'LIVES 3 · ENEMIES 12/40'),
    ]
    args = (rects, glyphs, cell_h, ascent)
    base = 20 + ascent
    for color, text in rows:
        base = draw(canvas, atlases[color], *args, text, 60, base)
    draw(canvas, atlases['gold'], *args, '¿Hay que entrar por la boca hasta su corazón? ¡Sí, AÑÚ!', 60, base + 10, max_w=W - 120)
    out = Image.fromarray((canvas * 255 + 0.5).clip(0, 255).astype(np.uint8))
    # small-size check: HUD lines laid out at cap 64, then minified the way the UI scales them
    y = 1290
    for cap, color, text in [(28, 'white', 'SPACE JUMP · S CROUCH · CLICK PULSE'),
                             (18, 'cyan', 'LIVES 3 · ENEMIES 12/40 · PULSE · CANNON'),
                             (13, 'red', 'WOLX IS ENRAGED · FINAL PHASE · 0123456789')]:
        w, h = measure(text, glyphs) + 80, cell_h + 20
        for x, back in [(40, canvas[-1, 0]), (1060, bg)]:
            strip = np.ones((h, w, 3), np.float32) * back
            draw(strip, atlases[color], *args, text, 40, ascent + 10)
            small = Image.fromarray((strip * 255 + 0.5).clip(0, 255).astype(np.uint8))
            small = small.resize((round(w * cap / CAP), round(h * cap / CAP)), Image.BOX)
            out.paste(small, (x, y))
        y += round(h * cap / CAP) + 12
    out.save(SPECIMEN)


def main():
    glyphs = build_glyphs()
    alpha, rects, cell_h, ascent = pack(glyphs)
    outline = outline_of(alpha)
    os.makedirs(OUT_DIR, exist_ok=True)
    atlases = {}
    for name, rgb in COLORS.items():
        atlases[name] = tint(alpha, outline, rgb)
        Image.fromarray(atlases[name], 'RGBA').save(os.path.join(OUT_DIR, f'neon_{name}.png'), optimize=True)
    write_metrics(rects, glyphs, cell_h, ascent, alpha.shape[0])
    specimen(atlases, rects, glyphs, cell_h, ascent)
    print(f'{len(rects)} glyphs, atlas {ATLAS_W}x{alpha.shape[0]}, cell {cell_h}px, ascent {ascent}px')


if __name__ == '__main__':
    main()
