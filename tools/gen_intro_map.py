"""Generate the stills and route for the Beyond Rage intro."""

import argparse
import json
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont


GRID = 4
WIDTH, HEIGHT = 480, 270
SIZE = WIDTH * GRID, HEIGHT * GRID
SEED = 711
NEAREST = Image.Resampling.NEAREST
STAGES = [
    ("STAGE 1 · THE DOCKS", (73, 164)),
    ("STAGE 2 · RED WOODS", (153, 111)),
    ("STAGE 3 · THE BRIDGE", (231, 158)),
    ("STAGE 4 · THE RAMPARTS", (313, 113)),
    ("STAGE 5 · THE CASTLE", (415, 85)),
]
ROUTE = [
    STAGES[0][1], (91, 157), (106, 146), (116, 127), (132, 116),
    STAGES[1][1], (171, 112), (188, 125), (196, 146), (209, 155),
    STAGES[2][1], (250, 158), (264, 147), (266, 131), (288, 114),
    STAGES[3][1], (333, 119), (350, 119), (363, 111), (379, 96),
    (397, 91), STAGES[4][1],
]
COAST = [
    (8, 151), (20, 139), (23, 125), (35, 118), (38, 105), (52, 92),
    (69, 87), (80, 74), (102, 72), (122, 81), (143, 77), (155, 58),
    (177, 51), (190, 37), (213, 40), (237, 25), (253, 27), (271, 39),
    (297, 43), (326, 32), (352, 26), (381, 31), (408, 19), (431, 22),
    (453, 36), (452, 50), (465, 64), (468, 85), (461, 93), (467, 111),
    (457, 129), (435, 141), (427, 154), (411, 160), (391, 180), (364, 185),
    (344, 203), (324, 201), (304, 213), (277, 213), (257, 229), (241, 224),
    (229, 222), (214, 226), (193, 215), (171, 221), (158, 213), (136, 218),
    (114, 208), (105, 192), (92, 187), (81, 175), (70, 168), (52, 163),
    (37, 172), (25, 170), (18, 161),
]
ISLETS = [
    [(85, 62), (91, 57), (95, 57), (99, 60), (95, 64), (89, 64)],
    [(103, 58), (107, 54), (111, 54), (112, 58), (108, 60)],
    [(31, 185), (36, 181), (40, 183), (40, 188), (35, 191), (30, 189)],
    [(44, 191), (47, 188), (50, 189), (50, 192), (45, 193)],
]


def font(size):
    for path in (
        "/System/Library/Fonts/Supplemental/Impact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def curve(points):
    """Sample a Catmull–Rom spline, retaining each of the control points."""
    result = []
    extended = [points[0], *points, points[-1]]
    for a, b, c, d in zip(extended, extended[1:], extended[2:], extended[3:]):
        steps = math.ceil(math.dist(b, c))
        for step in range(steps):
            t = step / steps
            result.append(tuple(
                q + 0.5 * ((r - p) * t + (2 * p - 5 * q + 4 * r - s) * t**2
                           + (3 * q - p - 3 * r + s) * t**3)
                for p, q, r, s in zip(a, b, c, d)
            ))
    return [*result, points[-1]]


def route_dots(road, spacing):
    distance = 0
    next_dot = 0
    for start, end in zip(road, road[1:]):
        length = math.dist(start, end)
        while next_dot < distance + length:
            amount = (next_dot - distance) / length
            yield tuple(round(a + (b - a) * amount) for a, b in zip(start, end))
            next_dot += spacing
        distance += length


def noise(rng, width, height):
    samples = Image.frombytes("L", (width, height), rng.randbytes(width * height))
    return np.asarray(samples.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)) / 255


def terrain(rng, road):
    yy, xx = np.mgrid[:HEIGHT, :WIDTH]
    broad = noise(rng, 15, 9)
    detail = noise(rng, 72, 43)
    grain = noise(rng, WIDTH, HEIGHT)
    ordered = np.tile(
        [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
        (math.ceil(HEIGHT / 4), math.ceil(WIDTH / 4)),
    )[:HEIGHT, :WIDTH] / 16 - 0.5
    texture = (grain - 0.5) * 5 + ordered * 3

    def patch(x, y, rx, ry):
        return np.exp(-((xx - x) / rx)**2 - ((yy - y) / ry)**2)

    land = Image.new("L", (WIDTH, HEIGHT))
    land_draw = ImageDraw.Draw(land)
    for shore in (COAST, *ISLETS):
        land_draw.polygon(shore, fill=255)
    inside = np.asarray(land) > 0
    sea = np.ones((HEIGHT, WIDTH, 3)) * (8, 11, 26)
    sea += (texture + (broad - 0.5) * 8)[..., None]
    sea += patch(145, 82, 130, 95)[..., None] * (6, 8, 14)
    sea += patch(424, 37, 110, 99)[..., None] * (7, 1, 10)
    for radius, strength in ((3, 6), (7, 3), (14, 2)):
        outer = np.asarray(land.filter(ImageFilter.MaxFilter(2 * radius + 1)))
        inner = np.asarray(land.filter(ImageFilter.MaxFilter(2 * radius - 1)))
        waterline = (outer > inner) & (broad + detail * 0.32 > 0.43)
        sea[waterline] += (strength / 2, strength, strength + 2)
    cliff = Image.new("L", land.size)
    cliff.paste(land, (0, 5))
    sea[(np.asarray(cliff) > 0) & ~inside] = (13, 12, 27)
    cliff.paste(land, (0, 2))
    sea[(np.asarray(cliff) > 0) & ~inside] = (23, 20, 38)

    dust = np.ones_like(sea) * (28, 22, 40)
    relief = broad * 0.70 + detail * 0.30
    bands = np.floor((relief + ordered * 0.024) * 7)
    dust += (bands * 2.8 + texture)[..., None]
    dust += patch(144, 133, 100, 57)[..., None] * (11, 4, 0)
    dust += patch(282, 154, 96, 60)[..., None] * (5, 8, 13)
    dust += patch(164, 100, 53, 35)[..., None] * (10, 1, 2)
    dust += patch(415, 83, 64, 55)[..., None] * (30, 1, 19)
    dust += patch(401, 111, 32, 23)[..., None] * (0, 8, 12)
    rim = inside & (np.asarray(land.filter(ImageFilter.MinFilter(3))) == 0)
    dust[rim] += (9, 6, 10)
    pixels = np.where(inside[..., None], dust, sea)
    art = Image.fromarray(pixels.clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(art)

    for _ in range(1150):
        x, y = rng.randrange(5, WIDTH - 8), rng.randrange(12, 237)
        if not inside[y, x]:
            if y < 220 and rng.random() < 0.48:
                width = rng.randrange(2, 9)
                if not inside[y, x + width]:
                    ink = tuple(c + rng.randrange(2, 6) for c in art.getpixel((x, y)))
                    draw.line((x, y, x + width, y), fill=ink)
                    if width > 5:
                        draw.point((x - 2, y + 1), fill=ink)
            continue
        if rng.random() < 0.69:
            length = rng.randrange(1, 5)
            if inside[y + 1, x + length]:
                ink = tuple(c + rng.randrange(-7, 10) for c in art.getpixel((x, y)))
                draw.line((x, y + 1, x + length, y), fill=ink)
                if length > 2:
                    draw.point((x + 1, y + 1), fill=ink)

    river = [(247, 49), (256, 67), (252, 83), (242, 98), (243, 109), (237, 121),
             (225, 135), (231, 158), (224, 178), (241, 192), (240, 210), (247, 233)]
    water = art.copy()
    stream = ImageDraw.Draw(water)
    river_line = [tuple(round(v) for v in point) for point in curve(river)]
    stream.line(river_line, fill="#201b32", width=15, joint="curve")
    stream.line([(x - 2, y) for x, y in river_line], fill="#484154", width=11)
    stream.line(river_line, fill="#151b32", width=11)
    stream.line([(x + 1, y) for x, y in river_line], fill="#263450", width=5)
    for x, y in river_line[::5]:
        inset = rng.randrange(-2, 3)
        stream.line((x + inset, y, x + inset + rng.randrange(1, 4), y), fill="#394660")
    art.paste(water, mask=land)
    draw = ImageDraw.Draw(art)

    mountains = [
        (170, 72, 24, 22), (190, 66, 29, 27), (226, 60, 34, 33),
        (253, 65, 22, 24), (286, 68, 31, 21), (325, 68, 37, 32),
        (353, 63, 25, 30), (382, 60, 23, 22), (207, 84, 29, 29),
        (232, 85, 21, 17), (271, 86, 24, 27), (301, 84, 32, 37),
        (340, 87, 28, 26), (364, 79, 25, 34), (129, 186, 20, 17),
        (155, 198, 23, 27), (179, 201, 29, 22), (287, 201, 20, 15),
        (309, 198, 31, 26), (365, 172, 28, 25), (385, 169, 22, 17),
    ]
    for x, y, width, height in mountains:
        peak(art, rng, x, y, width, height)

    road_pixels = [(round(x), round(y)) for x, y in road]
    trees = []
    for cx, cy, rx, ry, count, red in (
        (103, 102, 20, 13, 55, False), (140, 94, 24, 12, 50, True),
        (165, 126, 31, 14, 90, True), (185, 165, 26, 24, 110, False),
        (108, 176, 25, 15, 60, False), (224, 111, 15, 21, 65, False),
        (269, 103, 19, 17, 60, False), (293, 159, 19, 20, 100, False),
        (336, 149, 29, 19, 110, False), (403, 145, 20, 15, 55, False),
    ):
        for _ in range(count):
            x, y = round(rng.gauss(cx, rx * 0.56)), round(rng.gauss(cy, ry * 0.56))
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT and inside[y, x]):
                continue
            if any((x - mx)**2 + (y - my)**2 < 17**2 for _, (mx, my) in STAGES):
                continue
            if any((x - px)**2 + (y - py)**2 < 7**2 for px, py in road_pixels[::3]):
                continue
            if any(abs(x - px) < 9 and abs(y - py) < 3 for px, py in river_line[::3]):
                continue
            trees.append((y, x, rng.randrange(3, 10), red))
    for y, x, height, red in sorted(trees):
        fir(draw, x, y, height, red)

    vignette = ((xx - 240) / 282)**4 * 0.22 + ((yy - 125) / 157)**4 * 0.15
    foreground = np.clip((yy - 207) / 55, 0, 1)**1.25 * 0.77
    shade = np.clip(1 - vignette - foreground, 0.10, 1)[..., None]
    return Image.fromarray((np.asarray(art) * shade).astype(np.uint8))


def peak(art, rng, x, y, width, height):
    draw = ImageDraw.Draw(art)
    left, right = x - width // 2, x + width // 2
    top = y - height
    crest = x + rng.randrange(-6, 5)
    shoulder = x + rng.randrange(4, 9)
    shelf = top + round(height * rng.uniform(0.35, 0.52))
    light = rng.choice(((70, 64, 85), (64, 59, 84), (75, 64, 84), (63, 59, 87)))
    face = [(left, y - 1), (left + 3, shelf + 4), (crest - 4, shelf),
            (crest, top), (crest + 3, top + 2), (crest + 2, shelf - 2),
            (x + 1, shelf + 3), (x + 4, y - 4), (x - 5, y + 1)]
    draw.polygon([(left - 7, y + 1), (left - 2, y - 4), (right - 4, y - 6),
                  (right + 8, y + 3), (right - 3, y + 7), (x - 4, y + 5)],
                 fill="#242239")
    draw.polygon([(left - 3, y), *face[1:5], (shoulder, shelf - 1),
                  (shoulder + 1, shelf + 4), (right + 4, y - 2),
                  (right, y + 2), (x - 5, y + 4)],
                 fill="#302b44", outline="#262339")
    draw.polygon(face, fill=light)
    draw.line([face[1], face[2], face[3], face[4]], fill="#65556c")
    draw.line([(crest - 2, shelf + 1), (crest - 5, shelf + 6), (left + 1, y - 3)],
              fill="#51465f")
    draw.line([(crest + 5, shelf - 1), (shoulder, shelf + 3), (right - 1, y - 5)],
              fill="#3c3450")
    draw.line([(crest + 3, shelf + 5), (x + 5, y - 5), (right - 3, y)], fill="#27243a")
    draw.line([(left - 1, y), (x - 7, y - 1), (x - 5, y - 3)], fill="#393349")
    for _ in range(width):
        px, py = rng.randrange(left, right), rng.randrange(top, y)
        if art.getpixel((px, py)) == light:
            draw.point((px, py), fill="#564a63")


def fir(draw, x, y, height, red):
    shadow, mid, light = ("#36253c", "#4c2b42", "#60394f") if red else (
        "#222438", "#2d3048", "#42445a"
    )
    half = (height + 1) // 3
    tip, bough = y - height, y - height // 2
    draw.point((x, y + 1), fill="#211f33")
    draw.polygon([(x, tip), (x + half, bough), (x + half - 1, bough),
                  (x + half + 1, y - 1), (x + half, y), (x - half - 1, y),
                  (x - half + 1, bough), (x - half, bough)], fill=shadow)
    draw.polygon([(x, tip), (x, y - 2), (x - half, y - 1), (x - 1, bough),
                  (x - half, bough)], fill=mid)
    draw.line((x, tip, x - half, bough), fill=light)
    if height > 5:
        draw.point((x - half + 1, y - 2), fill=light)


def compass(draw):
    x, y = 55, 51
    for radius, ink in ((24, "#443548"), (20, "#3e334a")):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=ink)
    for i in range(16):
        angle = i * math.tau / 16
        p = tuple(round(v + 22 * f(angle)) for v, f in ((x, math.cos), (y, math.sin)))
        draw.point(p, fill="#a8806e" if i % 4 == 0 else "#584253")
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        draw.line((x + dx * 4, y + dy * 4, x + dx * 10, y + dy * 10), fill="#674c5d")
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        radius = 23 if dy == -1 else 15
        tip = x + dx * radius, y + dy * radius
        draw.polygon([(x, y), tip, (x + dy * 4, y - dx * 4)], fill="#997666")
        draw.polygon([(x, y), tip, (x - dy * 4, y + dx * 4)], fill="#593d50")
    draw.rectangle((x - 1, y - 1, x + 1, y + 1), fill="#b08a73")


def sprite(width=45, height=44):
    image = Image.new("RGBA", (width, height))
    return image, ImageDraw.Draw(image)


def dock():
    image, draw = sprite()
    draw.polygon([(4, 28), (12, 22), (34, 21), (43, 24), (39, 34),
                  (31, 34), (25, 42), (7, 42), (2, 37)], fill="#1d2137")
    for line in ((1, 33, 10, 33), (1, 39, 10, 39), (9, 41, 20, 41),
                 (21, 36, 30, 36), (26, 39, 33, 39), (34, 32, 41, 32)):
        draw.line(line, fill="#3a435a")
    draw.polygon([(17, 23), (35, 18), (42, 22), (37, 30), (28, 31), (22, 37),
                  (16, 35), (20, 28), (11, 29), (10, 26)], fill="#71565a", outline="#201c30")
    draw.line((11, 26, 32, 21, 41, 22), fill="#a07866")
    for x, y in ((16, 27), (20, 26), (25, 25), (29, 24), (35, 24), (23, 30), (21, 33)):
        draw.line((x, y, x - 2, y + 2), fill="#4f3947")
    for x, y in ((15, 26), (28, 30), (35, 27), (19, 34), (23, 34), (39, 23)):
        draw.rectangle((x, y - 2, x + 1, y + 3), fill="#30253a")
        draw.point((x, y - 2), fill="#ac7c64")
    draw.polygon([(1, 33), (10, 32), (17, 33), (14, 38), (5, 38)],
                 fill="#624b53", outline="#171827")
    draw.line((3, 34, 14, 34), fill="#ab856c")
    draw.line((9, 16, 9, 34), fill="#8f6960")
    draw.polygon([(8, 17), (8, 31), (2, 30), (4, 24)], fill="#95776f", outline="#453847")
    draw.line((7, 20, 7, 29), fill="#b19281")
    draw.polygon([(10, 21), (15, 31), (10, 31)], fill="#69586a")
    draw.polygon([(20, 13), (34, 13), (34, 22), (20, 26)], fill="#53404d", outline="#201a2a")
    draw.polygon([(18, 15), (25, 8), (35, 8), (39, 13), (30, 17), (24, 14), (19, 18)],
                 fill="#735263", outline="#251f31")
    draw.line((19, 15, 25, 9, 34, 9), fill="#a17a75")
    draw.line((25, 11, 32, 11, 35, 13), fill="#875e69")
    draw.rectangle((22, 19, 24, 22), fill="#b78157")
    draw.line((29, 17, 29, 23), fill="#30283a")
    draw.point((22, 19), fill="#d4a176")
    return image, (22, 21)


def red_tree():
    image, draw = sprite()
    draw.polygon([(4, 30), (10, 26), (34, 25), (41, 30), (37, 36), (19, 39),
                  (8, 36)], fill="#322639")
    draw.ellipse((11, 29, 34, 36), fill="#473041")
    draw.polygon([(15, 34), (20, 28), (21, 22), (14, 18), (13, 14), (22, 19),
                  (26, 14), (31, 13), (27, 21), (25, 26), (25, 31), (31, 34),
                  (25, 33), (22, 36), (21, 32)], fill="#65414b", outline="#281b30")
    draw.line((18, 33, 22, 29, 23, 22, 27, 18), fill="#a06c61")
    draw.line((24, 25, 24, 30, 26, 32), fill="#443043")
    draw.polygon([(5, 17), (8, 14), (7, 10), (13, 8), (15, 5), (20, 6),
                  (24, 3), (30, 5), (34, 5), (36, 9), (40, 12), (39, 17),
                  (36, 19), (35, 22), (29, 23), (25, 20), (20, 23), (16, 22),
                  (14, 24), (9, 23), (10, 20), (6, 21)], fill="#67364e", outline="#281c31")
    for points, ink in [
        ([(8, 14), (10, 10), (16, 10), (18, 12), (16, 15), (13, 14), (11, 17)], "#a35359"),
        ([(13, 9), (16, 6), (21, 7), (23, 5), (29, 6), (31, 9), (26, 10), (20, 9)], "#a56065"),
        ([(19, 10), (24, 11), (28, 9), (34, 9), (37, 13), (33, 15), (27, 14), (21, 16)], "#a4555f"),
        ([(9, 18), (13, 16), (18, 16), (20, 18), (16, 20), (12, 20)], "#8e4856"),
        ([(22, 17), (28, 15), (32, 16), (37, 14), (38, 17), (34, 20), (29, 20), (27, 18)], "#814357"),
    ]:
        draw.polygon(points, fill=ink)
    for x, y, width in ((10, 12, 3), (16, 7, 4), (24, 6, 4), (22, 12, 4), (30, 10, 4),
                        (14, 17, 3), (28, 16, 3), (35, 13, 2), (6, 23, 1), (32, 32, 2),
                        (11, 31, 2), (35, 26, 1), (31, 29, 1), (14, 34, 2)):
        draw.line((x, y, x + width - 1, y), fill="#be766a")
    return image, (22, 21)


def bridge():
    image, draw = sprite()
    draw.polygon([(3, 26), (12, 23), (36, 21), (43, 24), (41, 33), (29, 39),
                  (11, 39), (8, 34)], fill="#232339")
    draw.line((10, 33, 17, 33), fill="#43506b")
    draw.line((21, 36, 30, 36), fill="#43506b")
    draw.line((27, 38, 31, 38), fill="#394560")
    draw.polygon([(3, 21), (10, 15), (16, 13), (29, 13), (36, 16), (42, 21),
                  (40, 31), (32, 30), (28, 31), (17, 32), (5, 32)],
                 fill="#65586f", outline="#211e33")
    draw.polygon([(4, 23), (12, 18), (20, 17), (31, 17), (40, 22), (33, 25),
                  (27, 22), (17, 22), (6, 27)], fill="#a28a8a")
    draw.line((5, 23, 15, 18, 28, 18, 38, 22), fill="#c3a899")
    draw.line((4, 20, 10, 16, 16, 14, 30, 14, 37, 18), fill="#928294")
    draw.line((7, 24, 18, 20, 29, 20, 36, 23), fill="#816c80")
    draw.polygon([(13, 31), (15, 28), (19, 25), (25, 24), (29, 25), (33, 30),
                  (32, 32), (27, 31), (23, 32), (18, 32), (15, 34)], fill="#191d32")
    draw.line((12, 31, 15, 26, 19, 24, 25, 23, 30, 25, 33, 29), fill="#837287")
    for line in ((5, 28, 11, 27), (6, 30, 10, 30), (34, 26, 38, 25),
                 (35, 28, 40, 27), (18, 15, 18, 16), (25, 15, 25, 16)):
        draw.line(line, fill="#463b56")
    for x, y in ((4, 21), (13, 15), (31, 14), (40, 21)):
        draw.rectangle((x, y - 2, x + 2, y + 3), fill="#71637a", outline="#372d44")
        draw.line((x, y - 2, x + 2, y - 2), fill="#b29a96")
    return image, (22, 21)


def masonry(draw, bounds, face, shade, edge):
    x0, y0, x1, y1 = bounds
    draw.rectangle(bounds, fill=face)
    draw.line((x0, y1, x0, y0, x1, y0), fill=edge)
    for row, y in enumerate(range(y0 + 4, y1, 4)):
        for x in range(x0 + 2 + row % 2 * 2, x1 - 1, 6):
            draw.line((x, y, min(x + 3, x1 - 1), y), fill=shade)
            draw.point((x, y + 1), fill=shade)


def wall():
    image, draw = sprite()
    draw.ellipse((1, 25, 44, 36), fill="#242138")
    for x0, x1, y in ((2, 15, 20), (30, 42, 19)):
        masonry(draw, (x0, y, x1, y + 10), "#635467", "#4d3e56", "#a28a8a")
        for x in range(x0, x1 - 1, 4):
            draw.rectangle((x, y - 2, x + 2, y), fill="#8d7886")
        draw.line((x0, y + 10, x1, y + 10), fill="#332d44")
    draw.rectangle((10, 14, 35, 31), fill="#332940")
    masonry(draw, (14, 14, 31, 32), "#736076", "#574760", "#9d8591")
    draw.polygon([(17, 31), (17, 24), (19, 20), (22, 18), (25, 20), (28, 24),
                  (28, 31)], fill="#2c2438", outline="#a28b90")
    draw.line((20, 24, 20, 31), fill="#594051")
    draw.line((23, 21, 23, 31), fill="#634551")
    draw.line((26, 24, 26, 31), fill="#594051")
    draw.line((16, 33, 28, 33), fill="#9b8287")
    for x in (10, 29):
        masonry(draw, (x, 12, x + 5, 31), "#715f75", "#52435a", "#a38a8d")
        draw.rectangle((x - 1, 10, x + 6, 13), fill="#857384", outline="#372c44")
        for crenel in (x - 1, x + 2, x + 5):
            draw.rectangle((crenel, 8, crenel + 1, 10), fill="#9b8390")
        draw.rectangle((x + 2, 16, x + 3, 24), fill="#7c475a")
        draw.point((x + 2, 16), fill="#b17873")
        draw.point((x + 2, 26), fill="#ce936a")
    return image, (22, 21)


def aura(size, center, spread, color, strength):
    yy, xx = np.mgrid[:size[1], :size[0]]
    cx, cy = center
    rx, ry = spread
    alpha = strength * np.exp(-2 * (((xx - cx) / rx)**2 + ((yy - cy) / ry)**2))
    alpha[alpha < 2] = 0
    glow = Image.new("RGBA", size, color)
    glow.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return glow


def castle():
    image, draw = sprite(77, 73)
    image.alpha_composite(aura(image.size, (41, 39), (37, 30), "#d23199", 110))
    image.alpha_composite(aura(image.size, (40, 60), (32, 13), "#28bacc", 85))
    draw.polygon([(6, 55), (17, 48), (59, 47), (68, 53), (72, 59), (60, 67),
                  (48, 67), (37, 71), (25, 66), (12, 66)], fill="#1d1733", outline="#100e23")
    draw.polygon([(8, 55), (22, 50), (54, 49), (66, 54), (70, 59), (59, 62),
                  (48, 61), (37, 66), (25, 61), (14, 63)], fill="#433152")
    draw.line((12, 59, 21, 54, 29, 56), fill="#7d4a76")
    draw.line((55, 58, 62, 54, 68, 58), fill="#975486")
    draw.line((17, 63, 28, 59, 36, 64, 45, 60), fill="#456e87")
    draw.line((46, 64, 49, 62, 60, 63, 68, 60), fill="#70547e")
    draw.polygon([(17, 43), (31, 25), (51, 24), (61, 40), (61, 54),
                  (49, 57), (36, 61), (17, 56)], fill="#2a203e", outline="#171329")
    masonry(draw, (22, 35, 54, 55), "#52446b", "#3a2d53", "#76609a")
    draw.polygon([(48, 31), (60, 34), (60, 53), (54, 55), (54, 35)], fill="#322743")
    for x, y, w, base in ((12, 29, 12, 57), (22, 19, 12, 50), (34, 17, 12, 57),
                          (46, 23, 11, 51), (55, 32, 12, 56)):
        face = "#49416b" if x <= 34 else "#483559"
        masonry(draw, (x, y, x + w - 3, base), face, "#312844", "#8272a1")
        draw.polygon([(x + w - 2, y), (x + w, y + 2), (x + w, base - 3),
                      (x + w - 2, base)], fill="#291e3c")
        draw.line((x + 1, y + 4, x + w - 3, y + 4), fill="#68537f")
        draw.polygon([(x - 2, y), (x + 1, y - 5), (x + 4, y - 12), (x + 5, y - 17),
                      (x + 7, y - 9), (x + w + 2, y + 1), (x + 7, y + 2)],
                     fill="#291b37", outline="#140f24")
        draw.line((x - 1, y, x + 4, y - 11, x + 5, y - 16), fill="#b061a2")
        draw.line((x + 5, y - 12, x + 7, y - 5, x + 5, y), fill="#6f3b70")
        draw.line((x, y + 1, x + w - 2, y + 2), fill="#966299")
        for wy in range(y + 8, base - 4, 8):
            wx = x + 4
            draw.polygon([(wx - 1, wy + 2), (wx, wy), (wx + 2, wy + 2),
                          (wx + 2, wy + 5), (wx - 1, wy + 5)], fill="#2e2046")
            draw.line((wx, wy + 1, wx, wy + 4), fill="#ff81c9" if x % 3 else "#ffae99")
            draw.point((wx + 1, wy + 4), fill="#a94491")

    draw.polygon([(28, 57), (28, 44), (32, 40), (40, 37), (47, 41), (50, 45),
                  (50, 57), (39, 62)], fill="#514a72", outline="#251d3b")
    draw.line((28, 44, 32, 40, 40, 37, 47, 41), fill="#ad8ebc")
    draw.polygon([(33, 57), (33, 49), (35, 45), (40, 42), (44, 45), (46, 49),
                  (46, 57), (39, 60)], fill="#171a34", outline="#7e8db2")
    draw.line((34, 56, 34, 49, 36, 46, 40, 43, 43, 46, 45, 49, 45, 56), fill="#5ce0e3")
    draw.line((37, 55, 37, 49, 40, 47), fill="#375d79")
    draw.line((32, 58, 39, 61, 46, 58), fill="#538da7")
    draw.line((31, 60, 39, 63, 47, 60), fill="#6eb0bc")
    draw.line((30, 62, 39, 65, 47, 62), fill="#426d88")
    for x, y in ((4, 46), (9, 38), (15, 62), (26, 30), (31, 11), (47, 7),
                 (49, 34), (57, 13), (61, 39), (66, 32), (69, 50), (73, 54)):
        draw.point((x, y), fill="#d968ae")
    return image, (39, 43)


def make_map(road):
    rng = random.Random(SEED)
    art = terrain(rng, road)
    halo = art.convert("RGBA")
    halo.alpha_composite(aura(art.size, (415, 85), (63, 51), "#a03c82", 70))
    art = halo.convert("RGB")
    draw = ImageDraw.Draw(art)
    compass(draw)
    for points in (((14, 21), (14, 15), (102, 15)), ((378, 15), (465, 15), (465, 23))):
        draw.line(points, fill="#49364b")
    for x in (15, 103, 377, 464):
        draw.point((x, 14), fill="#755265")

    centerline = [(round(x), round(y)) for x, y in road]
    draw.line(centerline, fill="#2e2639", width=5, joint="curve")
    draw.line(centerline, fill="#514054", width=2)
    for index, (x, y) in enumerate(route_dots(road, 4.5)):
        hot = min(1, max(0, (x - 340) / 49))
        ink = tuple(round(a + (b - a) * hot) for a, b in zip((184, 136, 112), (248, 130, 212)))
        draw.line((x - 1, y + 1, x + 1, y + 1), fill="#302136")
        draw.line((x, y, x + 1, y), fill=ink)
        if index % 3 == 0:
            draw.point((x, y - 1), fill=ink)
    for x, y in ((104, 151), (112, 139), (181, 119), (188, 130), (254, 163),
                 (262, 154), (283, 115), (289, 109), (351, 124), (362, 115),
                 (381, 100), (391, 95)):
        draw.line((x, y, x, y + 3), fill="#674356")
        draw.point((x - 1, y + 1), fill="#8a534f")
        draw.point((x + 1, y), fill="#ac625b")
        draw.point((x, y), fill="#e69b66")

    for (_, (x, y)), landmark in zip(STAGES, (dock, red_tree, bridge, wall, castle)):
        image, (ox, oy) = landmark()
        art.paste(image, (x - ox, y - oy), image)

    # Labels use a finer pixel grid so the font holds up at video resolution.
    output = art.resize(SIZE, NEAREST)
    labels = Image.new("RGBA", (SIZE[0] // 2, SIZE[1] // 2))
    type_draw = ImageDraw.Draw(labels)
    for index, (label, (x, y)) in enumerate(STAGES, start=1):
        is_castle = index == len(STAGES)
        label_position = (x * 2, (y + (39 if is_castle else 30)) * 2)
        face = font(18 if is_castle else 16)
        type_draw.text((label_position[0], label_position[1] + 2), label, font=face,
                       anchor="mm", fill="#151020", stroke_width=3, stroke_fill="#151020")
        type_draw.text(label_position, label, font=face, anchor="mm",
                       fill="#ffd5e6" if is_castle else "#dfbaa2",
                       stroke_width=2, stroke_fill="#181424")
    labels = labels.resize(SIZE, NEAREST)
    output.paste(labels, mask=labels.getchannel("A"))
    return output


def hero_marker():
    hero = Image.new("RGBA", (48, 48))
    hero.alpha_composite(aura(hero.size, (17, 41), (15, 5), "#ed44b0", 171))
    hero.alpha_composite(aura(hero.size, (31, 41), (15, 5), "#3ae8ec", 194))
    hero.alpha_composite(aura(hero.size, (9, 25), (9, 10), "#1bdcea", 137))
    hero.alpha_composite(aura(hero.size, (38, 25), (9, 10), "#1bdcea", 137))
    draw = ImageDraw.Draw(hero)
    draw.ellipse((10, 37, 37, 42), fill="#111027")
    draw.line((10, 40, 16, 40), fill="#bd4b98")
    draw.line((32, 40, 38, 40), fill="#52c8c8")
    draw.line((19, 43, 27, 43), fill="#875ca7")
    draw.polygon([(15, 19), (20, 18), (28, 18), (33, 19), (35, 32), (32, 35),
                  (30, 40), (24, 40), (23, 36), (21, 40), (14, 40), (13, 34),
                  (11, 29)], fill="#24213e", outline="#100f24")
    draw.polygon([(16, 31), (22, 32), (21, 37), (19, 39), (15, 39), (15, 35)],
                 fill="#3b3c61")
    draw.polygon([(26, 32), (31, 31), (31, 36), (33, 38), (32, 39), (26, 39)],
                 fill="#343254")
    draw.line((15, 38, 20, 38), fill="#697299")
    draw.line((27, 38, 31, 38), fill="#5b608c")
    draw.polygon([(13, 18), (18, 17), (29, 17), (35, 19), (32, 26), (29, 32),
                  (19, 32), (16, 28)], fill="#3f3a61", outline="#19182d")
    draw.polygon([(16, 21), (21, 21), (24, 25), (27, 21), (32, 20), (29, 26),
                  (25, 28), (22, 28), (18, 26)], fill="#686994")
    draw.line((19, 29, 28, 29), fill="#29263f")
    draw.line((23, 30, 25, 30), fill="#ca64a8")
    for x in (9, 31):
        draw.polygon([(x, 20), (x + 2, 17), (x + 5, 17), (x + 8, 20),
                      (x + 6, 24), (x + 1, 24)], fill="#575485", outline="#25203b")
        draw.line((x + 1, 20, x + 3, 18, x + 5, 18), fill="#9675a7")
    draw.polygon([(16, 10), (18, 7), (22, 5), (27, 5), (31, 9), (32, 15),
                  (30, 20), (27, 23), (20, 23), (16, 20), (14, 16)], fill="#363552",
                 outline="#121022")
    draw.polygon([(16, 12), (18, 9), (22, 6), (26, 6), (30, 10), (30, 13),
                  (27, 12), (23, 12), (20, 14)], fill="#696d96")
    draw.line((18, 10, 22, 7, 25, 7), fill="#9c96b8")
    draw.polygon([(16, 14), (20, 13), (27, 13), (31, 15), (30, 17), (27, 19),
                  (20, 19), (16, 17)], fill="#141730")
    draw.line((18, 15, 21, 16), fill="#79e8ee")
    draw.line((26, 16, 29, 15), fill="#79e8ee")
    draw.point((18, 15), fill="#e7fff8")
    draw.point((29, 15), fill="#e7fff8")
    draw.line((21, 21, 27, 21), fill="#727694")

    for mirror in (False, True):
        def hand(points):
            return [(47 - x if mirror else x, y) for x, y in points]

        draw.polygon(hand([(6, 23), (8, 21), (12, 21), (13, 23), (16, 24), (16, 29),
                           (13, 33), (9, 34), (5, 31), (4, 26)]),
                     fill="#286d91", outline="#111a35")
        draw.polygon(hand([(5, 26), (7, 23), (10, 22), (12, 24), (14, 24), (15, 27),
                           (12, 30), (10, 32), (7, 31), (5, 29)]),
                     fill="#35c6d9")
        draw.polygon(hand([(5, 26), (8, 23), (10, 23), (10, 25), (12, 25), (13, 27),
                           (10, 29), (7, 29)]), fill="#8df7f4")
        draw.line(hand([(6, 27), (8, 25), (9, 25)]), fill="#e1fff9")
        draw.line(hand([(7, 30), (10, 30), (13, 27)]), fill="#56e9ed")
        draw.line(hand([(13, 32), (14, 30), (15, 30)]), fill="#a161a3")
        for spark in ((3, 23), (4, 32), (15, 22), (6, 35)):
            draw.point(hand([spark])[0], fill="#6ee8ed")
    return hero.resize((192, 192), NEAREST)


def node_ring():
    size = (128, 128)
    ring, draw = sprite(*size)
    for start, end in ((9, 82), (98, 171), (189, 262), (278, 351)):
        draw.arc((9, 36, 118, 91), start, end, fill="#328eab", width=4)
        draw.arc((10, 36, 117, 90), start, end, fill="#6ff7f2", width=2)
        draw.arc((16, 41, 111, 85), start + 4, end - 4, fill="#288caa", width=1)
    for x, y in ((5, 64), (122, 64), (64, 33), (64, 94)):
        draw.polygon([(x - 3, y), (x, y - 3), (x + 3, y), (x, y + 3)], fill="#87fff3")
        draw.point((x, y), fill="#ecffee")
    glow = Image.new("RGBA", size, "#19c7eb")
    glow.putalpha(ring.getchannel("A").filter(ImageFilter.GaussianBlur(4)).point(
        lambda alpha: min(alpha * 2, 255)
    ))
    glow.alpha_composite(ring)
    return glow.resize((256, 256), NEAREST)


def stamp():
    size = (192, 192)
    base = Image.new("L", size)
    draw = ImageDraw.Draw(base)
    draw.polygon([(38, 50), (47, 42), (61, 52), (156, 136), (150, 147),
                  (140, 145), (94, 104), (59, 73)], fill=150)
    draw.polygon([(145, 40), (155, 47), (148, 62), (109, 100), (77, 126),
                  (49, 151), (39, 145), (43, 134), (71, 108), (114, 69)], fill=160)
    draw.rounded_rectangle((8, 73, 183, 118), radius=4, fill=0, outline=255, width=5)
    draw.line((16, 80, 175, 80), fill=210)
    draw.line((16, 111, 175, 111), fill=210)
    draw.text((96, 95), "CLEARED", font=font(33), anchor="mm", fill=255)

    rng = random.Random(SEED + 1)
    wear = Image.new("L", size, 255)
    scratches = ImageDraw.Draw(wear)
    for _ in range(500):
        x, y = rng.randrange(8, 184), rng.randrange(35, 154)
        scratches.line((x, y, x + rng.randrange(1, 4), y), fill=rng.randrange(110, 200))
    alpha = ImageChops.darker(base, wear).rotate(13, resample=Image.Resampling.BICUBIC)
    image = Image.new("RGBA", size, "#e01018")
    image.putalpha(alpha)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(".intro-build/art"))
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)

    road = curve(ROUTE)
    make_map(road).save(out / "map_bg.png")
    nodes = [
        {"id": index, "label": label, "x": x * GRID, "y": y * GRID}
        for index, (label, (x, y)) in enumerate(STAGES, start=1)
    ]
    layout = {"size": list(SIZE), "nodes": nodes,
              "road": [[round(x * GRID), round(y * GRID)] for x, y in road]}
    (out / "nodes.json").write_text(json.dumps(layout, ensure_ascii=False) + "\n", encoding="utf-8")
    hero_marker().save(out / "hero_marker.png")
    node_ring().save(out / "node_ring.png")
    stamp().save(out / "stamp_cleared.png")


if __name__ == "__main__":
    main()
