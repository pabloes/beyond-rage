"""Rastrillo del portal del salón del trono. Run: python3 tools/gen_throne_gate.py

Python puro (sin Blender). Escribe throne_gate.gltf/.bin y tex/throne_gate.png.
Ejes del modelo: X grosor, Y arriba, Z ancho del vano; origen en la base, centrado.
"""

import json
from math import cos, pi, sin, sqrt
from pathlib import Path
from random import Random
import struct
import zlib

OUT = Path(__file__).resolve().parents[1] / "assets/Models/castle"

# Vano de throne_portal (tools/build_castle.py: pointed_arch(3.65, 7.12, 3.20, segments=10)).
ARCH_HALF, ARCH_SPRING, ARCH_RISE, ARCH_SEGMENTS = 3.65, 7.12, 3.20, 10
# El perfil superior es el del arco bajado LIFT: al subir LIFT (src/zoneGate.ts)
# la reja encaja en la ojiva sin atravesar la piedra.
LIFT = 4.4
CLEARANCE = 0.08
HALF_WIDTH = 3.55

BAR, CROSS_X, CROSS_Y, FRAME_X, FRAME = 0.10, 0.16, 0.14, 0.20, 0.16
BAR_STEP = 0.5
SPIKE = 0.30
CROSS_FIRST, CROSS_STEP = 0.44, 0.8
RIVET = 0.055

# Franjas de la textura (v0, v1): cada cara recorre una franja a lo ancho, así
# los bordes gastados de la franja caen en las aristas de la pieza.
IRON, RUSTY, WORN = (0.0, 0.5), (0.5, 0.75), (0.75, 1.0)
TEX = 256
UV_PER_METER = 0.5

rng = Random(45)
positions, normals, uvs, indices = [], [], [], []


def arch_profile():
    half = []
    for i in range(ARCH_SEGMENTS + 1):
        angle = pi / 3 * i / ARCH_SEGMENTS
        z = ARCH_HALF * (2 * cos(angle) - 1) if i < ARCH_SEGMENTS else 0
        half.append((z, ARCH_SPRING + ARCH_RISE * sin(angle) / sin(pi / 3)))
    return half[::-1]  # z creciente desde el vértice (z=0)


PROFILE = arch_profile()


def gate_top(z):
    """Altura del borde superior de la reja cerrada en z."""
    z = abs(z)
    for (z0, y0), (z1, y1) in zip(PROFILE, PROFILE[1:]):
        if z <= z1:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0) - LIFT - CLEARANCE
    raise ValueError("z fuera del vano")


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def length(a):
    return sqrt(dot(a, a))


def face(corners, center, strip):
    """Cara plana (3 o 4 vértices) orientada hacia fuera de `center`, con UV propias."""
    n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]))
    if dot(n, sub(corners[0], center)) < 0:
        corners = corners[::-1]
        n = tuple(-c for c in n)
    n = tuple(c / length(n) for c in n)
    v0, v1 = strip[0] + 1.5 / TEX, strip[1] - 1.5 / TEX
    u0 = rng.random()
    if len(corners) == 4 and length(sub(corners[1], corners[0])) < length(sub(corners[2], corners[1])):
        corners = corners[1:] + corners[:1]
    du = length(sub(corners[1], corners[0])) * UV_PER_METER
    if len(corners) == 4:
        face_uvs = [(u0, v0), (u0 + du, v0), (u0 + du, v1), (u0, v1)]
    else:
        face_uvs = [(u0, v0), (u0 + du, v0), (u0 + du / 2, v1)]
    base = len(positions)
    positions.extend(corners)
    normals.extend([n] * len(corners))
    uvs.extend(face_uvs)
    for i in range(1, len(corners) - 1):
        indices.extend((base, base + i, base + i + 1))


def hexa(c, strip, skip=()):
    """Hexaedro: c[0..3] una tapa y c[4..7] la opuesta, en el mismo orden."""
    center = tuple(sum(axis) / 8 for axis in zip(*c))
    quads = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for i, q in enumerate(quads):
        if i not in skip:
            face([c[j] for j in q], center, strip)


def box(lo, hi, strip, skip=()):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    hexa([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1),
          (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], strip, skip)


def spike(z, top, half):
    base = [(-half, top, z - half), (half, top, z - half), (half, top, z + half), (-half, top, z + half)]
    for a, b in zip(base, base[1:] + base[:1]):
        face([a, b, (0, 0, z)], (0, top, z), WORN)


def rivets(y, z, half_x):
    for side in (-1, 1):
        x0, x1 = sorted((side * (half_x - 0.01), side * (half_x + 0.03)))
        # la cara pegada a la pieza queda oculta
        box((x0, y - RIVET / 2, z - RIVET / 2), (x1, y + RIVET / 2, z + RIVET / 2), WORN,
            skip=(1,) if side < 0 else (0,))


def build():
    bars = [i * BAR_STEP for i in range(-6, 7)]
    stile_z = HALF_WIDTH - FRAME / 2

    # Marco: montantes y ojiva superior.
    for s in (-1, 1):
        z0, z1 = sorted((s * (HALF_WIDTH - FRAME), s * HALF_WIDTH))
        box((-FRAME_X / 2, 0, z0), (FRAME_X / 2, gate_top(HALF_WIDTH), z1), IRON)
    steps = 28
    x = FRAME_X / 2
    for i in range(steps):
        z0 = -HALF_WIDTH + 2 * HALF_WIDTH * i / steps
        z1 = -HALF_WIDTH + 2 * HALF_WIDTH * (i + 1) / steps
        t0, t1 = gate_top(z0), gate_top(z1)
        hexa([(-x, t0 - FRAME, z0), (-x, t0, z0), (-x, t1, z1), (-x, t1 - FRAME, z1),
              (x, t0 - FRAME, z0), (x, t0, z0), (x, t1, z1), (x, t1 - FRAME, z1)], IRON)
        if i % 3 == 1:
            rivets((t0 + t1) / 2 - FRAME / 2, (z0 + z1) / 2, x)

    # Barrotes con punta.
    for z in bars:
        box((-BAR / 2, SPIKE, z - BAR / 2), (BAR / 2, gate_top(z) - FRAME + 0.02, z + BAR / 2), IRON)
        spike(z, SPIKE, BAR / 2)

    # Travesaños: solo hasta donde la ojiva deja sitio; remaches en cada cruce.
    y = CROSS_FIRST
    while True:
        reach = [z for z in bars + [-stile_z, stile_z] if gate_top(z) - FRAME >= y + CROSS_Y]
        if len(reach) < 3:
            break
        half = max(reach) + (FRAME / 2 if max(reach) == stile_z else BAR)
        box((-CROSS_X / 2, y - CROSS_Y / 2, -half), (CROSS_X / 2, y + CROSS_Y / 2, half), RUSTY)
        for z in reach:
            rivets(y, z, x if abs(z) == stile_z else CROSS_X / 2)
        y += CROSS_STEP


def texture():
    """Hierro oscuro con óxido y bordes gastados; tesela en U. Devuelve filas RGB."""
    cells = 32
    grid = [[rng.random() for _ in range(cells)] for _ in range(cells)]

    def noise(x, y, scale):
        # scale potencia de 2 → periodo divisor de TEX en U
        x, y = x * scale / TEX * cells, y * scale / TEX * cells
        i, j = int(x), int(y)
        fx, fy = x - i, y - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        g = lambda a, b: grid[b % cells][a % cells]
        top = g(i, j) + (g(i + 1, j) - g(i, j)) * fx
        bottom = g(i, j + 1) + (g(i + 1, j + 1) - g(i, j + 1)) * fx
        return top + (bottom - top) * fy

    iron, rust, edge = (30, 30, 38), (112, 54, 24), (128, 126, 134)
    rust_bias = {IRON: 0.0, RUSTY: 0.1, WORN: -0.08}
    rows = []
    for y in range(TEX):
        v = y / TEX
        strip = next(s for s in (IRON, RUSTY, WORN) if v < s[1])
        across = (v - strip[0]) / (strip[1] - strip[0])
        border = min(across, 1 - across)
        row = bytearray()
        for x in range(TEX):
            rough = 0.6 * noise(x, y, 0.25) + 0.4 * noise(x + 96, y + 17, 1)
            blotch = 0.6 * noise(x + 64, y + 200, 0.25) + 0.4 * noise(x + 32, y + 90, 0.5)
            rust_k = min(1.0, max(0.0, (blotch + rust_bias[strip] - 0.6) * 5)) * (0.6 + 0.4 * rough)
            wear = max(0.0, 1 - border / 0.14) * (0.45 + 0.55 * noise(x + 8, y, 1))
            if strip is WORN:
                wear = max(wear, 0.35 + 0.3 * rough)
            shade = 0.72 + 0.56 * rough
            for c in range(3):
                base = iron[c] * shade
                base += (rust[c] * (0.7 + 0.5 * rough) - base) * rust_k
                base += (edge[c] - base) * wear * 0.75
                row.append(max(0, min(255, round(base))))
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\x00" + row for row in rows)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", TEX, TEX, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def export():
    blob = bytearray()
    views, accessors = [], []

    def accessor(rows, fmt, kind, component, target, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        start = len(blob)
        for row in rows:
            blob.extend(struct.pack(fmt, *row))
        views.append({"buffer": 0, "byteOffset": start, "byteLength": len(blob) - start, "target": target})
        acc = {"bufferView": len(views) - 1, "componentType": component, "count": len(rows), "type": kind}
        if bounds:
            # min/max deben coincidir con los float32 almacenados
            stored = [struct.unpack(fmt, struct.pack(fmt, *row)) for row in rows]
            acc["min"] = [min(axis) for axis in zip(*stored)]
            acc["max"] = [max(axis) for axis in zip(*stored)]
        accessors.append(acc)
        return len(accessors) - 1

    assert len(positions) < 65536
    attributes = {
        "POSITION": accessor(positions, "<3f", "VEC3", 5126, 34962, bounds=True),
        "NORMAL": accessor(normals, "<3f", "VEC3", 5126, 34962),
        "TEXCOORD_0": accessor(uvs, "<2f", "VEC2", 5126, 34962),
    }
    index = accessor([(i,) for i in indices], "<H", "SCALAR", 5123, 34963)
    doc = {
        "asset": {"version": "2.0", "generator": "tools/gen_throne_gate.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "throne_gate"}],
        "meshes": [{"name": "throne_gate",
                    "primitives": [{"attributes": attributes, "indices": index, "material": 0}]}],
        "materials": [{"name": "throne_gate_iron",
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                                "metallicFactor": 0.35, "roughnessFactor": 0.62}}],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}],
        "images": [{"mimeType": "image/png", "name": "throne_gate", "uri": "tex/throne_gate.png"}],
        "buffers": [{"byteLength": len(blob), "uri": "throne_gate.bin"}],
        "bufferViews": views,
        "accessors": accessors,
    }
    (OUT / "throne_gate.bin").write_bytes(blob)
    (OUT / "throne_gate.gltf").write_text(json.dumps(doc, indent=1) + "\n")
    lo, hi = accessors[0]["min"], accessors[0]["max"]
    print("throne_gate: %d vértices, %d triángulos, bin %d bytes" % (len(positions), len(indices) // 3, len(blob)))
    print("  caja (x, y, z): %s .. %s" % ([round(v, 3) for v in lo], [round(v, 3) for v in hi]))
    print("  alto en los montantes %.3f, en el vértice %.3f; subida LIFT=%.2f" %
          (gate_top(HALF_WIDTH), gate_top(0), LIFT))


if __name__ == "__main__":
    build()
    write_png(OUT / "tex/throne_gate.png", texture())
    export()
