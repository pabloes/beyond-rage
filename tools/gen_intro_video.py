#!/usr/bin/env python3
"""Intro de campana: mapa de fases + heroe que llega a la ultima -> "FASE FINAL".

Toma el arte estatico (tools/gen_intro_map.py) y monta la animacion frame a
frame con PIL, encodeando luego con ffmpeg a H.264.

    python3 tools/gen_intro_video.py            # arte .intro-build/art -> assets/video/intro_map.mp4
    python3 tools/gen_intro_video.py --no-encode # solo frames PNG

Arte esperado en --art:
    map_bg.png        RGB 1920x1080, mapa con 5 nodos
    nodes.json        {"size":[w,h],"nodes":[{"id","label","x","y"}...],"road":[[x,y],...]}
    hero_marker.png   RGBA, heroe
    node_ring.png     RGBA, halo del nodo activo
    stamp_cleared.png RGBA, sello "SUPERADA"
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/System/Library/Fonts/Supplemental/Futura.ttc",
    "/System/Library/Fonts/HelveticaNeue.ttc",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial Bold.ttf",
]


def font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


# ── curvas ────────────────────────────────────────────────────────────────
def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def smooth(a, b, t):
    """0 antes de a, 1 despues de b, suave en medio."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    u = clamp((t - a) / (b - a))
    return u * u * (3 - 2 * u)


def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * clamp(t))


def lerp(a, b, t):
    return a + (b - a) * t


# ── texto ─────────────────────────────────────────────────────────────────
def draw_text(img, xy, text, fnt, fill=(255, 255, 255), anchor="mm",
              outline=(0, 0, 0), ow=4, alpha=1.0, shadow=None):
    if alpha <= 0.01:
        return
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    if shadow:
        d.text((xy[0] + shadow[0], xy[1] + shadow[1]), text, font=fnt, anchor=anchor,
               fill=shadow[2])
    if outline and ow:
        d.text(xy, text, font=fnt, anchor=anchor, fill=fill,
               stroke_width=ow, stroke_fill=outline)
    else:
        d.text(xy, text, font=fnt, anchor=anchor, fill=fill)
    if alpha < 1.0:
        a = layer.getchannel("A").point(lambda v: int(v * alpha))
        layer.putalpha(a)
    img.alpha_composite(layer)


def paste_scaled(dst, sprite, cx, cy, height, alpha=1.0, anchor_bottom=False):
    """Pega `sprite` centrado en (cx, cy) con la altura pedida (px de salida)."""
    if height < 2 or alpha <= 0.01:
        return
    w = max(2, int(round(sprite.width * height / sprite.height)))
    h = int(round(height))
    s = sprite.resize((w, h), Image.LANCZOS)
    if alpha < 1.0:
        s.putalpha(s.getchannel("A").point(lambda v: int(v * alpha)))
    y = int(round(cy - h)) if anchor_bottom else int(round(cy - h / 2))
    dst.alpha_composite(s, (int(round(cx - w / 2)), y))


# ── overlays de arcade ────────────────────────────────────────────────────
def make_scanlines():
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(0, H, 3):
        d.line([(0, y), (W, y)], fill=(0, 0, 0, 26))
    return ov


def make_vignette():
    """Mascara multiplicativa (L) oscura en los bordes."""
    m = Image.new("L", (W // 4, H // 4), 0)
    d = ImageDraw.Draw(m)
    cx, cy = m.width / 2, m.height / 2
    rmax = math.hypot(cx, cy)
    for y in range(m.height):
        for x in range(m.width):
            r = math.hypot(x - cx, y - cy) / rmax
            v = 1.0 - 0.72 * max(0.0, r - 0.45) / 0.55
            m.putpixel((x, y), int(255 * clamp(v, 0.2, 1.0)))
    return m.resize((W, H), Image.BICUBIC)


# ── recorrido ─────────────────────────────────────────────────────────────
class Road:
    def __init__(self, pts):
        self.pts = [(float(p[0]), float(p[1])) for p in pts]
        self.cum = [0.0]
        for i in range(1, len(self.pts)):
            (x0, y0), (x1, y1) = self.pts[i - 1], self.pts[i]
            self.cum.append(self.cum[-1] + math.hypot(x1 - x0, y1 - y0))
        self.total = self.cum[-1] or 1.0

    def at(self, u):
        d = clamp(u) * self.total
        lo, hi = 0, len(self.cum) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= d:
                lo = mid
            else:
                hi = mid
        seg = self.cum[hi] - self.cum[lo] or 1.0
        f = (d - self.cum[lo]) / seg
        (x0, y0), (x1, y1) = self.pts[lo], self.pts[hi]
        return lerp(x0, x1, f), lerp(y0, y1, f)

    def u_of(self, x, y):
        best, bi = None, 0
        for i, (px, py) in enumerate(self.pts):
            dd = (px - x) ** 2 + (py - y) ** 2
            if best is None or dd < best:
                best, bi = dd, i
        return self.cum[bi] / self.total


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--art", default=os.path.join(here, ".intro-build/art"))
    ap.add_argument("--frames", default=os.path.join(here, ".intro-build/frames"))
    ap.add_argument("--out", default=os.path.join(here, "assets/video/intro_map.mp4"))
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=24)
    ap.add_argument("--audio", default=os.path.join(here, ".intro-build/audio/intro_map.mp3"),
                    help="pista de música; '' para vídeo mudo")
    ap.add_argument("--audio-offset", type=float, default=2.5,
                    help="segundo del tema en el que empieza el vídeo (el groove entra al arrancar el héroe)")
    ap.add_argument("--audio-fade-out", type=float, default=0.8)
    ap.add_argument("--no-encode", action="store_true")
    ap.add_argument("--encode-only", action="store_true",
                    help="reaprovecha los frames ya renderizados")
    args = ap.parse_args()

    art = args.art
    need = ["map_bg.png", "nodes.json", "hero_marker.png", "node_ring.png", "stamp_cleared.png"]
    missing = [n for n in need if not os.path.exists(os.path.join(art, n))]
    if missing:
        sys.exit("falta arte en %s: %s" % (art, ", ".join(missing)))

    bg = Image.open(os.path.join(art, "map_bg.png")).convert("RGB")
    SW, SH = bg.size
    with open(os.path.join(art, "nodes.json")) as f:
        layout = json.load(f)
    nodes = sorted(layout["nodes"], key=lambda n: n["id"])
    if len(nodes) < 2:
        sys.exit("nodes.json necesita al menos 2 nodos")
    hero_img = Image.open(os.path.join(art, "hero_marker.png")).convert("RGBA")
    ring_img = Image.open(os.path.join(art, "node_ring.png")).convert("RGBA")
    stamp_img = Image.open(os.path.join(art, "stamp_cleared.png")).convert("RGBA")

    road = Road(layout["road"])
    node_u = [road.u_of(n["x"], n["y"]) for n in nodes]
    node_u[0], node_u[-1] = min(node_u[0], 0.0), max(node_u[-1], 1.0)
    last = nodes[-1]

    # ── guion ──
    T_WIDE = 2.0                       # plano general del mapa + sellos
    LEG, PAUSE = 0.95, 0.28            # por tramo y parada en cada nodo
    legs = len(nodes) - 1
    T_TRAVEL = legs * (LEG + PAUSE)
    T_ZOOM = 1.3                       # zoom al castillo
    T_FINAL = 2.6                      # "FASE FINAL" + hold
    T_OUT = 0.7                        # fundido a negro
    DUR = T_WIDE + T_TRAVEL + T_ZOOM + T_FINAL + T_OUT
    t_travel0 = T_WIDE
    t_zoom0 = t_travel0 + T_TRAVEL
    t_final0 = t_zoom0 + T_ZOOM
    t_out0 = t_final0 + T_FINAL
    total_frames = int(round(DUR * args.fps))

    f_big = font(118)
    f_mid = font(52)
    f_small = font(30)
    f_tag = font(26)

    scan = make_scanlines()
    vig = make_vignette()

    if args.encode_only:
        have = len([n for n in os.listdir(args.frames) if n.endswith(".png")]) if os.path.isdir(args.frames) else 0
        if have != total_frames:
            sys.exit("--encode-only necesita %d frames en %s (hay %d)" % (total_frames, args.frames, have))
        print("reaprovechando %d frames" % have)
        encode(args, DUR)
        return

    if os.path.isdir(args.frames):
        shutil.rmtree(args.frames)
    os.makedirs(args.frames, exist_ok=True)

    # estado de camara (suavizado entre frames)
    cam_x, cam_y, cam_z = SW / 2, SH / 2, 1.0
    first = True

    for i in range(total_frames):
        t = i / args.fps

        # ── heroe sobre el camino ──
        if t < t_travel0:
            u, leg_idx, leg_f, at_node = node_u[0], 0, 0.0, True
        elif t < t_zoom0:
            tt = t - t_travel0
            leg_idx = min(legs - 1, int(tt // (LEG + PAUSE)))
            lt = tt - leg_idx * (LEG + PAUSE)
            if lt < PAUSE:
                u, leg_f, at_node = node_u[leg_idx], 0.0, True
            else:
                leg_f = clamp((lt - PAUSE) / LEG)
                u = lerp(node_u[leg_idx], node_u[leg_idx + 1], ease(leg_f))
                at_node = leg_f >= 1.0
        else:
            u, leg_idx, leg_f, at_node = node_u[-1], legs - 1, 1.0, True
        hx, hy = road.at(u)
        # al llegar, el héroe se planta en la puerta del castillo, no en el tejado
        if t >= t_zoom0:
            arrive = 1.0
        elif leg_idx == legs - 1:
            arrive = smooth(0.72, 1.0, leg_f)
        else:
            arrive = 0.0
        if arrive > 0:
            hx = lerp(hx, last["x"] - 95, arrive)
            hy = lerp(hy, last["y"] + 105, arrive)
        moving = t_travel0 <= t < t_zoom0 and 0.0 < leg_f < 1.0
        bob = -abs(math.sin(t * 9.0)) * 16 if moving else -abs(math.sin(t * 2.2)) * 4

        # nodos ya superados: 1..n-1 se sellan en el plano general, el resto
        # cuando el heroe los deja atras
        cleared = []
        for k in range(len(nodes) - 1):
            if k < len(nodes) - 1:
                ts = 0.55 + 0.28 * k if t < t_travel0 else 0.0
                if t >= ts:
                    cleared.append((k, smooth(ts, ts + 0.22, t)))

        # ── camara ──
        if t < t_travel0:
            z_t = lerp(1.0, 1.12, smooth(0.0, T_WIDE, t))
            tx, ty, tz = SW / 2, SH / 2, z_t
        elif t < t_zoom0:
            k = smooth(t_travel0, t_travel0 + 0.8, t)
            tz = lerp(1.12, 1.95, k)
            tx = lerp(SW / 2, hx, k)
            ty = lerp(SH / 2, hy - 0.06 * SH, k)
        else:
            k = smooth(t_zoom0, t_zoom0 + T_ZOOM, t)
            tz = lerp(1.95, 2.45, k)
            tx = lerp(hx, last["x"], k)
            ty = lerp(hy - 0.06 * SH, last["y"] - 0.04 * SH, k)
        if first:
            cam_x, cam_y, cam_z = tx, ty, tz
            first = False
        else:
            a = 1 - math.exp(-4.5 / args.fps)
            cam_x += (tx - cam_x) * a
            cam_y += (ty - cam_y) * a
            cam_z += (tz - cam_z) * a

        # shake en el impacto del titulo
        sh = 0.0
        if t_final0 <= t < t_final0 + 0.45:
            sh = (1 - (t - t_final0) / 0.45) * 16
        ox = math.sin(t * 71) * sh
        oy = math.cos(t * 59) * sh

        cw, ch = SW / cam_z, SH / cam_z
        cx = clamp(cam_x + ox, cw / 2, SW - cw / 2)
        cy = clamp(cam_y + oy, ch / 2, SH - ch / 2)
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        sx, sy = W / cw, H / ch

        frame = bg.resize((W, H), Image.LANCZOS, box=box).convert("RGBA")

        def to_out(px, py):
            return (px - box[0]) * sx, (py - box[1]) * sy

        # sellos "SUPERADA"
        for k, a in cleared:
            nx, ny = to_out(nodes[k]["x"], nodes[k]["y"])
            paste_scaled(frame, stamp_img, nx + 30 * sx, ny + 18 * sy, 104 * sy, alpha=a * 0.88)

        # halo del nodo activo
        if at_node:
            idx = leg_idx + 1 if (t >= t_zoom0 or leg_f >= 1.0) else leg_idx
            idx = min(idx, len(nodes) - 1)
            nx, ny = to_out(nodes[idx]["x"], nodes[idx]["y"])
            pulse = 0.55 + 0.45 * math.sin(t * 6.5)
            paste_scaled(frame, ring_img, nx, ny, 230 * sy * (0.92 + 0.08 * pulse),
                         alpha=0.35 + 0.4 * pulse)

        # heroe
        hox, hoy = to_out(hx, hy)
        paste_scaled(frame, hero_img, hox, hoy + 18 * sy + bob * sy, 185 * sy, anchor_bottom=True)

        # ── rotulos ──
        if t < t_travel0 + 0.3:
            a = smooth(0.25, 0.9, t) * (1 - smooth(t_travel0 - 0.2, t_travel0 + 0.3, t))
            draw_text(frame, (W / 2, 78), "CAMPAIGN · BEYOND RAGE", f_mid,
                      fill=(120, 240, 255), alpha=a, ow=5)
            draw_text(frame, (W / 2, 132), "FOUR STAGES DOWN. ONE LEFT.", f_small,
                      fill=(235, 235, 245), alpha=a, ow=4)

        if t_travel0 <= t < t_zoom0 and leg_f < 0.6:
            a = 0.95 * (1 - smooth(0.4, 0.6, leg_f))
            draw_text(frame, (W / 2, H - 62), "STAGE %d CLEARED" % (leg_idx + 1), f_mid,
                      fill=(255, 120, 120), alpha=a, ow=5)

        # pista de salto, arriba a la derecha y fuera del camino de los rotulos
        if t > 1.2 and t < t_out0:
            draw_text(frame, (W - 26, 30), "E · CLICK · SKIP", f_tag, anchor="rt",
                      fill=(225, 235, 255), alpha=0.5 * smooth(1.2, 1.8, t), ow=3)

        if t >= t_final0:
            # flash blanco del impacto
            fl = 1 - smooth(t_final0, t_final0 + 0.22, t)
            if fl > 0.01:
                frame.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(190 * fl))))
            k = smooth(t_final0, t_final0 + 0.3, t)
            scale = lerp(2.6, 1.0, k)
            band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(band).rectangle([0, H / 2 - 96, W, H / 2 + 76],
                                           fill=(6, 4, 14, int(150 * k)))
            frame.alpha_composite(band)
            big = font(max(12, int(118 * scale)))
            draw_text(frame, (W / 2, H / 2 - 20), "FINAL STAGE", big,
                      fill=(255, 60, 120), alpha=k, ow=max(4, int(7 * scale)),
                      shadow=(6, 6, (40, 240, 255, int(200 * k))))
            draw_text(frame, (W / 2, H / 2 + 54), "THE CASTLE · HALL OF THE END",
                      f_small, fill=(180, 245, 255),
                      alpha=smooth(t_final0 + 0.35, t_final0 + 0.8, t), ow=4)

        # ── post ──
        rgb = frame.convert("RGB")
        rgb = Image.composite(rgb, Image.new("RGB", (W, H), (0, 0, 0)), vig)
        rgb = Image.alpha_composite(rgb.convert("RGBA"), scan).convert("RGB")

        fade = min(smooth(0.0, 0.55, t), 1 - smooth(t_out0, DUR, t))
        if fade < 0.999:
            rgb = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), rgb, clamp(fade))

        rgb.save(os.path.join(args.frames, "f%04d.png" % i))
        if i % 30 == 0:
            print("frame %d/%d  t=%.2fs" % (i, total_frames, t), flush=True)

    print("%d frames, %.2fs @ %dfps -> %s" % (total_frames, DUR, args.fps, args.frames))

    if args.no_encode:
        return
    encode(args, DUR)


def encode(args, DUR):
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    audio = args.audio if args.audio and os.path.exists(args.audio) else None
    cmd = ["ffmpeg", "-y", "-framerate", str(args.fps),
           "-i", os.path.join(args.frames, "f%04d.png")]
    if audio:
        # el tema entra desplazado para que el groove caiga con el héroe,
        # y se funde igual que la imagen al principio y al final
        cmd += ["-ss", "%.3f" % args.audio_offset, "-t", "%.3f" % DUR, "-i", audio,
                "-map", "0:v", "-map", "1:a",
                "-af", "afade=in:st=0:d=0.4,afade=out:st=%.3f:d=%.3f"
                       % (max(0.0, DUR - args.audio_fade_out), args.audio_fade_out),
                "-c:a", "aac", "-b:a", "128k", "-shortest"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf),
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.0",
            "-movflags", "+faststart", args.out]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    size = os.path.getsize(args.out)
    print("video: %s  (%.2f MB, %.2fs, audio=%s)" % (args.out, size / 1e6, DUR, audio or "mudo"))
    print("INTRO_DURATION=%.2f" % DUR)


if __name__ == "__main__":
    main()
