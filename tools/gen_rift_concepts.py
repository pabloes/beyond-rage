"""Concepts 2D del escenario final «rift»: todo negro, líneas rojas al estilo Wolx y árboles
negros sin hojas con ramas puntiagudas. Genera varias propuestas y una hoja de contacto.

python3 tools/gen_rift_concepts.py tools/ref/rift_concepts
"""
import sys
from math import cos, sin, radians, pi
from pathlib import Path
from random import Random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1600, 900
S = 2  # supersampling
RED = (255, 28, 52)
HOT = (255, 150, 140)


class Canvas:
    def __init__(self, horizon, glow=(52, 14, 22), top=(2, 1, 2)):
        """Near-black sky that warms to a dim red haze at the horizon, so black silhouettes still read."""
        self.img = Image.new("RGB", (W * S, H * S))
        d = ImageDraw.Draw(self.img)
        for y in range(horizon * S):
            t = (y / (horizon * S)) ** 2.2
            d.line([(0, y), (W * S, y)], tuple(int(a + (b - a) * t) for a, b in zip(top, glow)))

    def layer(self):
        return Layer()

    def add(self, layer, glow=14):
        """Composite a depth layer: its red glow first, then the black silhouettes, then sharp lines."""
        if glow:
            for radius, gain in ((glow * S, 1.0), (glow * S * 3, 0.7)):
                blur = layer.lines.filter(ImageFilter.GaussianBlur(radius))
                self.img = ImageChops.add(self.img, Image.eval(blur, lambda v: int(v * gain)))
        self.img.paste(layer.shape_color, mask=layer.mask)
        self.img = ImageChops.lighter(self.img, layer.lines)

    def save(self, path, title):
        out = self.img.resize((W, H), Image.LANCZOS)
        d = ImageDraw.Draw(out)
        d.text((28, H - 40), title, fill=(170, 40, 55), font=font(22))
        out.save(path)
        return out


class Layer:
    def __init__(self, color=(0, 0, 0)):
        self.mask = Image.new("L", (W * S, H * S))
        self.lines = Image.new("RGB", (W * S, H * S))
        self.shape_color = Image.new("RGB", (W * S, H * S), color)
        self.m = ImageDraw.Draw(self.mask)
        self.r = ImageDraw.Draw(self.lines)

    def tint(self, color):
        self.shape_color = Image.new("RGB", (W * S, H * S), color)
        return self

    def poly(self, pts):
        self.m.polygon([(x * S, y * S) for x, y in pts], fill=255)

    def line(self, pts, width=2, color=RED):
        self.r.line([(x * S, y * S) for x, y in pts], fill=color, width=max(1, int(width * S)), joint="curve")


def font(size):
    for name in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def limb(layer, x, y, angle, length, width, tip=0.0):
    """Tapered limb ending in a point (tip=0) or a stump of width*tip."""
    ex, ey = x + cos(radians(angle)) * length, y - sin(radians(angle)) * length
    nx, ny = -sin(radians(angle)), -cos(radians(angle))
    w0, w1 = width / 2, width * tip / 2
    layer.poly([(x + nx * w0, y + ny * w0), (ex + nx * w1, ey + ny * w1),
                (ex - nx * w1, ey - ny * w1), (x - nx * w0, y - ny * w0)])
    return ex, ey


def tree(layer, rng, x, y, height, width, depth=6, lean=0, veins=0.0, spread=38, thorns=True):
    """Leafless black tree: recursive pointed branches, thorns and optional red veins."""
    def grow(x, y, angle, length, width, level, vein):
        tip = 0 if level == 0 else 0.62
        ex, ey = limb(layer, x, y, angle, length, width, tip)
        if vein:
            layer.line([(x, y), (ex, ey)], max(1.2, width * 0.12))
        if thorns and level < depth - 1 and length > 18:
            for _ in range(rng.randint(0, 2)):
                t = rng.uniform(0.3, 0.8)
                tx, ty = x + (ex - x) * t, y + (ey - y) * t
                limb(layer, tx, ty, angle + rng.choice((-1, 1)) * rng.uniform(40, 70),
                     length * rng.uniform(0.12, 0.22), width * 0.35)
        if level == 0:
            return
        for _ in range(rng.choice((2, 2, 3))):
            a = angle + rng.uniform(-spread, spread) * (1.25 if level < 3 else 1)
            grow(ex, ey, a, length * rng.uniform(0.58, 0.8), width * 0.62, level - 1,
                 vein and rng.random() < 0.7)

    # The trunk is a few kinked segments so the silhouette reads twisted, not a stick.
    seg = height * 0.28 / 3
    angle = 90 + lean
    vein = rng.random() < veins
    for _ in range(3):
        nx, ny = limb(layer, x, y, angle, seg + 2, width, 0.85)
        if vein:
            layer.line([(x, y), (nx, ny)], max(1.5, width * 0.1))
        x, y, width = nx, ny, width * 0.85
        angle += rng.uniform(-12, 12)
    grow(x, y, angle, height * 0.3, width, depth, vein)


def crack(layer, rng, x, y, angle, length, width, branches=3, color=RED):
    """Jagged red fissure: random walk with forks."""
    pts = [(x, y)]
    for _ in range(int(length / 14)):
        angle += rng.uniform(-35, 35)
        x += cos(radians(angle)) * 14
        y -= sin(radians(angle)) * 14 * 0.35  # flattened: lies on the floor
        pts.append((x, y))
        if branches and rng.random() < 0.08:
            crack(layer, rng, x, y, angle + rng.choice((-50, 50)), length * 0.35, width * 0.6, branches - 1, color)
    layer.line(pts, width, color)


def ground(canvas, horizon, rng, cracks=8, line=True):
    floor = canvas.layer().tint((3, 3, 4))
    floor.poly([(0, horizon), (W, horizon), (W, H), (0, H)])
    if line:
        floor.line([(0, horizon), (W, horizon)], 1.4)
    for _ in range(cracks):
        crack(floor, rng, rng.uniform(0, W), rng.uniform(horizon + 30, H - 20),
              rng.choice((0, 180)) + rng.uniform(-20, 20), rng.uniform(150, 450), rng.uniform(1.2, 2.6))
    canvas.add(floor, 6)


def platforms(layer, rng, horizon, spans, veins=True):
    """Walkable horizontal branches, as the gameplay needs (heights echo BRANCHES in campaign.ts)."""
    for x0, x1, h in spans:
        y = horizon - h
        limb(layer, x0, y, 0, x1 - x0, 16, 0.8)
        limb(layer, x1 - 4, y, rng.uniform(-6, 18), 60, 12)  # spiky end
        limb(layer, x0 + 4, y, 180 + rng.uniform(-18, 6), 40, 12)
        limb(layer, (x0 + x1) / 2, y + 4, -90 + rng.uniform(-30, 30), h + 6, 12, 1.4)  # bough to the floor
        if veins:
            layer.line([(x0 - 20, y - 7), (x1 + 30, y - 8)], 1.6)


# ---------------------------------------------------------------- proposals

def scar_forest(out):
    """A · Bosque cicatriz: three depths of thorn trees, floor torn by red cracks."""
    rng = Random(11)
    c = Canvas(640)
    horizon = 640
    for depth, (tint, count, scale, veins) in enumerate((((24, 9, 13), 22, 0.55, 0.1),
                                                         ((11, 4, 6), 14, 0.8, 0.25),
                                                         ((0, 0, 0), 6, 1.2, 0.6))):
        layer = c.layer().tint(tint)
        for _ in range(count):
            tree(layer, rng, rng.uniform(-40, W + 40), horizon + 6 + depth * 12, rng.uniform(340, 520) * scale,
                 rng.uniform(16, 26) * scale, depth=5 + depth // 2, lean=rng.uniform(-10, 10), veins=veins)
        c.add(layer, 8 + depth * 4)
        if depth == 0:
            ground(c, horizon, rng, cracks=10)
    p = c.layer()
    platforms(p, rng, horizon, ((300, 460, 70), (500, 660, 150), (760, 920, 80), (980, 1150, 160)))
    c.add(p, 10)
    return c.save(out, "A · BOSQUE CICATRIZ")


def the_rift(out):
    """B · La grieta: a giant vertical tear in the void lights two framing trees from behind."""
    rng = Random(4)
    c = Canvas(660, (40, 8, 14))
    horizon = 660
    tear = c.layer()
    x, y, pts = W / 2, 30, []
    while y < horizon:
        pts.append((x, y))
        x += rng.uniform(-38, 38)
        y += rng.uniform(18, 40)
    pts.append((W / 2, horizon))
    tear.line(pts, 7, RED)
    tear.line(pts, 2.2, HOT)
    for i in range(2, len(pts) - 2, 3):
        crack(tear, rng, *pts[i], rng.choice((20, 160)), rng.uniform(80, 220), 1.6, 1)
    c.add(tear, 26)
    ground(c, horizon, rng, cracks=3)
    reflect = c.layer()
    reflect.line([(px + rng.uniform(-6, 6), 2 * horizon - py * 0.4 - horizon * 0.6 + 40) for px, py in pts[::2]], 3,
                 (120, 10, 25))
    c.add(reflect, 18)
    trees = c.layer()
    tree(trees, rng, 260, horizon + 40, 600, 46, depth=7, lean=8, veins=1)
    tree(trees, rng, 1350, horizon + 50, 640, 50, depth=7, lean=-10, veins=1)
    for _ in range(9):
        tree(trees, rng, rng.uniform(450, 1150), horizon + 4, rng.uniform(140, 260), 9, depth=5,
             lean=rng.uniform(-15, 15))
    c.add(trees, 10)
    return c.save(out, "B · LA GRIETA")


def circuit(out):
    """C · Circuito Wolx: angular red line work (45° turns) on floor, trunks and sky."""
    rng = Random(23)
    c = Canvas(610, (44, 10, 18))
    horizon = 610
    sky = c.layer()
    for _ in range(26):
        x, y = rng.uniform(0, W), rng.uniform(40, horizon - 80)
        pts = [(x, y)]
        for _ in range(rng.randint(3, 6)):
            a = rng.choice((0, 45, -45, 180, 135, -135))
            l = rng.uniform(30, 120)
            x, y = x + cos(radians(a)) * l, y - sin(radians(a)) * l
            pts.append((x, y))
        sky.line(pts, 1.1, (110, 12, 26))
    c.add(sky, 4)
    floor = c.layer().tint((2, 2, 3))
    floor.poly([(0, horizon), (W, horizon), (W, H), (0, H)])
    vx = W / 2
    for i in range(-14, 15):  # perspective grid
        floor.line([(vx + i * 30, horizon), (vx + i * 260, H)], 1.2, (150, 14, 34))
    for k in range(1, 9):
        y = horizon + (H - horizon) * (k / 9) ** 1.8
        floor.line([(0, y), (W, y)], 1.1, (150, 14, 34))
    floor.line([(0, horizon), (W, horizon)], 2.2)
    c.add(floor, 6)
    trees = c.layer()
    for i, x in enumerate(range(80, W, 190)):
        h = rng.uniform(420, 640)
        tree(trees, rng, x + rng.uniform(-40, 40), horizon + 30 + (i % 2) * 40, h, 28, depth=6, spread=30,
             lean=rng.uniform(-6, 6))
        # Angular «tribal» vein up the trunk, like Wolx's markings.
        y, xx = horizon + 30, x
        pts = [(xx, y)]
        while y > horizon - h * 0.4:
            y -= rng.uniform(25, 50)
            xx += rng.choice((-6, 6))
            pts.append((xx, y))
        trees.line(pts, 2)
    c.add(trees, 10)
    p = c.layer()
    platforms(p, rng, horizon, ((240, 420, 90), (560, 740, 170), (900, 1080, 100), (1180, 1360, 180)))
    c.add(p, 8)
    return c.save(out, "C · CIRCUITO WOLX")


def eclipse(out):
    """D · Eclipse: thin red ring over a mirror-black floor that reflects the thorn trees."""
    rng = Random(7)
    c = Canvas(560, (48, 12, 20))
    horizon = 560
    ring = c.layer()
    cx, cy, r = W * 0.62, 260, 170
    ring.m.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
    ring.r.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], outline=RED, width=5 * S)
    ring.r.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], 200, 320, fill=HOT, width=2 * S)
    c.add(ring, 30)
    trees = c.layer()
    for _ in range(11):
        tree(trees, rng, rng.uniform(-20, W + 20), horizon, rng.uniform(260, 520), rng.uniform(14, 28),
             depth=6, lean=rng.uniform(-12, 12), veins=0.35, spread=45)
    tree(trees, rng, 180, horizon, 700, 40, depth=7, lean=12, veins=1)
    trees.line([(0, horizon), (W, horizon)], 1.5)
    c.add(trees, 10)
    # Mirror floor: flip the upper half, darken it and lay it under the horizon.
    top = c.img.crop((0, 0, W * S, horizon * S)).transpose(Image.FLIP_TOP_BOTTOM)
    top = Image.eval(top, lambda v: int(v * 0.35)).filter(ImageFilter.GaussianBlur(3 * S))
    c.img.paste(top.crop((0, 0, W * S, (H - horizon) * S)), (0, horizon * S))
    ripples = c.layer()
    for _ in range(14):
        y = rng.uniform(horizon + 20, H - 10)
        x = rng.uniform(0, W)
        ripples.line([(x, y), (x + rng.uniform(60, 220), y)], 1, (90, 10, 20))
    c.add(ripples, 3)
    return c.save(out, "D · ECLIPSE")


def roots(out):
    """E · Raíces del abismo: colossal root arches as the playable branches, red veins pulsing inside."""
    rng = Random(91)
    c = Canvas(700)
    horizon = 700
    far = c.layer().tint((14, 6, 9))
    for _ in range(30):
        tree(far, rng, rng.uniform(0, W), horizon - 70, rng.uniform(160, 300), 8, depth=5, lean=rng.uniform(-8, 8))
    c.add(far, 4)
    ground(c, horizon, rng, cracks=6)
    arches = c.layer()
    for x0, x1, h in ((60, 520, 260), (430, 980, 340), (900, 1560, 290)):
        pts, steps = [], 40
        for i in range(steps + 1):
            t = i / steps
            pts.append((x0 + (x1 - x0) * t, horizon + 20 - sin(t * pi) * h))
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            arches.m.line([(ax * S, ay * S), (bx * S, by * S)], fill=255, width=int(34 * S))
        arches.line(pts, 2.4)
        for i in range(4, steps - 3, 4):  # thorns on the arch
            ax, ay = pts[i]
            limb(arches, ax, ay - 10, 90 + rng.uniform(-35, 35), rng.uniform(40, 90), 14)
    tree(arches, rng, 720, horizon + 20, 760, 48, depth=7, veins=1, spread=42)
    c.add(arches, 14)
    return c.save(out, "E · RAÍCES DEL ABISMO")


def main(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    shots = [f(folder / f"rift_{f.__name__}.png") for f in (scar_forest, the_rift, circuit, eclipse, roots)]
    sheet = Image.new("RGB", (W, H * 3 // 2 + 6))
    for i, img in enumerate(shots):
        thumb = img.resize((W // 2 - 3, H // 2 - 3))
        sheet.paste(thumb, ((i % 2) * (W // 2 + 3), (i // 2) * (H // 2 + 3)))
    sheet.save(folder / "rift_contact_sheet.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tools/ref/rift_concepts")
