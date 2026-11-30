#!/usr/bin/env python3
"""Genera las texturas del castillo y una hoja de contacto."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


SIZE = 512
SEED = 2047
SUPERSAMPLE = 3
BG_WIDTH = 1024
# Los paneles contiguos comparten una muestra para que sus bordes sean idénticos.
BG_STRIDE = BG_WIDTH - 1
BG_PERIOD = 4 * BG_STRIDE
BG_NAMES = tuple(f"bg_far_{suffix}.png" for suffix in "abcd")

SANDSTONE = ("#c9a89a", "#e0c4b4", "#a8887c", "#bc9688", "#d0ad99", "#b59387")
SANDSTONE_LIGHT = "#f5c69e"
SANDSTONE_SHADE = "#9a6574"
PAVERS = ("#b58f83", "#be9c8d", "#ae877e", "#ba9788", "#c3a18f", "#be998a")
SLATE = ("#52536d", "#5a5d77", "#5c5370", "#49546b", "#67627b", "#45465f")
MORTAR = "#64494a"
FLOOR_MORTAR = "#755a53"
ROOF_MORTAR = "#303045"
WARM_LIGHT = (1.0, 0.79, 0.62)
STONE_SHADOW = (0.92, 1.03, 1.04)
COOL_LIGHT = (0.75, 0.90, 1.20)
LICHEN = ("#8fa03a", "#b8c24a", "#d1c95c")
WOOD = ("#a9743c", "#7a4f28", "#986031", "#b47c45", "#966334", "#ad723a")
WOOD_GAP = "#482a22"
IRON = "#30262b"
IVY = ("#66672e", "#8fa03a", "#a9ac3a", "#b8c24a", "#d6c655")
MAPLE = ("#801b3b", "#b31e3a", "#d8233c", "#ec3b4f", "#f2566b", "#ff7d64")
FLAG = ("#b02733", "#d94452", "#63132e")
GOLD = ("#e8b64a", "#ffda78", "#bc7534")

IVY_SHAPE = (
    (0, -1), (0.28, -0.49), (0.44, -0.56), (0.73, -0.57),
    (0.63, -0.22), (0.49, 0.00), (0.60, 0.17), (0.34, 0.42),
    (0.14, 0.48), (0, 0.35), (-0.21, 0.50), (-0.49, 0.37),
    (-0.60, 0.16), (-0.49, -0.03), (-0.67, -0.25), (-0.74, -0.54),
    (-0.40, -0.54), (-0.25, -0.48),
)
MAPLE_SHAPE = (
    (0.02, -1), (0.13, -0.69), (0.11, -0.59), (0.20, -0.40),
    (0.24, -0.27), (0.42, -0.54), (0.73, -0.79),
    (0.63, -0.46), (0.66, -0.35), (0.41, -0.10),
    (0.64, -0.16), (0.97, -0.25), (0.78, 0.02),
    (0.62, 0.13), (0.34, 0.19), (0.60, 0.38), (0.33, 0.41),
    (0, 0.33), (-0.25, 0.47), (-0.56, 0.40), (-0.35, 0.22),
    (-0.65, 0.17), (-0.89, 0.01), (-0.99, -0.24), (-0.67, -0.15),
    (-0.43, -0.08), (-0.65, -0.34), (-0.66, -0.48), (-0.76, -0.72),
    (-0.47, -0.58), (-0.36, -0.46), (-0.23, -0.25), (-0.17, -0.46),
    (-0.17, -0.63), (-0.09, -0.71),
)


def rgb(hex_color):
    return np.array([int(hex_color[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


def blend(a, b, amount):
    return a + (b - a) * np.asarray(amount)[..., None]


def ramp(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def field(rng, columns, rows, height=SIZE, width=SIZE):
    """Interpola una retícula de valores con índices periódicos."""
    grid = rng.uniform(-1, 1, (rows, columns))
    x = np.arange(width) * columns / width
    y = np.arange(height) * rows / height
    ix, iy = x.astype(int), y.astype(int)
    right, down = (ix + 1) % columns, (iy + 1) % rows
    u, v = ramp(x - ix), ramp(y - iy)[:, None]
    top = grid[np.ix_(iy, ix)] * (1 - u) + grid[np.ix_(iy, right)] * u
    bottom = grid[np.ix_(down, ix)] * (1 - u) + grid[np.ix_(down, right)] * u
    return top * (1 - v) + bottom * v


def as_image(pixels):
    return Image.fromarray(np.clip(pixels + 0.5, 0, 255).astype(np.uint8))


def masonry(rng, columns, rows, palette, mortar, surface):
    """Pinta las piezas biseladas, envolviendo cada hilada en ambos ejes."""
    broad = field(rng, 21, 23)
    detail = field(rng, 64, 66)
    grain = field(rng, 213, 203)
    joint = rgb(mortar) + (5 * broad + 4 * detail + 1.7 * grain)[..., None]
    pixels = joint.copy()
    colors = [rgb(color) for color in palette]
    sandstone_light, sandstone_shade = map(rgb, (SANDSTONE_LIGHT, SANDSTONE_SHADE))
    is_wall = surface in ("wall", "interior")
    is_floor, is_roof = surface == "floor", surface == "roof"
    if surface == "interior":
        sandstone_light, sandstone_shade = map(rgb, ("#b18c79", "#4e3b48"))
    stagger = SIZE / columns / 2 if not is_floor else 0
    nominal_y = np.linspace(0, SIZE, rows + 1).astype(int) - 19
    edges_y = nominal_y + np.r_[0, rng.integers(-4, 5, rows - 1), 0]

    for row, (start_y, end_y) in enumerate(zip(edges_y, edges_y[1:])):
        offset_x = -23 + int((row % 2) * stagger) + int(rng.integers(-3, 4))
        nominal_x = np.linspace(0, SIZE, columns + 1).astype(int) + offset_x
        jitter = 4 if is_floor else 8
        edges_x = nominal_x + np.r_[0, rng.integers(-jitter, jitter + 1, columns - 1), 0]
        for column, (start_x, end_x) in enumerate(zip(edges_x, edges_x[1:])):
            width, height = end_x - start_x, end_y - start_y
            area = np.ix_(np.arange(start_y, end_y) % SIZE, np.arange(start_x, end_x) % SIZE)
            y, x = np.mgrid[:height, :width] + 0.5
            large, small, grit = broad[area], detail[area], grain[area]
            # Los cantos astillados combinan facetas diagonales y erosión fina.
            skew = rng.uniform(-1.4, 1.4)
            taper = (y / height - 0.5) * (2.5 if is_roof else 0.5)
            side = skew * (y / height - 0.5)
            left = x - side + taper
            right = width - x + side + taper
            top = y + rng.uniform(-1.2, 1.2) * (x / width - 0.5)
            bottom = height - top
            tl, tr, bl, br = rng.uniform(2, 9 if is_wall else 6, 4)
            distance = np.minimum.reduce((
                left, right, top, bottom,
                (left + top - tl) * 0.707,
                (right + top - tr) * 0.707,
                (left + bottom - bl) * 0.707,
                (right + bottom - br) * 0.707,
            ))
            distance += 0.85 * large + 0.8 * small - (1.42 if is_wall else 0.81)
            if rng.random() < (0.68 if is_wall else 0.34):
                bite_x = rng.uniform(0.14, 0.86) * width
                bite_side = top if rng.random() < 0.6 else bottom
                notch = (np.abs(x - bite_x) * rng.uniform(0.55, 1.3) + bite_side * 0.75)
                distance = np.minimum(distance, notch - rng.uniform(2.1, 4.2) + small)

            base = colors[int(rng.integers(len(colors)))].copy()
            if surface == "wall":
                base = blend(base, rgb(SANDSTONE[0]), 0.12)
            base += rng.uniform(-4, 4)
            face = 8 * large + 3.0 * small + 1.55 * grit
            face += 4 * ramp((large + 0.54) * 6) - 5 * ramp((large - 0.33) * 6)
            face += (0.5 - y / height) * (14 if is_wall else 6)
            if is_floor:
                if (row, column) in ((1, 5), (4, 2), (6, 7)):
                    base -= (25, 21, 18)
                oval = ((x - width * rng.uniform(0.44, 0.56)) / (width * 0.53)) ** 2
                oval += ((y - height * rng.uniform(0.44, 0.56)) / (height * 0.51)) ** 2
                worn = np.exp(-2 * oval) * (0.8 + 0.2 * large)
                face += worn * (rng.uniform(8, 17) - 2 * grit) + 5 * small - 4 * ramp((-large - 0.25) * 2)
            if is_roof:
                split = (x / width - 0.54) + (y / height - 0.5) * rng.uniform(-0.6, 0.6)
                face += 7 * ramp(split * 10) - 11 * np.exp(-y / 5)
                face += 6 * np.exp(-((bottom - 3) / 2.8) ** 2)

            depth = np.maximum(distance, 0)
            bevel = np.exp(-depth / (2.45 if is_wall else 1.65))
            upper = ramp(0.5 + (bottom - top) / 19)
            leftward = ramp(0.5 + (right - left) / 19)
            side_face = np.exp(-np.minimum(left, right) / 8)
            lighting = (0.55 + 0.45 * leftward) * upper
            shadow = (1 - upper) * (0.73 - 0.22 * leftward) + side_face * (1 - leftward) * 0.36
            if is_roof:
                lighting = 0.3 + 0.55 * (1 - upper)
                shadow = 0.35 + 0.25 * upper
            rock = base + face[..., None]
            rock += (bevel * lighting * (49 if is_wall else 34))[..., None] * (
                COOL_LIGHT if is_roof else WARM_LIGHT
            )
            rock -= (bevel * shadow * (51 if is_wall else 36))[..., None] * STONE_SHADOW
            # Pequeños poros y golpes, agrupados por la veta de la piedra.
            pits = ramp((grit + small * 0.62 - 0.83) * 4) * ramp(depth / 3)
            rock -= (pits * (13 if is_wall else 8))[..., None] * STONE_SHADOW

            if is_wall:
                lit_facet = (tl + rng.uniform(3, 11) - left * 0.55 - top * 1.1 + 1.7 * small) / 2.6
                dark_facet = (br + rng.uniform(5, 14) - right * 0.57 - bottom + 1.9 * small) / 3.4
                rock = blend(rock, sandstone_light, 0.44 * ramp(lit_facet))
                rock = blend(rock, sandstone_shade, 0.42 * ramp(dark_facet))
                if rng.random() < 0.46:
                    depth_from_edge = top if rng.random() < 0.55 else bottom
                    start = rng.uniform(0.16, 0.84) * width
                    length = rng.uniform(7, 18)
                    trail = start + rng.uniform(-0.63, 0.63) * depth_from_edge
                    trail += rng.uniform(-1.0, 1.0) * np.maximum(depth_from_edge - length * 0.42, 0)
                    fade = ramp((length - depth_from_edge) / (length * 0.7))
                    cut = ramp(1.4 - np.abs(x - trail) + small * 0.45)
                    rock = blend(rock, sandstone_shade * 0.78, 0.42 * fade * cut)

            if surface == "wall" and rng.random() < 0.47:
                moss_x = rng.choice((0.07, 0.18, 0.77, 0.92)) * width
                moss_y = rng.choice((0.07, 0.92)) * height
                patch = 0.82 - ((x - moss_x) / rng.uniform(13, 24)) ** 2 - ((y - moss_y) / 12) ** 2
                flecks = patch + 0.56 * large + 1.2 * small + 0.9 * grit
                moss = blend(rgb(LICHEN[0]), rgb(LICHEN[1]), ramp((flecks - 0.83) * 1.65))
                moss = blend(moss, rgb(LICHEN[2]), ramp((flecks - 1.18) * 1.8) * upper * 0.64)
                rock = blend(rock, moss, ramp((flecks - 0.60) * 3.3) * 0.70)
                joint_moss = (1 - ramp(np.abs(distance) / 3.5)) * ramp((flecks - 0.47) * 2)
                pixels[area] = blend(joint[area], moss * 0.76, joint_moss * 0.7)

            pixels[area] = blend(pixels[area], rock, ramp(distance * (1.3 if is_wall else 1) + 0.5))

    return as_image(pixels)


def wall_block(rng):
    """Arenisca rosa en hiladas alternas, con líquenes junto a las juntas."""
    return masonry(rng, 4, 8, SANDSTONE, MORTAR, "wall")


def floor_stone(rng):
    """Losas beige rosado con juntas finas y centros gastados por el uso."""
    return masonry(rng, 8, 8, PAVERS, FLOOR_MORTAR, "floor")


def roof_slate(rng):
    """Tejas de pizarra fría, alternadas y con luz en el labio inferior."""
    return masonry(rng, 6, 12, SLATE, ROOF_MORTAR, "roof")


def throne_stone(rng):
    """Arenisca de interior, con facetas cálidas y juntas violáceas."""
    colors = ("#796170", "#876c68", "#8b7169", "#715762", "#94786e", "#6c5963")
    return masonry(rng, 4, 8, colors, "#45323e", "interior")


def throne_pavers(rng):
    """Losas de pizarra oscura con bordes labrados."""
    colors = ("#484958", "#515060", "#424453", "#4a4657", "#555064", "#414250")
    return masonry(rng, 5, 5, colors, "#292638", "floor")


def throne_gold(rng):
    """Latón bruñido con pátina rojiza y arañazos finos."""
    broad = field(rng, 8, 8)
    grain = field(rng, 46, 5)
    fine = field(rng, 183, 122)
    color = blend(rgb("#76502f"), rgb("#cc9b55"), 0.65 + 0.34 * broad + 0.12 * grain)
    color = blend(color, rgb("#68413c"), 0.62 * ramp((-broad + 0.55 * fine - 0.61) * 2.7))
    return as_image(color + (5 * grain + 4 * fine)[..., None])


def throne_runner(rng):
    """Alfombra carmesí con orla de rombos, repetible a lo largo del carril."""
    y, x = np.mgrid[:SIZE, :SIZE] + 0.5
    edge = np.minimum(y, SIZE - y)
    broad, fibers = field(rng, 13, 15), field(rng, 173, 195)
    weave = 3.8 * broad + 2.2 * fibers + 1.3 * np.cos((x + y) * np.pi / 2)
    wear = np.exp(-((y - SIZE / 2) / 118) ** 2)
    cloth = blend(rgb("#511525"), rgb("#922e3c"), 0.65 + 0.24 * wear + 0.07 * broad)
    tone = 0.5 + 0.2 * np.cos((x * 2 + y) * np.pi / 32) * np.cos((x * 2 - y) * np.pi / 32)
    cloth += ((3 * wear * tone + weave)[..., None]) * WARM_LIGHT

    def stripe(at, width):
        return 1 - ramp(np.abs(edge - at) - width * 0.5)

    brass = rgb("#b88655") + (weave * 1.3)[..., None]
    cloth = blend(cloth, rgb("#381725"), 0.81 * stripe(27, 47))
    cloth = blend(cloth, brass, np.maximum.reduce((stripe(8, 3), stripe(12, 1),
                                                  stripe(45, 2), stripe(51, 4), stripe(55, 1))))
    diamond = np.abs((x + 32) % 64 - 32) / 20 + np.abs(edge - 28) / 10
    trim = np.maximum(1 - ramp(np.abs(diamond - 1) * 11), 0.72 * (1 - ramp((diamond - 0.35) * 14)))
    return as_image(blend(cloth, brass, trim))


def throne_velvet(rng):
    """Terciopelo capitoné, surcos diagonales y botones de latón."""
    y, x = np.mgrid[:SIZE, :SIZE] / SIZE
    a, b = (2 * x + 3 * y) % 1, (2 * x - 3 * y) % 1
    da, db = np.minimum(a, 1 - a), np.minimum(b, 1 - b)
    tuft = np.sin(np.pi * a) * np.sin(np.pi * b)
    seam = np.exp(-np.minimum(da, db) * 25)
    grain = 4.5 * field(rng, 17, 22) + 2.7 * field(rng, 133, 173)
    cloth = blend(rgb("#4a1429"), rgb("#a93d4f"), 0.30 + 0.66 * tuft - 0.22 * seam)
    cloth += grain[..., None] * WARM_LIGHT
    buttons = 1 - ramp((np.hypot(da, db) - 0.054) * 80)
    button_tone = rgb("#9c6a42") + ((a < 0.054) * 28 + grain)[..., None]
    return as_image(blend(cloth, button_tone, buttons))


def throne_glass(rng):
    """Vidriera emplomada con rosetón, luna y tres lancetas."""
    canvas = Image.new("RGB", (SIZE * SUPERSAMPLE, SIZE * SUPERSAMPLE), "#171827")
    draw = ImageDraw.Draw(canvas)
    lead = "#252037"

    def pane(points, color, width=3):
        points = [(round(x * SUPERSAMPLE), round(y * SUPERSAMPLE)) for x, y in points]
        tint = np.clip(rgb(color) + rng.uniform(-7, 7), 0, 255).astype(int)
        draw.polygon(points, fill=tuple(tint))
        draw.line(points + points[:1], fill=lead, width=width * SUPERSAMPLE, joint="curve")

    def circle(x, y, radius, fill, outline=lead, width=3):
        bounds = tuple(round(v * SUPERSAMPLE) for v in (x - radius, y - radius, x + radius, y + radius))
        draw.ellipse(bounds, fill=fill, outline=outline, width=width * SUPERSAMPLE)

    cool = ("#466c79", "#3d8290", "#4a617c", "#6a658b", "#597d8a")
    warm = ("#925771", "#a2597b", "#b4778d", "#745478")
    for row, y in enumerate(range(-16, SIZE + 56, 56)):
        for i, x in enumerate(range(-24, SIZE + 57, 56)):
            x += 28 * (row % 2)
            pane(((x - 28, y), (x, y - 56), (x + 28, y), (x, y + 56)),
                 cool[(i + row * 3) % len(cool)], 2)

    for i, x in enumerate((113, 256, 399)):
        top = 262 if i == 1 else 292
        pane(((x - 57, 512), (x + 57, 512), (x + 57, top + 83),
              (x + 37, top + 38), (x, top), (x - 37, top + 38), (x - 57, top + 83)), "#b09569")
        pane(((x - 47, 512), (x, 512), (x, top + 12), (x - 30, top + 45),
              (x - 47, top + 88)), warm[i])
        pane(((x, 512), (x + 47, 512), (x + 47, top + 88), (x + 30, top + 45),
              (x, top + 12)), cool[i + 1])
        for y in (top + 105, top + 169, top + 233):
            pane(((x, y - 32), (x + 25, y), (x, y + 32), (x - 25, y)), "#807c9a")
            pane(((x, y - 17), (x + 10, y), (x, y + 17), (x - 10, y)), "#cfaa72", 2)

    cx, cy = 256, 193
    circle(cx, cy, 106, "#9a7b71", width=5)
    circle(cx, cy, 96, "#3d4f69")
    for i in range(12):
        angle = i * np.pi / 6 - np.pi / 2
        petal = ((35, -0.17), (67, -0.24), (86, 0), (67, 0.24), (35, 0.17))
        points = [(cx + r * np.cos(angle + da), cy + r * np.sin(angle + da)) for r, da in petal]
        pane(points, (cool[1], warm[1], "#b59876")[i % 3])
    circle(cx, cy, 40, "#687a98", width=4)
    circle(cx - 2, cy, 28, "#dec6a0", width=2)
    circle(cx + 8, cy - 6, 22, "#687a98", outline="#687a98", width=1)
    for x, y in ((cx + 11, cy - 8), (cx + 18, cy + 6)):
        pane(((x, y - 6), (x + 4, y), (x, y + 6), (x - 4, y)), "#dcb4a4", 1)

    pixels = np.asarray(canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS), dtype=float)
    mottling = 9 * field(rng, 26, 27) + 3.4 * field(rng, 170, 133)
    return as_image(pixels + mottling[..., None])


def wood_plank(rng):
    """Tablones verticales con vetas onduladas, nudos y clavos de hierro."""
    slow = field(rng, 23, 5)
    fine = field(rng, 145, 12)
    pores = field(rng, 165, 66)
    pixels = np.empty((SIZE, SIZE, 3))
    y = np.arange(SIZE)[:, None] + 0.5
    edges = np.arange(9) * 64 - 22 + np.r_[0, rng.integers(-9, 10, 7), 0]
    iron = rgb(IRON)

    for index, (start, end) in enumerate(zip(edges, edges[1:])):
        width = end - start
        columns = np.arange(start, end) % SIZE
        x = np.arange(width)[None, :] + 0.5
        broad, grain, pits = (source[:, columns] for source in (slow, fine, pores))
        grain_x = x + broad * 4.5 + 1.1 * np.sin(y * 2 * np.pi / SIZE + rng.uniform(0, 6.28))
        knot_radius = None
        if index not in (2, 6):
            knot_x = rng.uniform(0.27, 0.73) * width
            knot_y = rng.uniform(14, SIZE - 14)
            dy = (y - knot_y + SIZE / 2) % SIZE - SIZE / 2
            dx = x - knot_x - 0.06 * dy
            knot_radius = np.hypot(dx, dy * rng.uniform(0.24, 0.34))
            warp = np.exp(-((x - knot_x) / 16) ** 2 - (dy / 45) ** 2)
            grain_x += np.tanh(dx * 0.19) * warp * 7

        bands = np.sin(grain_x * 0.44 + grain * 0.28) + 0.43 * np.sin(grain_x * 1.13 + broad * 2)
        veins = ramp((bands + grain * 0.37 - 0.27) * 1.9)
        wood_light = 15 * broad + 4 * grain + 2 * pits - 14 * veins
        wood_light += 8 * ramp((-bands - 0.29) * 1.6)
        if knot_radius is not None:
            rings = ramp((np.cos(knot_radius * 2.15) - 0.17) * 1.55)
            wood_light -= (31 * rings + 14) * np.exp(-(knot_radius / 9.0) ** 2)
            wood_light -= 29 * np.exp(-(knot_radius / 2.4) ** 2)

        ripple = 0.55 * broad + grain * 0.24
        left = x + ripple
        right = width - x - ripple
        distance = np.minimum(left, right) - 1.1
        relief = 31 * np.exp(-np.maximum(left - 1.1, 0) / 2.25)
        relief -= 30 * np.exp(-np.maximum(right - 1.1, 0) / 2.2)
        base = rgb(WOOD[(index * 5) % len(WOOD)])
        base = blend(base, rgb(WOOD[0]), 0.25)
        board = base + (wood_light + relief)[..., None] * WARM_LIGHT
        board = blend(rgb(WOOD_GAP) + (4 * broad)[..., None], board, ramp(distance + 0.5))

        for nail_row in (102, 356):
            for nail_column in (0.16, 0.84):
                nx = nail_column * width + rng.uniform(-2, 2)
                ny = nail_row + rng.uniform(-7, 7)
                dy = (y - ny + SIZE / 2) % SIZE - SIZE / 2
                dx = x - nx
                radius = np.hypot(dx, dy)
                board = blend(board, board * 0.56, ramp((6.0 - radius) / 3.4))
                head = iron + (27 * np.exp(-((dx + 0.9) ** 2 + (dy + 1.35) ** 2) / 2.1))[..., None]
                head -= (10 * ramp((dx + dy + 0.8) / 3.0))[..., None]
                board = blend(board, head, ramp(3.0 - radius))

        pixels[:, columns] = board

    return as_image(pixels)


def leaf(draw, x, y, size, angle, color, shape, aspect):
    """Dibuja una hoja facetada y la repite donde cruza un borde lateral."""
    x %= SIZE
    cos, sin = np.cos(angle), np.sin(angle)
    tint = np.array(color)
    fill = tuple(tint.astype(int))
    light = tuple(np.clip(tint + (16, 12, 5), 0, 255).astype(int))
    shade = tuple(np.clip(tint * (0.85, 0.79, 0.85), 0, 255).astype(int))
    vein = tuple(np.clip(tint + (24, 13, 6), 0, 255).astype(int))

    for offset in (-SIZE, 0, SIZE):
        cx = x + offset
        if cx + size * 1.35 < 0 or cx - size * 1.35 >= SIZE:
            continue

        def points(local):
            return [
                (round((cx + size * (px * aspect * cos - py * sin)) * SUPERSAMPLE),
                 round((y + size * (px * aspect * sin + py * cos)) * SUPERSAMPLE))
                for px, py in local
            ]

        draw.polygon(points(shape), fill=fill)
        if shape is IVY_SHAPE:
            draw.polygon(points((shape[0], *shape[1:7], (0.04, 0.32), (0.14, -0.19))), fill=shade)
            draw.polygon(points((shape[0], (0.02, -0.13), (0.00, 0.16), shape[-1], shape[-2])), fill=light)
            secondary = ((-0.60, -0.42), (0.53, -0.40))
        else:
            draw.polygon(points((shape[0], *shape[1:8], (0.05, 0.29), (0.08, -0.20))), fill=shade)
            draw.polygon(points(((0.03, 0.27), (-0.24, -0.12), shape[29], shape[30], (-0.18, -0.19))), fill=light)
            secondary = ((-0.44, -0.40), (0.46, -0.47), (-0.60, -0.09), (0.61, -0.11))
        if size > 7:
            draw.line(points(((0, 0.52), (0.03, -0.20), (0.01, -0.69))), fill=vein,
                      width=max(1, round(size * 0.028 * SUPERSAMPLE)))
            for tip in secondary:
                draw.line(points(((0.025, 0.17), tip)), fill=light, width=max(1, round(size * 0.016 * SUPERSAMPLE)))


def stem(draw, points, color, width):
    """Traza una rama o tallo con repetición horizontal."""
    for offset in (-SIZE, 0, SIZE):
        coords = [(round((x + offset) * SUPERSAMPLE), round(y * SUPERSAMPLE)) for x, y in points]
        draw.line(coords, fill=color, width=round(width * SUPERSAMPLE), joint="curve")


def moss_trim(rng):
    """Hiedra dorada en cascadas, con tallos finos y fondo transparente."""
    canvas = Image.new("RGBA", (SIZE * SUPERSAMPLE, SIZE * SUPERSAMPLE))
    draw = ImageDraw.Draw(canvas)
    palette = [rgb(color) for color in IVY]
    leaves = []
    crowns = ((-4, 345), (55, 178), (112, 279), (179, 147), (228, 390),
              (297, 227), (359, 327), (425, 162), (477, 267))

    for crown_x, length in crowns:
        for strand in range(5):
            x0 = crown_x + rng.uniform(-31, 31)
            end = length * rng.uniform(0.35, 0.91) if strand else length
            drift = rng.uniform(-34, 34)
            amplitude = rng.uniform(4, 17)
            phase = rng.uniform(0, 2 * np.pi)
            t = np.linspace(0, 1, 20)
            xs = x0 + drift * t + np.sin(t * 7 + phase) * amplitude
            stem(draw, list(zip(xs, t * end - 12)), (107, 96, 37), rng.uniform(1.0, 2.5))
            position = rng.uniform(0, 12)
            side = rng.choice((-1, 1))
            while position < end:
                progress = position / end
                size = rng.uniform(11, 23) * (1 - progress * 0.6)
                x = np.interp(progress, t, xs) + side * size * rng.uniform(0.33, 0.75)
                angle = -side * rng.uniform(1.6, 2.8)
                tone = int(rng.choice(5, p=(0.16, 0.28, 0.20, 0.24, 0.12)))
                leaves.append((rng.random() + (1 - progress) * 0.25, x, position - 12, size, angle, tone))
                position += rng.uniform(0.72, 1.55) * size
                side *= -1

    for x in np.arange(0, SIZE, 7):
        leaves.append((1.18 + rng.random(), x + rng.uniform(-12, 12), rng.uniform(-10, 38),
                       rng.uniform(13, 25), rng.uniform(-np.pi, np.pi), int(rng.integers(2, 5))))

    for _, x, y, size, angle, tone in sorted(leaves):
        color = palette[tone] + rng.uniform(-7, 8)
        leaf(draw, x, y, size, angle, color, IVY_SHAPE, rng.uniform(0.72, 1.03))

    return canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def leaves_red(rng):
    """Copa de arce carmesí con capas de hojas y huecos entre racimos."""
    canvas = Image.new("RGBA", (SIZE * SUPERSAMPLE, SIZE * SUPERSAMPLE))
    draw = ImageDraw.Draw(canvas)
    palette = [rgb(color) for color in MAPLE]
    clusters = (
        (5, 193, 74, 126), (65, 94, 72, 71), (133, 183, 60, 74),
        (210, 111, 74, 61), (262, 208, 66, 79), (332, 148, 82, 78),
        (425, 112, 67, 86), (468, 233, 57, 99), (101, 309, 66, 61),
        (192, 292, 56, 62), (310, 334, 62, 67), (396, 273, 62, 73),
        (19, 365, 37, 65), (436, 373, 48, 51),
    )

    for cx, cy, rx, ry in clusters:
        direction = rng.choice((-1, 1))
        branch = [(cx - direction * rx * 0.75, cy + ry * 0.83), (cx, cy + ry * 0.27),
                  (cx + direction * rx * 0.26, cy - ry * 0.24)]
        stem(draw, branch, (96, 39, 40), 3.3)
        stem(draw, [(cx, cy + ry * 0.25), (cx - direction * rx * 0.23, cy - ry * 0.25)], (108, 43, 42), 1.5)

    for layer, count in enumerate((23, 25, 16)):
        for cx, cy, rx, ry in clusters:
            for _ in range(count):
                radius = np.sqrt(rng.random())
                theta = rng.uniform(0, 2 * np.pi)
                x = cx + np.cos(theta) * radius * rx
                y = cy + np.sin(theta) * radius * ry - 9 * layer
                size = rng.uniform(12, 28) * (1.06 - 0.21 * radius + 0.06 * layer)
                tone = min(5, int(rng.integers(0, 3)) + layer + int(y < 125 and layer > 0))
                color = palette[tone] + rng.uniform(-8, 6)
                angle = theta + np.pi / 2 + rng.uniform(-1.15, 1.15)
                leaf(draw, x, y, size, angle, color, MAPLE_SHAPE, rng.uniform(0.73, 1.0))

    return canvas.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def curve(start, control_a, control_b, end):
    """Muestrea un segmento Bézier cúbico."""
    t = np.linspace(0, 1, 24)[:, None]
    return (1 - t) ** 3 * start + 3 * (1 - t) ** 2 * t * control_a + 3 * (1 - t) * t ** 2 * control_b + t ** 3 * end


def banner_red(rng):
    """Estandarte rojo con dobladillo dorado, tridente y cola de golondrina."""
    height = 1024
    y, x = np.mgrid[:height, :SIZE] + 0.5
    nx, ny = (x - SIZE / 2) / 210, y / height
    sway = 5.5 * np.sin(ny * 6.9) + 2.2 * np.sin(ny * 17)
    half_width = 211 - 7 * np.sin(ny * 2.9) + 2.5 * ny
    local_x = x - SIZE / 2 - sway
    left, right = half_width + local_x, half_width - local_x
    top_y = 24 + 12 * (1 - np.clip(nx ** 2, 0, 1)) + 2 * np.sin(nx * 4.5)
    # El corte en V deja dos puntas y un ribete de anchura constante.
    tail_y = 751 + 1.08 * np.abs(local_x) + 4 * np.sin(nx * 9)
    edge = np.minimum.reduce((left, right, y - top_y, (tail_y - y) / 1.47))
    alpha = ramp(edge + 0.5)

    broad = field(rng, 13, 12, height)
    fibers = field(rng, 180, 132, height)
    fold_x = nx + 0.028 * np.sin(ny * 7) + 0.032 * np.sin(nx * 6 + ny * 6)
    fold_x += 0.11 * np.sin(nx * 2 + 0.5) * np.exp(-ny * 2.8)
    fold = np.sin(fold_x * 12.6 + 0.55) + 0.39 * np.sin(fold_x * 27 - ny * 2.15)
    valleys = ramp((-fold + 0.14) * 0.80)
    ridge = ramp((fold - 0.17) * 0.82)
    drape = (y - top_y - 72 * (1 - np.clip(nx ** 2, 0, 1))) / 13
    gathers = np.exp(-drape ** 2) * np.exp(-ny * 3.7)
    hem_shadow = np.exp(-((edge - 16) / 3.0) ** 2)
    weave = 1.45 * fibers + 0.8 * np.sin(x * 2.6 + y * 0.6)
    crimson, scarlet, wine = map(rgb, FLAG)
    cloth = blend(crimson, scarlet, 0.18 + 0.52 * ridge)
    cloth = blend(cloth, wine, 0.47 * valleys + 0.37 * gathers + 0.21 * hem_shadow)
    cloth += (4.5 * broad + weave)[..., None] * WARM_LIGHT

    gold, shine, ochre = map(rgb, GOLD)
    trim = blend(gold, ochre, 0.18 + 0.40 * valleys)
    trim = blend(trim, shine, 0.36 * ridge + 0.48 * np.exp(-((edge - 3.0) / 1.8) ** 2))
    trim = blend(trim, ochre, 0.64 * np.exp(-((edge - 11.5) / 1.03) ** 2))
    trim += (weave + 2 * broad)[..., None]
    cloth = blend(cloth, trim, 1 - ramp(edge - 13.0))

    mark = Image.new("L", (SIZE * SUPERSAMPLE, height * SUPERSAMPLE))
    pen = ImageDraw.Draw(mark)
    spine = ((256, 184), (298, 237), (271, 217), (270, 345), (277, 378),
             (256, 440), (235, 378), (242, 345), (241, 217), (214, 237))
    pen.polygon([(px * SUPERSAMPLE, py * SUPERSAMPLE) for px, py in spine], fill=255)
    # Brazos curvos de la garra, reflejados alrededor del asta central.
    arm = np.concatenate((
        curve((173, 225), (171, 257), (148, 271), (151, 301)),
        curve((151, 301), (159, 328), (206, 335), (240, 373)),
        curve((240, 373), (231, 344), (218, 326), (190, 302)),
        curve((190, 302), (177, 288), (183, 254), (173, 225)),
    ))
    barb = ((181, 319), (186, 350), (209, 360), (244, 396), (231, 365), (209, 342))
    for path in (arm, barb):
        for direction in (-1, 1):
            pen.polygon([(round((256 + direction * (px - 256)) * SUPERSAMPLE), round(py * SUPERSAMPLE))
                         for px, py in path], fill=255)

    emblem = np.asarray(mark.resize((SIZE, height), Image.Resampling.LANCZOS)) / 255
    shadow = np.zeros_like(emblem)
    shadow[3:, 2:] = emblem[:-3, :-2]
    cloth = blend(cloth, wine * 0.80, shadow * 0.58)
    crest = blend(gold, shine, 0.13 + 0.44 * ridge)
    crest = blend(crest, ochre, 0.38 * valleys + 0.22 * ramp((nx - 0.04) * 5) + 0.16 * ramp((y - 310) / 125))
    crest += (2.2 * broad + weave)[..., None]
    cloth = blend(cloth, crest, emblem)
    return as_image(np.dstack((cloth * (alpha > 0)[..., None], 255 * alpha)))


def flame():
    """Pinta una llama de tres puntas con una base redondeada."""
    width, height = 256, 512
    outline = np.concatenate([curve(*segment)[:-1] for segment in (
        ((153, 16), (134, 66), (143, 102), (163, 143)),
        ((163, 143), (184, 191), (181, 241), (158, 286)),
        ((158, 286), (194, 266), (202, 190), (207, 132)),
        ((207, 132), (244, 186), (204, 238), (201, 280)),
        ((201, 280), (208, 323), (225, 383), (206, 436)),
        ((206, 436), (195, 485), (166, 514), (122, 511)),
        ((122, 511), (65, 510), (28, 474), (39, 409)),
        ((39, 409), (49, 356), (63, 338), (51, 289)),
        ((51, 289), (39, 252), (35, 215), (57, 177)),
        ((57, 177), (51, 240), (106, 256), (91, 320)),
        ((91, 320), (115, 285), (76, 251), (97, 195)),
        ((97, 195), (121, 138), (114, 69), (153, 16)),
    )])
    y = np.arange(height)[:, None] + 0.5
    x = np.arange(width) + 0.5
    distance_sq = np.full((height, width), np.inf)
    inside = np.zeros((height, width), dtype=bool)
    for (ax, ay), (bx, by) in zip(outline, np.roll(outline, -1, axis=0)):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx ** 2 + dy ** 2), 0, 1)
        distance_sq = np.minimum(distance_sq, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2)
        if dy != 0:
            inside ^= ((ay > y) != (by > y)) & (x < ax + (y - ay) * dx / dy)
    edge = np.sqrt(distance_sq) * np.where(inside, 1, -1)

    alpha = ramp((edge + 5) / 16) * ramp((height - y) / 40) * ramp((y - 16) / 68)
    alpha *= 1 - ramp((x - 172) / 25) * (1 - ramp((y - 132) / 77))
    alpha *= 1 - ramp((89 - x) / 23) * (1 - ramp((y - 177) / 75))

    # Las bandas de color se curvan hacia el eje caliente de la llama.
    axis = 127 + 16 * np.sin((y - 252) / 51)
    glow = np.exp(-((x - axis) / (14 + 20 * ramp((y - 245) / 220))) ** 2)
    heat = edge * (0.84 + 0.28 * glow) + 6 * glow * ramp((edge - 8) / 15)
    red, orange, yellow, cream = map(rgb, ("#c62d12", "#f26b1d", "#ffb33a", "#fff3c4"))
    color = blend(red, orange, ramp((heat - 7) / 19))
    color = blend(color, yellow, ramp((heat - 20) / 27))
    core = ramp((heat - 34) / 27) * ramp((y - 259) / 194) * ramp(glow / 0.84)
    color = blend(color, cream, core)
    return as_image(np.dstack((color, 255 * alpha)))


def embers(rng):
    """Reparte brasas y chispas con halos que cruzan los límites del mosaico."""
    size = 256
    y, x = np.mgrid[:size, :size] + 0.5
    orange, yellow = map(rgb, ("#e8571b", "#ffdc77"))
    pixels = np.zeros((size, size, 4))
    pixels[..., :3] = orange
    centers = (
        (2, 35), (58, 13), (99, 47), (158, 16), (225, 29),
        (27, 84), (76, 101), (130, 73), (187, 92), (241, 78),
        (49, 145), (96, 126), (150, 149), (191, 131), (228, 162),
        (16, 202), (69, 185), (113, 223), (163, 195), (213, 217),
        (42, 245), (150, 253),
    )
    for index, (cx, cy) in enumerate(centers):
        dx = (x - cx + size / 2) % size - size / 2
        dy = (y - cy + size / 2) % size - size / 2
        angle = rng.uniform(0, np.pi)
        u = dx * np.cos(angle) + dy * np.sin(angle)
        v = -dx * np.sin(angle) + dy * np.cos(angle)
        radius = rng.uniform(1.0, 2.7)
        stretch = rng.uniform(1.8, 2.6) if index % 3 == 0 else rng.uniform(1.0, 1.35)
        distance = np.hypot(u / (radius * stretch), v / radius)
        core = 1 - ramp((distance - 0.23) / 0.96)
        halo = (1 - ramp(distance / 3.1)) ** 2
        alpha = rng.uniform(187, 255) * (0.76 * core + 0.24 * halo)
        brighter = alpha > pixels[..., 3]
        pixels[brighter, :3] = blend(orange, yellow, ramp((1.14 - distance[brighter]) / 0.91))
        pixels[brighter, 3] = alpha[brighter]
    return as_image(pixels)


def backdrop_profile(anchors, relief, rounded=False):
    x = np.arange(BG_PERIOD) / BG_STRIDE
    positions, heights = np.asarray(anchors).T
    segment = np.searchsorted(positions, x, side="right") - 1
    t = (x - positions[segment]) / (positions[segment + 1] - positions[segment])
    if rounded:
        t = ramp(t)
    return heights[segment] + t * (heights[segment + 1] - heights[segment]) + relief


def backdrop_layer(profile, high, low, texture, fog):
    """Pinta una ladera con neblina al pie y una transición de alfa de 1–2 px."""
    depth = np.arange(SIZE)[:, None] + 0.5 - profile
    color = blend(rgb(high), rgb(low), ramp(depth / 182))
    color += texture[..., None] * np.array((1, 0.9, 1.03))
    color = blend(color, rgb("#bcb3cd"), fog)
    alpha = 255 * ramp((depth + 0.85) / 1.7)
    return as_image(np.dstack((color, alpha)))


def backdrop_polygon(draw, points, color):
    draw.polygon([(round(x * SUPERSAMPLE), round(y * SUPERSAMPLE)) for x, y in points], fill=color)


def castle_arch(draw, x, spring, width, sill, color):
    t = np.linspace(np.pi, 2 * np.pi, 13)
    top = [(x + width / 2 * np.cos(a), spring + width / 2 * np.sin(a)) for a in t]
    backdrop_polygon(draw, [*top, (x + width / 2, sill), (x - width / 2, sill)], color)


def castle_facade(draw, rng, x, top, width, base, palette, windows, roof=0, gate=False):
    """Termina un paño de muralla o una torre con dos caras, piedra y huecos."""
    front, side, light, shade, tile, glass = palette
    right = x + width
    depth = min(22, width * 0.26)
    drop = min(8, width * 0.13)
    backdrop_polygon(draw, ((x, top), (right, top), (right, base), (x, base)), front)
    backdrop_polygon(draw, ((right, top), (right + depth, top + drop),
                            (right + depth, base + drop), (right, base)), side)

    # Pocas pinceladas de sillería para mantener la escala de la fortaleza.
    for y in range(top + 15, base - 5, 11):
        for start in rng.uniform(x + 2, right - 10, max(1, width // 23)):
            end = min(start + rng.uniform(5, 18), right - 2)
            backdrop_polygon(draw, ((start, y), (end, y), (end - 2, y + 2), (start + 2, y + 2)),
                             light if rng.random() < 0.42 else side)

    if roof:
        peak = (x + width * 0.56, top - roof)
        eave = top + 3
        backdrop_polygon(draw, (peak, (x, eave), (right, eave), (right + depth, eave + drop)), tile)
        backdrop_polygon(draw, (peak, (x, eave), (x + width * 0.29, eave + 1)), light)
        backdrop_polygon(draw, (peak, (right, eave), (right + depth, eave + drop)), shade)
        backdrop_polygon(draw, ((x, eave), (right, eave), (right, eave + 4), (x, eave + 4)), side)
        if roof > 49:
            px, py = peak
            backdrop_polygon(draw, ((px - 1, py + 6), (px + 1, py + 6), (px, py - 12)), shade)
    else:
        merlon = 8 if width < 50 else 11
        for start in np.linspace(x, right - merlon - 3, max(3, round(width / 18))):
            backdrop_polygon(draw, ((start, top), (start, top - 9), (start + merlon, top - 9),
                                    (start + merlon + 3, top - 6), (start + merlon + 3, top + 2)), light)
            backdrop_polygon(draw, ((start + merlon, top - 9), (start + merlon + 3, top - 6),
                                    (start + merlon + 3, top + 2), (start + merlon, top)), side)
        backdrop_polygon(draw, ((x, top + 4), (right, top + 4), (right, top + 7), (x, top + 7)), side)

    for window_x, window_y in windows:
        wx, wy = x + window_x, top + window_y
        castle_arch(draw, wx, wy, 7, wy + 9, shade)
        castle_arch(draw, wx - 0.8, wy, 2.8, wy + 6, glass)
    if gate:
        castle_arch(draw, x + width * 0.58, top + 39, 34, base, light)
        castle_arch(draw, x + width * 0.58, top + 40, 25, base, shade)


def backdrop_castle(rng, watchtower=False):
    canvas = Image.new("RGBA", (BG_WIDTH * SUPERSAMPLE, SIZE * SUPERSAMPLE))
    draw = ImageDraw.Draw(canvas)
    distant = ("#9293b2", "#8187a9", "#a5a1bc", "#7980a5", "#8289ad", "#b8aec4")
    stone = ("#8e86a6", "#777b9e", "#a49ab5", "#686e92", "#767fa6", "#bfafc1")
    front = ("#8f829f", "#757491", "#aa99b0", "#666985", "#767797", "#c2acbb")
    if watchtower:
        castle_facade(draw, rng, 552, 268, 32, 334, stone, ((12, 18), (12, 40)), roof=30)
        castle_facade(draw, rng, 506, 304, 61, 345, front, ((18, 16), (39, 16)))
    else:
        for x, top, width, base, roof in (
            (201, 217, 47, 292, 31), (283, 175, 41, 262, 43), (340, 187, 51, 257, 26),
            (398, 144, 45, 244, 45), (613, 158, 44, 253, 46), (679, 169, 40, 262, 34),
            (752, 208, 53, 273, 38), (816, 222, 31, 291, 25),
        ):
            castle_facade(draw, rng, x, top, width, base, distant, ((width * 0.43, 17), (width * 0.43, 41)), roof)

        castle_facade(draw, rng, 358, 184, 294, 277, stone, tuple((wx, 44) for wx in range(23, 286, 32)))
        castle_facade(draw, rng, 445, 137, 143, 247, stone, ((23, 44), (120, 45), (28, 67), (118, 64)))
        castle_facade(draw, rng, 482, 111, 63, 221, stone, ((19, 22), (42, 22), (31, 50)), roof=59)
        castle_facade(draw, rng, 545, 145, 39, 223, front, ((17, 16), (17, 40)), roof=30)
        castle_facade(draw, rng, 424, 155, 35, 238, front, ((15, 27), (15, 49)), roof=35)

        for x, top, width in ((159, 248, 128), (284, 222, 152), (419, 208, 187),
                              (604, 221, 142), (741, 246, 130)):
            windows = tuple((wx, 19) for wx in range(21, width - 8, 29))
            castle_facade(draw, rng, x, top, width, 308, front, windows, gate=x == 419)
        for x, top, width, roof in ((167, 235, 38, 26), (270, 209, 38, 24), (362, 197, 33, 38),
                                    (423, 194, 38, 0), (568, 194, 39, 33), (710, 211, 37, 33),
                                    (823, 234, 37, 0)):
            castle_facade(draw, rng, x, top, width, 312, front, ((width * 0.42, 18), (width * 0.42, 42)), roof)

    return canvas.resize((BG_WIDTH, SIZE), Image.Resampling.BOX)


def backdrop_waterfall(draw, rng, source):
    """Cortinas de agua desiguales, vetas rotas y espuma al pie del risco."""
    # Las facetas del risco quedan detrás de las cintas de agua.
    for x, y, width, length in ((283, 205, 36, 128), (322, 188, 64, 170), (376, 195, 56, 150),
                                (468, 174, 64, 212), (511, 185, 78, 170), (584, 185, 55, 152),
                                (624, 209, 43, 124), (657, 235, 38, 106)):
        backdrop_polygon(draw, ((x, y), (x + width * 0.23, y + 32), (x + width * 0.18, y + length * 0.58),
                                (x + width * 0.44, y + length), (x - width * 0.23, y + length * 0.82),
                                (x - width * 0.29, y + length * 0.32)), "#797693")
        backdrop_polygon(draw, ((x, y), (x + width * 0.74, y + 21), (x + width * 0.5, y + length * 0.51),
                                (x + width * 0.57, y + length * 0.91), (x + width * 0.18, y + length * 0.58),
                                (x + width * 0.23, y + 32)), "#88839f")
        for t in rng.uniform(0.15, 0.7, 4):
            ledge = y + t * length
            start = x + width * rng.uniform(-0.18, 0.39)
            end = start + width * rng.uniform(0.17, 0.46)
            backdrop_polygon(draw, ((start, ledge), (end, ledge - 6), (end - 5, ledge + 1),
                                    (start + 4, ledge + 8)), rng.choice(("#8f89a3", "#787690", "#89819d")))

    water = ((405, 0, 39, 190), (448, 15, 17, 157), (469, 26, 9, 121))
    for x, offset, width, height in water:
        y = source + offset
        backdrop_polygon(draw, ((x - width * 0.8, y + 3), (x + width * 0.93, y + 3),
                                (x + width * 0.49, y + 42), (x + width * 0.43, y + height * 0.67),
                                (x + width * 0.73, y + height), (x - width * 0.88, y + height + 14),
                                (x - width * 0.62, y + height * 0.72), (x - width * 0.23, y + 57)), "#a0a8c7")
        backdrop_polygon(draw, ((x - width * 0.8, y + 3), (x + width * 0.74, y + 3),
                                (x + width * 0.49, y + 13), (x - width * 0.32, y + 14)), "#c1c6da")
        for _ in range(round(width * 0.6)):
            dx = rng.uniform(-width * 0.38, width * 0.39)
            start = rng.uniform(9, height * 0.85)
            end = min(height + 3, start + rng.uniform(12, 65))
            start_x = x + dx - 0.075 * start
            end_x = x + dx - 0.075 * end
            backdrop_polygon(draw, ((start_x, y + start), (start_x + rng.uniform(1, 5), y + start + 9),
                                    (end_x, y + end), (end_x - 1, y + end - 8)),
                             rng.choice(("#b4bcd2", "#c0c5d8", "#8f9dc1")))


def backdrop_woodland(draw, rng, area, count, maple=False):
    left, top, right, bottom = area
    xs = rng.uniform(left, right, count)
    bank = 0.16 + 0.10 * np.sin((xs - left) / 39) + 0.06 * np.cos((xs - left) / 83)
    ys = top + (bottom - top) * (bank + 0.77 * rng.beta(1.6, 2.3, count))
    trees = sorted(zip(ys, xs))
    crowns = (("#876981", "#9c738c", "#af879c") if maple else ("#656982", "#72748f", "#83809a"))
    for y, x in trees:
        height = rng.uniform(14, 44) * (0.64 + 0.6 * (y - top) / (bottom - top))
        width = height * (0.42 if maple else 0.26)
        tip = x + rng.uniform(-0.25, 0.25) * width
        backdrop_polygon(draw, ((x - 1, y + 3), (x - 1, y - height * 0.65),
                                (x + 1, y - height * 0.65), (x + 1.6, y + 4)), crowns[0])
        if maple:
            for _ in range(8):
                cx = tip + rng.uniform(-1, 1) * width
                cy = y - height * rng.uniform(0.46, 0.88)
                r = width * rng.uniform(0.32, 0.70)
                t = np.arange(7) * 2 * np.pi / 7
                radii = r * rng.uniform(0.75, 1.2, len(t))
                points = zip(cx + radii * np.cos(t), cy + radii * np.sin(t) * 0.73)
                backdrop_polygon(draw, points, rng.choice(crowns, p=(0.35, 0.48, 0.17)))
        else:
            for tier, spread in ((0.24, 0.62), (0.14, 0.81), (0.03, 1.0)):
                bough = y - height * tier
                top_y = bough - height * (0.76 if tier == 0.24 else 0.48)
                backdrop_polygon(draw, ((tip, top_y), (x - width * spread, bough - 2),
                                        (x, bough - 5), (x + width * spread, bough + 1)), crowns[0])
                backdrop_polygon(draw, ((tip, top_y), (x - width * spread, bough - 2),
                                        (x, bough - 5)), crowns[1 if tier < 0.24 else 2])


def far_backdrop(rng):
    """Compone un panorama cíclico antes de cortarlo en cuatro paneles RGBA."""
    broad = field(rng, 49, 14, width=BG_PERIOD)
    facets = field(rng, 169, 21, width=BG_PERIOD)
    grain = field(rng, 511, 141, width=BG_PERIOD)
    x = np.arange(BG_PERIOD) / BG_STRIDE
    y = np.arange(SIZE)[:, None]
    mountains = backdrop_profile((
        (0, 247), (.17, 213), (.31, 234), (.52, 201), (.61, 222), (.84, 213), (1, 242),
        (1.19, 203), (1.27, 213), (1.42, 228), (1.66, 194), (1.83, 229), (2, 239),
        (2.24, 211), (2.45, 225), (2.63, 184), (2.80, 226), (3, 242),
        (3.17, 214), (3.29, 171), (3.44, 204), (3.58, 168), (3.67, 185), (3.74, 174),
        (3.87, 213), (4, 247),
    ), 7 * broad[93] + 3 * facets[24])
    hills = backdrop_profile((
        (0, 305), (.17, 277), (.42, 263), (.66, 285), (.85, 250), (1.05, 265),
        (1.21, 290), (1.39, 257), (1.57, 280), (1.83, 249), (2.08, 282),
        (2.25, 252), (2.43, 268), (2.71, 249), (2.89, 278), (3.07, 268),
        (3.23, 245), (3.44, 284), (3.62, 232), (3.80, 264), (4, 305),
    ), 6 * broad[121] + 2 * facets[97], rounded=True)
    headland = backdrop_profile((
        (0, 346), (.15, 322), (.21, 280), (.26, 215), (.30, 185), (.38, 172),
        (.47, 162), (.54, 179), (.62, 174), (.67, 198), (.71, 237), (.80, 288), (1, 344),
        (1.18, 355), (1.34, 338), (1.54, 321), (1.66, 334), (1.77, 359), (2, 350),
        (2.13, 321), (2.26, 289), (2.42, 275), (2.55, 261), (2.67, 277), (2.79, 290),
        (2.89, 316), (3, 333), (3.15, 308), (3.33, 322), (3.51, 355),
        (3.66, 329), (3.81, 313), (4, 346),
    ), 4 * broad[161] + 3 * facets[173] + 2 * grain[123], rounded=True)

    pigment = 4.7 * broad + 2.1 * facets + 0.8 * grain
    canvas = backdrop_layer(mountains, "#a0accb", "#b0aec7", pigment * 0.62, 0)
    mist = np.exp(-((y - headland + 24 + 14 * broad) / 48) ** 2)
    canvas.alpha_composite(backdrop_layer(hills, "#8d94b7", "#a99eb9", pigment, 0.42 * mist))
    for panel in (1, 2):
        canvas.alpha_composite(backdrop_castle(rng, watchtower=panel == 1), (panel * BG_STRIDE, 0))

    cliff = ramp((x - .22) * 12) * ramp((.76 - x) * 13)
    clefts = ramp((-facets - 0.22) * 2.8) - ramp((facets - 0.26) * 3.0)
    terrain = pigment + 9 * clefts * cliff * ramp((y - headland) / 35)
    canvas.alpha_composite(backdrop_layer(headland, "#7d80a0", "#99819b", terrain, 0.12 * mist))

    for panel in (0, 1, 2):
        details = Image.new("RGBA", (BG_WIDTH * SUPERSAMPLE, SIZE * SUPERSAMPLE))
        draw = ImageDraw.Draw(details)
        if panel == 0:
            backdrop_waterfall(draw, rng, headland[405])
            backdrop_woodland(draw, rng, (164, 364, 875, 478), 146)
        elif panel == 1:
            backdrop_woodland(draw, rng, (146, 343, 890, 465), 196, maple=True)
        else:
            backdrop_woodland(draw, rng, (149, 335, 913, 456), 122)
        canvas.alpha_composite(details.resize((BG_WIDTH, SIZE), Image.Resampling.BOX), (panel * BG_STRIDE, 0))

    basin_mist = np.exp(-((y - 381 + 13 * broad + 12 * np.cos(x * np.pi / 2)) / 29) ** 2)
    fog = 0.36 * basin_mist * ramp((y - headland - 18) / 40) + 0.43 * ramp((y - 415) / 92)
    pixels = np.array(canvas)
    pixels[..., :3] = np.asarray(as_image(blend(pixels[..., :3], rgb("#b8a8c2"), fog)))
    # Conserva color bajo el alfa para el filtrado de textura en el motor.
    columns = np.arange(BG_PERIOD)
    edge_color = pixels[(pixels[..., 3] > 0).argmax(axis=0), columns, :3]
    pixels[..., :3] = np.where(pixels[..., 3:4] > 0, pixels[..., :3], edge_color)
    pixels = np.concatenate((pixels, pixels[:, :1]), axis=1)
    return {name: Image.fromarray(pixels[:, start:start + BG_WIDTH])
            for name, start in zip(BG_NAMES, range(0, BG_PERIOD, BG_STRIDE))}


def check_backdrop_seams(panels):
    print("\nContinuidad (diferencia media absoluta por canal, escala 0–255)")
    for left, right in zip(BG_NAMES, (*BG_NAMES[1:], BG_NAMES[0])):
        a = np.asarray(panels[left])[:, -1].astype(int)
        b = np.asarray(panels[right])[:, 0].astype(int)
        error = np.abs(a - b)
        y_a, y_b = np.argmax(a[:, 3] >= 128), np.argmax(b[:, 3] >= 128)
        print(f"{left} → {right}  RGB {error[:, :3].mean():.3f}  alfa {error[:, 3].mean():.3f}  "
              f"silueta y={y_a} / {y_b}  (Δ {abs(y_a - y_b)} px)")
        if y_a != y_b or error.mean() > 1:
            raise ValueError(f"Empalme visible entre {left} y {right}")


def contact_sheet(textures, backdrop, fire, path):
    """Muestra el panorama unido, la llama sobre cielo violeta y los mosaicos."""
    panel, label, gap = 284, 30, 18
    width = panel * 4 + gap * 5
    backdrop_width = (width - 2 * gap) // 4
    backdrop_height = backdrop_width // 2
    backdrop_row = label + backdrop_height + gap
    tiles = list(textures.items())
    rows = [tiles[start:start + 4] for start in range(0, len(tiles), 4)] + [list(fire.items())]
    preview = Image.new("RGB", (width, backdrop_row + (panel + label + gap) * len(rows) + gap), "#23202a")
    draw = ImageDraw.Draw(preview)
    font = ImageFont.load_default(size=16)
    sky = blend(rgb("#797ea9"), rgb("#ebbac2"), ramp(np.linspace(0, 1, backdrop_height)))
    sky = as_image(np.repeat(sky[:, None], backdrop_width, axis=1))
    for index, (name, texture) in enumerate(backdrop.items()):
        x = gap + index * backdrop_width
        draw.text((x + 1, gap + 2), name, fill="#f3e7db", font=font)
        thumbnail = texture.resize((backdrop_width, backdrop_height), Image.Resampling.LANCZOS)
        card = sky.copy()
        card.paste(thumbnail, (0, 0), thumbnail)
        preview.paste(card, (x, gap + label))

    yy, xx = np.indices((panel, panel))
    checker = (xx // 12 + yy // 12) % 2
    tile_background = as_image(blend(rgb("#393540"), rgb("#45404b"), checker))
    for row, items in enumerate(rows):
        left = (width - (panel + gap) * len(items) + gap) // 2
        y = backdrop_row + gap + row * (panel + label + gap)
        for col, (name, texture) in enumerate(items):
            x = left + col * (panel + gap)
            draw.text((x + 1, y + 2), name, fill="#f3e7db", font=font)
            if name == "flame.png":
                card = Image.new("RGB", (panel, panel), "#71618e")
                thumb_w = panel * texture.width // texture.height
                thumb = texture.resize((thumb_w, panel), Image.Resampling.LANCZOS)
                card.paste(thumb, ((panel - thumb_w) // 2, 0), thumb)
            else:
                card = tile_background.copy()
                tile_h = panel // 2
                tile_w = tile_h * texture.width // texture.height
                thumb = texture.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
                for dy in (0, tile_h):
                    for dx in (0, tile_w):
                        card.paste(thumb, ((panel - 2 * tile_w) // 2 + dx, dy),
                                   thumb if thumb.mode == "RGBA" else None)
            preview.paste(card, (x, y + label))
    path.parent.mkdir(parents=True, exist_ok=True)
    preview.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="directorio para los PNG")
    parser.add_argument("--preview", type=Path, default=Path(__file__).resolve().parent / "ref" / "castle_tex_preview.png",
                        help="ruta de la hoja de contacto")
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    generators = (wall_block, floor_stone, wood_plank, roof_slate, moss_trim, leaves_red, banner_red)
    *seeds, backdrop_seed, embers_seed = np.random.SeedSequence(SEED).spawn(len(generators) + 2)
    textures = {f"{generator.__name__}.png": generator(np.random.default_rng(seed))
                for generator, seed in zip(generators, seeds)}
    throne_generators = (throne_stone, throne_pavers, throne_gold, throne_runner, throne_velvet, throne_glass)
    throne_seeds = np.random.SeedSequence([SEED, 1]).spawn(len(throne_generators))
    textures.update({f"{generator.__name__}.png": generator(np.random.default_rng(seed))
                     for generator, seed in zip(throne_generators, throne_seeds)})
    backdrop = far_backdrop(np.random.default_rng(backdrop_seed))
    fire = {"flame.png": flame(), "embers.png": embers(np.random.default_rng(embers_seed))}
    print(f"{'Fichero':24} {'Tamaño':>10} {'Modo':>5} {'Bytes':>11}")
    for name, texture in {**textures, **backdrop, **fire}.items():
        path = output / name
        texture.save(path)
        print(f"{name:24} {texture.width:>4}×{texture.height:<5} {texture.mode:>5} {path.stat().st_size:>11}")

    preview_path = args.preview
    contact_sheet(textures, backdrop, fire, preview_path)
    with Image.open(preview_path) as preview:
        print(f"{preview_path.name:24} {preview.width:>4}×{preview.height:<5} "
              f"{preview.mode:>5} {preview_path.stat().st_size:>11}")
    alpha = fire["flame.png"].getchannel("A").histogram()
    total = sum(alpha)
    print(f"\nAlfa de flame.png  transparentes {alpha[0] / total:.2%}  "
          f"semitransparentes {sum(alpha[1:-1]) / total:.2%}  opacos {alpha[-1] / total:.2%}")
    check_backdrop_seams(backdrop)


if __name__ == "__main__":
    main()
