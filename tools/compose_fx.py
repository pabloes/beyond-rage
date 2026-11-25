"""Compone el sprite final: puño renderizado + aura + estela de energía + líneas de velocidad."""
import sys, math, random
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageEnhance

SRC, OUTDIR, PREVIEW = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 512, 256

def lerp(a, b, t): return a + (b - a) * t

def tint(alpha, color, strength=1.0):
    layer = Image.new('RGBA', alpha.size, color + (0,))
    layer.putalpha(alpha.point(lambda a: int(min(255, a * strength))))
    return layer

def build(variant, glow, trail_a, trail_b, fist_h, aura, seed, sparks):
    random.seed(seed)
    fist = Image.open(f'{SRC}/fist_{variant}.png').convert('RGBA')
    fist = fist.crop(fist.getbbox())
    s = fist_h / fist.height
    fist = fist.resize((int(fist.width * s), fist_h), Image.LANCZOS)
    if variant == 'cannon':
        # el cañonazo: tinte magenta sobre el puño, manteniendo detalle
        mag = Image.new('RGBA', fist.size, (255, 110, 240, 0))
        mag.putalpha(fist.getchannel('A').point(lambda a: int(a * 0.35)))
        fist = Image.alpha_composite(fist, mag)
    fist = ImageEnhance.Brightness(fist).enhance(1.15)

    fx = W - fist.width - 14
    fy = (H - fist.height) // 2
    wrist_x = fx + int(fist.width * 0.08)
    cy = H / 2

    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))

    # 1) estela: chorro de energía que sale de la muñeca hacia la izquierda
    trail = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(trail)
    steps = 70
    for i in range(steps):
        t = i / steps
        x = wrist_x - t * wrist_x
        r = fist_h * 0.42 * lerp(1.0, 0.1, t)
        a = int(190 * (1 - t) ** 1.5)
        c = tuple(int(lerp(trail_a[k], trail_b[k], t)) for k in range(3))
        d.ellipse((x - r * 1.4, cy - r, x + r * 1.4, cy + r), fill=c + (a,))
    trail = trail.filter(ImageFilter.GaussianBlur(7))
    img = Image.alpha_composite(img, trail)

    # 2) líneas de velocidad
    lines = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    for k in range(9):
        y = cy + (k - 4) * fist_h * 0.11 + random.uniform(-4, 4)
        x0 = wrist_x + random.uniform(-10, 20)
        ln = random.uniform(0.45, 0.95) * wrist_x
        for i in range(30):
            t = i / 30
            xa = x0 - t * ln; xb = x0 - (t + 1 / 30) * ln
            a = int(220 * (1 - t) ** 2)
            d.line([(xa, y), (xb, y)], fill=glow + (a,), width=2 if k % 3 else 3)
    lines = lines.filter(ImageFilter.GaussianBlur(0.9))
    img = Image.alpha_composite(img, lines)

    # 3) aura del puño (alfa difuminada y teñida) detrás del modelo
    alpha = Image.new('L', (W, H), 0)
    alpha.paste(fist.getchannel('A'), (fx, fy))
    img = Image.alpha_composite(img, tint(alpha.filter(ImageFilter.GaussianBlur(aura)), glow, 1.6))
    img = Image.alpha_composite(img, tint(alpha.filter(ImageFilter.GaussianBlur(5)), glow, 1.3))

    # 4) chispas
    sp = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sp)
    for _ in range(sparks):
        t = random.random() ** 0.8
        x = wrist_x - t * wrist_x * 0.95
        y = cy + random.gauss(0, fist_h * 0.28 * (0.4 + t))
        r = random.uniform(1, 3) * (1 - t * 0.5)
        col = random.choice([glow, trail_b, (255, 255, 255)])
        d.ellipse((x - r, y - r, x + r, y + r), fill=col + (int(255 * (1 - t)),))
    img = Image.alpha_composite(img, sp)

    # 5) el puño encima de todo
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    layer.paste(fist, (fx, fy), fist)
    img = Image.alpha_composite(img, layer)
    return img

CYAN = (80, 225, 255); VIOLET = (150, 80, 255); MAGENTA = (255, 80, 225); DEEP = (70, 40, 190)
pulse = build('pulse', CYAN, CYAN, DEEP, fist_h=150, aura=16, seed=3, sparks=40)
cannon = build('cannon', MAGENTA, MAGENTA, VIOLET, fist_h=190, aura=24, seed=4, sparks=70)

for name, im in [('pulse', pulse), ('cannon', cannon)]:
    im.save(f'{OUTDIR}/{name}_R.png')
    im.transpose(Image.FLIP_LEFT_RIGHT).save(f'{OUTDIR}/{name}_L.png')

prev = Image.new('RGBA', (W, H * 2), (25, 15, 45, 255))
prev.alpha_composite(pulse, (0, 0)); prev.alpha_composite(cannon, (0, H))
prev.save(PREVIEW)
print('compose ok')
