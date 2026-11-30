"""Export the campaign's low-poly models. Pass a model name to export only that model."""

from argparse import ArgumentParser
from collections import defaultdict
import json
from math import cos, pi, sin, sqrt
from pathlib import Path
from random import Random
import struct


OUT = Path("assets/Models/campaign").resolve()
OUT.mkdir(parents=True, exist_ok=True)
WOLX_TEXTURES = Path("tools/ref/textures/wolx-interior-pro")
# Wolx interior/gate: black base colour so the stage's sky ambient cannot wash it out; all colour comes from the
# emissive "look" maps (lighting painted in). Label: (emissive map, emissive rgb, emissive strength, roughness).
WOLX_LOOK = {
    "Rift black": ("obsidian-look", (1, 1, 1), 1, 0.25),
    "Rib black": ("obsidian-look", (0.8, 0.8, 0.8), 1, 0.2),
    "Rib glow": ("rib-look", (1, 1, 1), 1, 0.2),
    "Wolx floor": ("floor-look", (1, 1, 1), 1, 0.16),
    "Fang white": ("bone-look", (1, 1, 1), 1, 0.35),
    "Valve membrane": ("membrane-look", (1, 1, 1), 1, 0.3),
    **{f"Wolx wall {i}": (f"wall-{i}", (1, 1, 1), 1, 1) for i in range(4)},
    **{f"Wolx reflection {i}": (f"reflect-{i}", (1, 1, 1), 2.5, 1) for i in range(4)},
    "Wolx neon": (None, (1, 0.004, 0.012), 2.4, 0.3),
    "Wolx night": (None, (0, 0, 0), 1, 1),
}
# Flat facets shaded per face (lit, mid, shade): key light from the upper left of the side camera, glTF space.
WOLX_KEY = (0.45, 0.65, -0.6)
FACET_TINTS = {
    "Rift black": ((1, 1, 1), (0.4, 0.28, 0.3), (0.12, 0.04, 0.05)),
    "Rib black": ((1, 1, 1), (0.6, 0.45, 0.47), (0.3, 0.1, 0.11)),
    "Valve membrane": ((1, 1, 1), (0.6, 0.45, 0.47), (0.25, 0.08, 0.09)),
    "Fang white": ((1, 0.96, 0.94), (0.82, 0.56, 0.56), (0.62, 0.12, 0.15)),
}
OTHERSIDE_TEXTURES = Path("tools/ref/textures/otherside")
OTHERSIDE_MATERIALS = {
    "Charred bark": ("angular-bark-base", "angular-bark-emissive", 0.55, 0.62),
    "Ember bark": ("angular-bark-base", "angular-bark-emissive", 0.15, 0.76),
    "Rift ground": ("angular-ground-base", "angular-ground-emissive", 0.08, 0.82),
    "Fissure field": ("angular-ground-base", "angular-ground-emissive", 0.5, 0.82),
    "Obsidian outcrop": ("angular-ground-base", "angular-ground-emissive", 0.35, 0.66),
    "Boundary rock": ("angular-ground-base", "angular-ground-emissive", 0.3, 0.45),
    "Eclipse": ("eclipse", "eclipse", 0.86, 1),
    **{f"Backdrop {i}": (f"eclipse-valley-{i}", f"eclipse-valley-{i}", 0.86, 1) for i in range(4)},
}
CLAMPED = {"Valve membrane", "Eclipse", *(f"{kind} {i}" for kind in ("Backdrop", "Wolx wall", "Wolx reflection")
                                           for i in range(4))}


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, k):
    return tuple(x * k for x in a)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def unit(a):
    return mul(a, 1 / sqrt(dot(a, a)))


def gltf(a):
    return (-a[0], a[1], a[2])


def material(name, color, emission=0, metallic=0.12, alpha=1, roughness=0.76):
    return (name, color, emission, metallic, alpha, roughness)


OBSIDIAN = material("Obsidian", (0.022, 0.014, 0.04), 0.22)
SHADOW = material("Night", (0.003, 0.002, 0.009), 1)
SLATE = material("Slate", (0.048, 0.032, 0.09), 0.3)
VIOLET = material("Ultraviolet", (0.49, 0.025, 1), 2.0)
PLUM = material("Plum", (0.22, 0.035, 0.43), 0.75)
PINK = material("Magenta", (1, 0.02, 0.46), 2)
BLUE = material("Blue", (0.016, 0.29, 1), 1.9)
CYAN = material("Cyan", (0.017, 0.82, 1), 2.3)
RED = material("Ruby", (0.94, 0.009, 0.045), 2.3)
AMBER = material("Amber", (1, 0.4, 0.035), 1.4)
GOLD = material("Gold", (0.83, 0.43, 0.08), 0.6, 0.55)
OLIVE = material("Viper scales", (0.04, 0.15, 0.09), 0.4)
LIME = material("Venom", (0.17, 1, 0.11), 1.7)
CLOTH = material("Silk", (0.31, 0.11, 0.54), 0.47)
WHITE = material("Moon silk", (0.53, 0.7, 0.81), 0.32)
SKIN = material("Warm skin", (0.53, 0.26, 0.19), 0.28)


objects = []
wings = []
# Per-vertex UVs for meshes that a position projection cannot map, keyed by id() of the mesh.
mesh_uvs = {}


def mesh(vertices, faces, mat, uvs=None):
    obj = (vertices, faces, mat)
    objects.append(obj)
    if uvs:
        mesh_uvs[id(obj)] = uvs
    return obj


def convex(vertices, faces, mat):
    center = tuple(sum(axis) / len(vertices) for axis in zip(*vertices))
    outward = []
    for face in faces:
        a, b, c = (vertices[i] for i in face)
        if dot(cross(sub(b, a), sub(c, a)), sub(a, center)) < 0:
            face = tuple(reversed(face))
        outward.append(face)
    return mesh(vertices, outward, mat)


def fan(face):
    return [(face[0], face[i], face[i + 1]) for i in range(1, len(face) - 1)]


def box(name, p, size, mat):
    vertices = [add(p, tuple(d * sign / 2 for d, sign in zip(size, signs)))
                for signs in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                              (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 4, 7, 3), (1, 2, 6, 5), (0, 1, 5, 4), (3, 2, 6, 7)]
    return convex(vertices, [tri for face in faces for tri in fan(face)], mat)


def gem(name, p, size, mat, detail=1):
    sides = 8 if detail == 2 else 5
    vertices = [add(p, (0, -size[1], 0))]
    for y in (-0.52, 0.52):
        vertices.extend(add(p, (size[0] * 0.85 * cos(i * 2 * pi / sides), y * size[1],
                                 size[2] * 0.85 * sin(i * 2 * pi / sides))) for i in range(sides))
    vertices.append(add(p, (0, size[1], 0)))
    faces = []
    for i in range(sides):
        left, right = i + 1, (i + 1) % sides + 1
        faces.extend(((0, left, right), (left, right, right + sides),
                      (left, right + sides, left + sides), (2 * sides + 1, left + sides, right + sides)))
    return convex(vertices, faces, mat)


def stem(name, start, end, base, tip, mat, sides=5):
    axis = unit(sub(end, start))
    u = unit(cross(axis, (0, 1, 0) if abs(axis[1]) < 0.9 else (0, 0, 1)))
    v = cross(axis, u)
    offsets = [add(mul(u, cos(i * 2 * pi / sides)), mul(v, sin(i * 2 * pi / sides))) for i in range(sides)]
    vertices = [add(start, mul(offset, base)) for offset in offsets]
    vertices.extend(add(end, mul(offset, tip)) for offset in offsets)
    faces = fan(tuple(range(sides))) + fan(tuple(range(sides, sides * 2)))
    for i in range(sides):
        j = (i + 1) % sides
        faces.extend(((i, j, j + sides), (i, j + sides, i + sides)))
    return convex(vertices, faces, mat)


def triangulate(points):
    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    indices = list(range(len(points)))
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
    if area < 0:
        indices.reverse()
    faces = []
    while len(indices) > 3:
        for i, b in enumerate(indices):
            a, c = indices[i - 1], indices[(i + 1) % len(indices)]
            if turn(points[a], points[b], points[c]) <= 0:
                continue
            if any(all(turn(points[u], points[v], points[k]) >= 0 for u, v in ((a, b), (b, c), (c, a)))
                   for k in indices if k not in (a, b, c)):
                continue
            faces.append((a, b, c))
            indices.pop(i)
            break
        else:
            raise ValueError(f"Cannot triangulate {points}")
    faces.append(tuple(indices))
    return faces


def silhouette(name, points, z, depth, mat):
    count = len(points)
    vertices = [(x, y, side) for side in (z - depth / 2, z + depth / 2) for x, y in points]
    cap = triangulate(points)
    faces = [(c, b, a) for a, b, c in cap]
    faces.extend((a + count, b + count, c + count) for a, b, c in cap)
    edges = defaultdict(int)
    for a, b, c in cap:
        for start, end in ((a, b), (b, c), (c, a)):
            edges[start, end] += 1
    for i, j in edges:
        if (j, i) not in edges:
            faces.extend(((i, j, j + count), (i, j + count, i + count)))
    return mesh(vertices, faces, mat)


BACKDROP_TOP, RIFT_BACKDROP_HEIGHT = 22.5, 24
BACKDROP_HEIGHT, BACKDROP_WIDTH = 11.625, 93 / 4
WALL_HEIGHT = BACKDROP_WIDTH * 9 / 16
ECLIPSE_CENTER = (46, 8, 29.19)
ECLIPSE_SIZE = 9.4


def wolx_uv(label, position):
    x, y, z = position
    if label.startswith(("Wolx wall", "Wolx reflection")):
        left = 1.5 + int(label[-1]) * BACKDROP_WIDTH
        v = -y if label.startswith("Wolx reflection") else WALL_HEIGHT - y
        return ((x - left) / BACKDROP_WIDTH, v / WALL_HEIGHT)
    if label == "Valve membrane":
        return ((z + 1.30) / 2.60, (4 - y) / 4)
    if label == "Wolx floor":
        return (x / 6, (z + y) / 6)
    if label == "Fang white":
        return ((x + 0.7 * z) / 2, (-y + 0.3 * z) / 2)
    # A shared projection keeps the capillaries continuous across adjacent facets.
    return ((x + 0.55 * z) / 6.5, (-y + 0.56 * z) / 6.5)



def otherside_uv(label, position):
    x, y, z = position
    if label == "Eclipse":
        cx, cy, _ = ECLIPSE_CENTER
        return (0.5 + (x - cx) / ECLIPSE_SIZE, 0.5 - (y - cy) / ECLIPSE_SIZE)
    if label.startswith("Backdrop"):
        left = 1.5 + int(label[-1]) * BACKDROP_WIDTH
        return ((x - left) / BACKDROP_WIDTH, (BACKDROP_TOP - y) / RIFT_BACKDROP_HEIGHT)
    if label in ("Rift ground", "Fissure field"):
        return (x / 4.5, z / 4.5)
    if label == "Obsidian outcrop":
        return (x / 4.5, (0.3 * z - y) / 4.5)
    if label == "Boundary rock":
        # Sheared in depth so the faces turned along the lane do not smear.
        return ((x + 0.55 * z) / 4.5, (0.3 * z - y) / 4.5)
    # Bark: front projection, vertical grain; the slab sides only show as thin edges.
    return ((x + 0.3 * z) / 2.6, -y / 2.6)


TEXTURE_SETS = {
    "interior": (WOLX_TEXTURES, WOLX_LOOK, wolx_uv),
    "gate": (WOLX_TEXTURES, WOLX_LOOK, wolx_uv),
    "dimension": (OTHERSIDE_TEXTURES, OTHERSIDE_MATERIALS, otherside_uv),
}


def export(name, build):
    objects.clear()
    wings.clear()
    mesh_uvs.clear()
    build()
    data = bytearray()
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [],
           "meshes": [], "materials": [], "bufferViews": [], "accessors": []}
    material_indices = {}
    texture_indices = {}
    directory, texture_maps, uv_for = TEXTURE_SETS.get(name, (None, {}, None))
    wolx = texture_maps is WOLX_LOOK
    key = unit(WOLX_KEY)

    def texture(filename, clamp):
        if filename not in texture_indices:
            path = directory / f"{filename}.png"
            if not path.exists():
                path = path.with_suffix(".jpg")
            payload = path.read_bytes()
            data.extend(b"\x00" * (-len(data) % 4))
            view = len(doc["bufferViews"])
            doc["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(payload)})
            data.extend(payload)
            data.extend(b"\x00" * (-len(data) % 4))
            images = doc.setdefault("images", [])
            textures = doc.setdefault("textures", [])
            doc.setdefault("samplers", [
                {"wrapS": 10497, "wrapT": 10497, "minFilter": 9987, "magFilter": 9729},
                {"wrapS": 33071, "wrapT": 33071, "minFilter": 9987, "magFilter": 9729},
            ])
            texture_indices[filename] = len(textures)
            textures.append({"sampler": int(clamp), "source": len(images)})
            mime = "image/png" if path.suffix == ".png" else "image/jpeg"
            images.append({"name": filename, "mimeType": mime, "bufferView": view})
        return {"index": texture_indices[filename]}

    def accessor(rows, kind, bounds=False, vertex=False):
        start = len(data)
        for row in rows:
            data.extend(struct.pack(f"<{len(row)}f", *row))
        view = {"buffer": 0, "byteOffset": start, "byteLength": len(data) - start}
        if vertex:
            view["target"] = 34962
        index = len(doc["accessors"])
        entry = {"bufferView": len(doc["bufferViews"]), "componentType": 5126, "count": len(rows), "type": kind}
        if bounds:
            entry["min"] = [min(col) for col in zip(*rows)]
            entry["max"] = [max(col) for col in zip(*rows)]
        doc["bufferViews"].append(view)
        doc["accessors"].append(entry)
        return index

    def node(label, geometry, pivot=(0, 0, 0)):
        geometry_by_material = defaultdict(lambda: ([], [], []))
        for piece in geometry:
            vertices, faces, mat = piece
            own_uvs = mesh_uvs.get(id(piece))
            for i, j, k in faces:
                a, b, c = (gltf(sub(vertices[index], pivot)) for index in (i, k, j))
                surface = cross(sub(b, a), sub(c, a))
                if dot(surface, surface) < 1e-16:
                    continue
                normal = unit(surface)
                target = mat
                if wolx and mat[0] in FACET_TINTS:
                    light = dot(normal, key)
                    target = (f"{mat[0]}|{0 if light > 0.55 else 1 if light > 0.1 else 2}", *mat[1:])
                positions, normals, uvs = geometry_by_material[target]
                positions.extend((a, b, c))
                normals.extend([normal] * 3)
                uvs.extend(own_uvs[index] if own_uvs else None for index in (i, k, j))
        primitives = []
        for mat, (positions, normals, own) in geometry_by_material.items():
            label_mat, color, emission, metallic, alpha, roughness = mat
            base_label = label_mat.split("|")[0]
            maps = texture_maps.get(base_label)
            if wolx and maps and mat not in material_indices:
                emissive, rgb, strength, roughness = maps
                if "|" in label_mat:
                    tint = FACET_TINTS[base_label][int(label_mat[-1])]
                    rgb = tuple(c * t for c, t in zip(rgb, tint))
                material_indices[mat] = len(doc["materials"])
                entry = {"name": label_mat, "emissiveFactor": list(rgb),
                         "pbrMetallicRoughness": {"baseColorFactor": [0, 0, 0, alpha], "metallicFactor": 0,
                                                  "roughnessFactor": roughness}}
                if alpha < 1:
                    entry["alphaMode"] = "BLEND"
                if emissive:
                    entry["emissiveTexture"] = texture(emissive, base_label in CLAMPED)
                if strength != 1:
                    entry["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": strength}}
                    doc["extensionsUsed"] = ["KHR_materials_emissive_strength"]
                doc["materials"].append(entry)
                maps = maps if emissive else None
            elif wolx and maps:
                maps = maps if maps[0] else None
            if mat not in material_indices:
                material_indices[mat] = len(doc["materials"])
                entry = {"name": label_mat,
                         "pbrMetallicRoughness": {"baseColorFactor": [*color, alpha], "metallicFactor": metallic,
                                                  "roughnessFactor": roughness},
                         "emissiveFactor": [min(1, c * emission) for c in color]}
                if alpha < 1 or label_mat == "Eclipse":
                    entry["alphaMode"] = "BLEND"
                if maps:
                    base, emissive, strength, roughness = maps
                    clamp = label_mat in CLAMPED
                    pbr = entry["pbrMetallicRoughness"]
                    pbr.update(baseColorFactor=[1, 1, 1, alpha], baseColorTexture=texture(base, clamp),
                               roughnessFactor=roughness)
                    entry["emissiveFactor"] = [strength] * 3
                    if emissive:
                        entry["emissiveTexture"] = texture(emissive, clamp)
                doc["materials"].append(entry)
            attributes = {"POSITION": accessor(positions, "VEC3", bounds=True, vertex=True),
                          "NORMAL": accessor(normals, "VEC3", vertex=True)}
            if maps:
                uvs = [uv or uv_for(base_label, gltf(position)) for uv, position in zip(own, positions)]
                attributes["TEXCOORD_0"] = accessor(uvs, "VEC2", vertex=True)
            primitives.append({"attributes": attributes, "material": material_indices[mat]})
        index = len(doc["nodes"])
        doc["nodes"].append({"name": label, "mesh": len(doc["meshes"]), "translation": gltf(pivot)})
        doc["meshes"].append({"primitives": primitives})
        doc["scenes"][0]["nodes"].append(index)
        return index

    node(name, objects)
    if wings:
        animation = {"name": "Flap", "samplers": [], "channels": []}
        timeline = accessor([(0,), (0.25,), (0.5,)], "SCALAR", bounds=True)
        for pieces, pivot, sign in wings:
            wing = node(f"Wing {sign:+}", pieces, pivot)
            quaternions = [(0, 0, sin(sign * tilt * pi / 360), cos(sign * tilt * pi / 360))
                           for tilt in (-17, 35, -17)]
            animation["channels"].append({"sampler": len(animation["samplers"]),
                                          "target": {"node": wing, "path": "rotation"}})
            animation["samplers"].append({"input": timeline, "output": accessor(quaternions, "VEC4")})
        doc["animations"] = [animation]

    doc["buffers"] = [{"byteLength": len(data)}]
    metadata = json.dumps(doc, separators=(",", ":")).encode()
    metadata += b" " * (-len(metadata) % 4)
    with (OUT / f"{name}.glb").open("wb") as output:
        output.write(struct.pack("<4sII", b"glTF", 2, 28 + len(metadata) + len(data)))
        output.write(struct.pack("<I4s", len(metadata), b"JSON"))
        output.write(metadata)
        output.write(struct.pack("<I4s", len(data), b"BIN\x00"))
        output.write(data)


def stage_base(floor_color, *, floor=OBSIDIAN, backdrop=SHADOW, joints=SLATE,
               guides=(20.55, 23.45, 26.6)):
    box("Stage", (48, -0.37, 22), (92, 0.74, 13), floor)
    box("Dark horizon", (48, 13, 29.4), (93, 29, 0.3), backdrop)
    for z in guides:
        box("Guide filament", (48, 0.016, z), (92, 0.026, 0.032), floor_color)
    if joints is not None:
        for x in range(4, 95, 3):
            box("Floor joint", (x, 0.004, 23.55), (0.026, 0.016, 6.1), joints)


THORN_PROFILES = (
    (
        ((0, 0, 0.075), (-0.04, 0.18, 0.041), (0.025, 0.40, 0.032),
         (-0.052, 0.63, 0.023), (0.012, 0.80, 0.012), (-0.016, 1, 0)),
        ((1, (0.16, 0.31), (0.31, 0.54), (0.30, 0.35), 0.027),
         (2, (-0.20, 0.51), (-0.36, 0.69), (-0.23, 0.74), 0.027),
         (3, (0.14, 0.70), (0.30, 0.87), (0.16, 0.91), 0.020),
         (4, (-0.12, 0.84), (-0.24, 0.96), (-0.14, 0.99), 0.012)),
    ),
    (
        ((0, 0, 0.09), (0.075, 0.19, 0.048), (0.031, 0.37, 0.035),
         (0.135, 0.58, 0.029), (0.105, 0.79, 0.014), (0.24, 1, 0)),
        ((1, (-0.12, 0.29), (-0.27, 0.43), (-0.14, 0.52), 0.031),
         (2, (0.24, 0.42), (0.39, 0.61), (0.38, 0.46), 0.025),
         (3, (-0.09, 0.63), (-0.33, 0.86), (-0.14, 0.92), 0.028),
         (4, (0.26, 0.82), (0.39, 0.98), (0.39, 0.85), 0.018)),
    ),
    (
        ((0, 0, 0.065), (-0.025, 0.20, 0.038), (0.028, 0.43, 0.029),
         (0.00, 0.65, 0.021), (0.085, 0.82, 0.012), (0.07, 1, 0)),
        ((1, (0.14, 0.28), (0.27, 0.45), (0.21, 0.49), 0.021),
         (2, (-0.13, 0.56), (-0.23, 0.83), (-0.29, 0.69), 0.027),
         (3, (0.14, 0.68), (0.25, 0.91), (0.30, 0.77), 0.019)),
    ),
)


def thorn_tree(x, height, width, lean, profile):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    def tapered_path(points):
        left, right = [], []
        for i, (px, py, radius) in enumerate(points):
            a, b = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
            nx, ny, _ = unit((b[1] - a[1], a[0] - b[0], 0))
            left.append((px + nx * radius, py + ny * radius))
            right.append((px - nx * radius, py - ny * radius))
        return Polygon([(x + (px * width + py * lean) * height, py * height)
                        for px, py in left + right[-2::-1]])

    trunk, branches = THORN_PROFILES[profile]
    # Extend the base below the floor to hide the lower ends of the neon edges.
    parts = [tapered_path(((0, -0.04, 0.085), *trunk))]
    for side in (-1, 1):
        parts.append(tapered_path(((0, 0.09, 0.035), (side * 0.09, 0.018, 0.026),
                                  (side * 0.16, -0.022, 0))))
    for root, elbow, tip, fork, radius in branches:
        parts.append(tapered_path(((*trunk[root][:2], radius), (*elbow, radius * 0.48), (*tip, 0))))
        parts.append(tapered_path(((*elbow, radius * 0.43), (*fork, 0))))
    return unary_union(parts).simplify(0.009)


def flat_triangles(shape):
    from shapely import constrained_delaunay_triangles

    for tri in constrained_delaunay_triangles(shape).geoms:
        if tri.area > 1e-7:
            a, b, c = list(tri.exterior.coords)[:3]
            yield (a, c, b) if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0 else (a, b, c)


def contour(shape, z, width, mat, fill=False):
    """Flat neon band hugging the silhouette on its camera side; fill=True draws the whole flat card."""
    band = shape.buffer(width, join_style=2, mitre_limit=2.5)
    band = band if fill else band.difference(shape)
    vertices, faces = [], []
    for a, b, c in flat_triangles(band):
        n = len(vertices)
        vertices.extend([(*a, z), (*b, z), (*c, z)])
        faces.append((n + 2, n + 1, n))
    mesh(vertices, faces, mat)


def extrude(shape, z, depth, mat):
    triangles = list(flat_triangles(shape))
    vertices, faces = [], []
    for a, b, c in triangles:
        n = len(vertices)
        vertices.extend([(*a, z - depth / 2), (*b, z - depth / 2), (*c, z - depth / 2),
                         (*a, z + depth / 2), (*b, z + depth / 2), (*c, z + depth / 2)])
        faces.extend(((n + 2, n + 1, n), (n + 3, n + 4, n + 5)))
    for index, boundary in enumerate((shape.exterior, *shape.interiors)):
        ring = list(boundary.coords)[:-1]
        if boundary.is_ccw == (index > 0):  # Exterior CCW, holes CW: sides face outward.
            ring.reverse()
        for a, b in zip(ring, ring[1:] + ring[:1]):
            n = len(vertices)
            vertices.extend([(*a, z - depth / 2), (*b, z - depth / 2), (*b, z + depth / 2), (*a, z + depth / 2)])
            faces.extend(((n, n + 1, n + 2), (n, n + 2, n + 3)))
    mesh(vertices, faces, mat)


# The hero stops at x=14 (enterRift in src/campaign.ts): nothing passes x=13.7, which leaves room for half the body.
BOUNDARY_REACH = 13.7
# Stacked (height, footprint) rings, footprints running from +X toward +Z. Nothing may cross x=0 (parcel edge).
BOUNDARY_BOULDER = (
    (-0.3, ((13.66, 21.5), (13.66, 23.0), (12.9, 24.5), (11.4, 24.7), (10.1, 23.4), (10.0, 21.4), (11.3, 20.1), (13.1, 20.4))),
    (1.3, ((13.66, 21.75), (13.66, 22.85), (13.05, 24.2), (11.5, 24.85), (10.35, 23.5), (9.75, 21.65), (11.6, 20.3), (12.8, 20.85))),
    (2.7, ((13.66, 21.4), (13.66, 23.05), (12.6, 24.3), (11.2, 24.4), (10.0, 23.2), (10.2, 21.3), (11.1, 20.55), (13.2, 20.65))),
    (3.9, ((13.66, 21.7), (13.62, 22.8), (12.7, 23.9), (11.45, 24.2), (10.45, 23.0), (10.3, 21.75), (11.5, 20.95), (12.75, 20.95))),
    (5.1, ((13.15, 21.8), (13.0, 22.8), (12.2, 23.45), (11.2, 23.6), (10.65, 22.85), (10.55, 21.9), (11.25, 21.25), (12.5, 21.3))),
)
BOUNDARY_SHARD = (
    (-0.3, ((11.0, 23.2), (10.7, 24.9), (9.2, 26.4), (7.4, 25.8), (6.3, 24.1), (7.0, 22.4), (8.7, 21.9), (10.3, 22.2))),
    (3.4, ((10.6, 23.3), (10.0, 24.7), (8.9, 25.9), (7.0, 25.4), (6.2, 24.1), (6.7, 22.9), (8.1, 22.0), (9.9, 22.6))),
    (6.2, ((9.2, 23.5), (8.8, 24.6), (7.8, 25.1), (6.7, 24.8), (6.1, 23.9), (6.5, 23.0), (7.7, 22.6), (8.6, 22.9))),
)
BOUNDARY_CLIFF = (
    (-0.3, ((5.9, 21.8), (6.2, 25.6), (4.6, 28.9), (2.0, 29.2), (0.02, 28.2), (0.02, 19.0), (1.8, 18.8), (3.9, 20.0))),
    (4.2, ((5.1, 22.3), (5.6, 25.3), (3.9, 28.5), (1.9, 28.9), (0.02, 27.8), (0.02, 19.2), (1.5, 19.5), (3.5, 20.4))),
    (8.4, ((3.6, 22.6), (4.1, 25.2), (2.8, 27.8), (1.4, 28.2), (0.02, 27.0), (0.02, 19.6), (1.0, 20.2), (2.4, 21.2))),
)
BOUNDARY_RUBBLE = (
    (-0.2, ((12.85, 19.7), (12.5, 20.4), (11.7, 20.5), (11.1, 19.9), (11.5, 19.1), (12.4, 19.05))),
    (0.45, ((12.55, 19.75), (12.25, 20.2), (11.75, 20.25), (11.4, 19.85), (11.8, 19.35), (12.3, 19.35))),
)


def crag(rings, apex, mat, seams=()):
    """Faceted rock closed by an apex. Seams are neon (mat, width, path) along edges, as (ring, point) pairs."""
    count = len(rings[0][1])
    vertices = [(x, y, z) for y, ring in rings for x, z in ring] + [apex]
    faces = []
    for base in range(0, count * (len(rings) - 1), count):
        for i in range(count):
            a, b = base + i, base + (i + 1) % count
            faces.extend(((a, b + count, b), (a, a + count, b + count)))
    top = count * (len(rings) - 1)
    faces.extend((top + i, top + count, top + (i + 1) % count) for i in range(count))
    mesh(vertices, faces, mat)
    for neon, width, path in seams:
        points = [vertices[ring * count + i] for ring, i in path]
        for a, b in zip(points, points[1:]):
            stem("Boundary seam", a, b, width, width, neon, 4)


def boundary_rock(neon, ember):
    """Dead end of the lane: a boulder against the hero's stop, backed by taller rock up to the parcel edge."""
    stone = material("Boundary rock", (1, 1, 1), metallic=0.12)
    peak = (11.8, 6.15, 22.3)
    crag(BOUNDARY_BOULDER, peak, stone, (
        (neon, 0.024, ((5, 0), (4, 7), (3, 6), (2, 6), (1, 5))),
        (ember, 0.022, ((2, 6), (2, 7), (1, 7), (0, 6))),
    ))
    # Lit edge facing the hero; its outer side stops at BOUNDARY_REACH.
    width = 0.03
    edge = [(min(ring[0][0] + 0.01, BOUNDARY_REACH - width), y, ring[0][1]) for y, ring in BOUNDARY_BOULDER] + [peak]
    for a, b in zip(edge, edge[1:]):
        stem("Boundary edge", a, b, width, width, neon, 4)
    crag(BOUNDARY_SHARD, (6.8, 8.7, 23.7), stone, ((ember, 0.028, ((0, 6), (1, 7), (2, 7), (3, 0))),))
    crag(BOUNDARY_CLIFF, (0.9, 11.6, 23.0), stone, ((ember, 0.03, ((0, 7), (1, 7), (2, 7), (3, 0))),))
    crag(BOUNDARY_RUBBLE, (11.95, 0.95, 19.8), stone, ((ember, 0.018, ((0, 0), (1, 0), (2, 0))),))


def dimension():
    rng = Random(337)
    black = material("Rift black", (0.003, 0.003, 0.003), 0.3, 0)
    night = material("Rift night", (0, 0, 0), metallic=0)
    distant_red = material("Distant ember", (0.018, 0.0006, 0.0006), 0.45, 0)
    bark = material("Charred bark", (1, 1, 1), metallic=0)
    far_bark = material("Ember bark", (1, 1, 1), metallic=0)
    ember_edge = material("Ember edge", (0.29, 0.001, 0.001), 0.55, 0)
    neon = material("Rift neon", (0.55, 0.003, 0.009), 0.9, 0)
    stage_base(neon, floor=black, backdrop=night, joints=None, guides=())
    # Cracked ground: dim under the lane so telegraphs stay readable, brighter behind it.
    box("Rift ground", (48, 0.003, 20.5), (92, 0.006, 10), material("Rift ground", (1, 1, 1), metallic=0))
    box("Fissure field", (48, 0.003, 27), (92, 0.006, 3), material("Fissure field", (1, 1, 1), metallic=0))
    # Painted far forest, four clamped panels just in front of the backdrop box.
    bottom = BACKDROP_TOP - RIFT_BACKDROP_HEIGHT
    for i in range(4):
        left = 1.5 + i * BACKDROP_WIDTH
        right = left + BACKDROP_WIDTH
        mesh([(left, bottom, 29.23), (left, BACKDROP_TOP, 29.23),
              (right, BACKDROP_TOP, 29.23), (right, bottom, 29.23)],
             [(0, 1, 2), (0, 2, 3)], material(f"Backdrop {i}", (1, 1, 1), metallic=0))
    # Turn the clamped left edge in toward the near camera at its x=14 limit.
    mesh([(0, bottom, 25), (0, BACKDROP_TOP, 25), (1.5, BACKDROP_TOP, 29.23), (1.5, bottom, 29.23)],
         [(0, 1, 2), (0, 2, 3)], material("Backdrop 0", (1, 1, 1), metallic=0))

    # Place the eclipse between the distant trees and the painted backdrop.
    cx, cy, z = ECLIPSE_CENTER
    half = ECLIPSE_SIZE / 2
    mesh([(cx - half, cy - half, z), (cx - half, cy + half, z),
          (cx + half, cy + half, z), (cx + half, cy - half, z)],
         [(0, 1, 2), (0, 2, 3)], material("Eclipse", (1, 1, 1), metallic=0))

    # Distant layer: small dark-red silhouettes for parallax against the painting.
    for i, x in enumerate(range(5, 94, 6)):
        shape = thorn_tree(x + rng.uniform(-1, 1), rng.uniform(1.8, 3.6), rng.choice((-0.75, 0.75)),
                           rng.uniform(-0.14, 0.14), i % len(THORN_PROFILES))
        contour(shape, rng.uniform(28.5, 29), 0, distant_red, fill=True)

    # Middle layer: textured bark with a dim ember contour.
    for i, x in enumerate((7, 14, 23, 31, 41, 48, 57, 65, 73, 84, 91)):
        z = rng.uniform(27.2, 27.8)
        shape = thorn_tree(x + rng.uniform(-1.4, 1.4), rng.uniform(3.2, 5.4), rng.choice((-0.85, 0.85)),
                           rng.uniform(-0.15, 0.15), i % len(THORN_PROFILES))
        extrude(shape, z, 0.16, far_bark)
        contour(shape, z - 0.085, 0.024, ember_edge)

    # Front layer: the ember rim traces the trees, with the textured trunks visible inside it.
    for x, height, width, lean, profile in (
        (7, 9.6, -0.95, -0.12, 0), (16, 7.5, 0.83, 0.1, 1), (27, 10.5, 1.08, 0.07, 0),
        (37, 8.7, -1.0, -0.08, 1), (54, 8.1, 0.85, 0.06, 2), (68, 10.3, 1.08, 0.08, 1),
        (78, 7.0, -0.95, -0.06, 0), (88, 9.8, -0.9, 0.03, 2),
    ):
        z = rng.uniform(25.55, 26.25)
        shape = thorn_tree(x, height, width, lean, profile)
        extrude(shape, z, 0.34, bark)
        contour(shape, z - 0.175, 0.029, neon)

    # Leaning strata frame the playable lane from behind and echo the painted cliffs.
    obsidian = material("Obsidian outcrop", (1, 1, 1), metallic=0.12)
    for x, z, height, lean, width in (
        (6.0, 26.2, 2.4, -1.3, 1.1), (19.0, 25.3, 1.55, 0.88, 0.65),
        (32.0, 27.0, 2.65, -1.5, 1.15), (43.0, 26.3, 1.05, -0.7, 0.62),
        (58.0, 25.45, 2.2, 1.28, 0.88), (70.8, 27.0, 3.1, -1.65, 1.15),
        (86.0, 26.28, 2.35, 1.6, 1.0),
    ):
        stem("Obsidian outcrop", (x, -0.25, z), (x + lean, height, z + 0.22),
             width, 0.10 * width, obsidian)
        side = width if lean < 0 else -width
        stem("Obsidian outcrop", (x + side, -0.17, z - 0.22),
             (x + side + 0.42 * lean, 0.58 * height, z + 0.03),
             0.65 * width, 0.055 * width, obsidian, sides=4)
    boundary_rock(neon, ember_edge)


WOLX_BLACK = material("Rift black", (0.003, 0.003, 0.003), 0.3, 0)
RIB_BLACK = material("Rib black", (0.003, 0.003, 0.003), metallic=0)
RIB_GLOW = material("Rib glow", (0.003, 0.003, 0.003), metallic=0)
WOLX_FLOOR = material("Wolx floor", (0.003, 0.003, 0.003), metallic=0, alpha=0.82)
WOLX_NIGHT = material("Wolx night", (0, 0, 0), 0, 0, roughness=1)
WOLX_MEMBRANE = material("Valve membrane", (0.003, 0.003, 0.003), metallic=0)
FANG_WHITE = material("Fang white", (0.86, 0.86, 0.86), 0.12, 0)
WOLX_NEON = material("Wolx neon", (0, 0, 0), 0, 0)


def interior():
    rng = Random(78)
    stage_base(WOLX_NEON, floor=WOLX_FLOOR, backdrop=WOLX_NIGHT, joints=None, guides=())
    # Painted wall in four clamped panels, and its mirror image seen through the translucent floor.
    for i in range(4):
        x = 1.5 + (i + 0.5) * BACKDROP_WIDTH
        for kind, y in (("Wolx wall", WALL_HEIGHT / 2), ("Wolx reflection", -WALL_HEIGHT / 2)):
            label = f"{kind} {i}"
            box(label, (x, y, 28.6), (BACKDROP_WIDTH, WALL_HEIGHT, 0.01), material(label, (1, 1, 1), metallic=0))
    box("Floor artery", (49.5, 0.019, 24.58), (85, 0.024, 0.08), WOLX_NEON)

    def vein(points, base, tip, neon=WOLX_NEON):
        steps = len(points) - 1
        for i, (a, b) in enumerate(zip(points, points[1:])):
            stem("Vein", a, b, base + (tip - base) * i / steps,
                 base + (tip - base) * (i + 1) / steps, neon, 4)

    def rib(profile, z, width, seam, tip):
        # The ridge rises between the inner and outer edges to give each rib flat bevels; thick feet, thin crown.
        top = max(y for _, y in profile)
        rings, lengths = [], [0]
        for i, (x, y) in enumerate(profile):
            dx, dy = sub(profile[min(i + 1, len(profile) - 1)], profile[max(0, i - 1)])
            nx, ny = unit((-dy, dx))
            w = width * (1.45 - 0.75 * y / top)
            rings.append([(x, y, z + 0.45), (x - nx * w * 0.5, y - ny * w * 0.5, z),
                          (x, y, z - 0.31), (x + nx * w * 0.5, y + ny * w * 0.5, z + 0.12)])
        for a, b in zip(profile, profile[1:]):
            lengths.append(lengths[-1] + sqrt(dot(sub(b, a), sub(b, a))))
        faces = [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            vertices, triangles, _ = convex(a + b, [tri for face in [(0, 1, 2, 3), (4, 5, 6, 7), *faces]
                                                    for tri in fan(face)], RIB_BLACK)
            objects.pop()
            # The inner front bevel carries the rim-light strip: bright at the inner edge, black at the ridge.
            glow = [tri for tri in triangles if set(tri) <= {1, 2, 5, 6}]
            mesh(vertices, [tri for tri in triangles if tri not in glow], RIB_BLACK)
            u, next_u = lengths[i] / 6, lengths[i + 1] / 6
            mesh(vertices, glow, RIB_GLOW, [(u, 0.5), (u, 0.98), (u, 0.02), (u, 0.5),
                                            (next_u, 0.5), (next_u, 0.98), (next_u, 0.02), (next_u, 0.5)])
        vein([(x, y, depth - 0.02) for _, (x, y, depth), _, _ in rings], seam, tip)

    silhouette("Upper jaw", [(6.7, 5.15), (9.1, 4.86), (12.25, 5.1), (16.7, 4.78),
               (20.3, 4.02), (21.3, 5.72), (15.3, 7.5), (9.3, 7.33), (6.7, 6.1)],
               25.84, 1.25, WOLX_BLACK)
    silhouette("Lower jaw", [(6.7, 0), (6.9, 0.52), (9.35, 0.83), (12.4, 0.48),
               (16.4, 0.24), (20, 0.03)], 25.8, 1.3, WOLX_BLACK)
    vein([(6.8, 5.29, 25.2), (9.2, 5.03, 25.2), (12.4, 5.2, 25.2),
          (16.7, 4.87, 25.2), (20.3, 4.15, 25.2)], 0.071, 0.026)
    for x, y, length, width in ((7.55, 5.25, 1.75, 0.58), (9.1, 5.03, 2.85, 0.9),
                                (10.8, 5.08, 1.65, 0.68), (12.25, 5.14, 1.15, 0.52),
                                (13.58, 5.16, 0.8, 0.39), (14.65, 5.01, 0.54, 0.28)):
        mid = (x + 0.25, y - length * 0.45, 25.37)
        stem("Upper fang", (x, y, 25.55), mid, width, width * 0.63, FANG_WHITE)
        stem("Upper fang tip", mid, (x + 0.42, y - length, 25.26), width * 0.63, 0, FANG_WHITE)
    for x, y, height, width in ((7.6, 0.42, 1.15, 0.55), (9.05, 0.58, 1.85, 0.75),
                                (10.65, 0.52, 0.96, 0.47), (11.85, 0.45, 0.66, 0.32)):
        stem("Lower fang", (x, y, 25.42), (x + 0.25, y + height, 25.35), width, 0, FANG_WHITE)

    for x, span, height in ((17, 4.1, 4.6), (22, 4.5, 5.1), (27, 4.7, 5.75),
                            (31.4, 4.9, 6.05), (40, 4.8, 5.8), (45, 5.2, 6.45),
                            (50, 5.4, 6.55), (54.5, 5, 6.15)):
        profile = [(x + span * dx, height * dy) for dx, dy in
                   ((-0.94, 0.02), (-0.89, 0.2), (-0.74, 0.43), (-0.49, 0.68), (-0.2, 0.86), (0.12, 0.98),
                    (0.42, 0.99), (0.7, 0.85), (0.9, 0.6), (1, 0.32), (1.02, 0.02))]
        rib(profile, 25.9, 0.62, 0.022, 0.008)

    for x in (36, 59):
        profile = [(x + dx, y) for dx, y in
                   ((0, 0.48), (-1.12, 0.77), (-1.69, 1.54), (-1.7, 2.64),
                    (-1.03, 3.89), (0, 4.86), (1.03, 3.89), (1.7, 2.64),
                    (1.69, 1.54), (1.12, 0.77), (0, 0.48))]
        for half in (profile[:6], profile[5:]):
            rib(half, 25.1, 0.6, 0.036, 0.03)

    rib([(61.7, 0.36), (63.4, 3.1), (67, 6.45), (71.5, 8.85), (77.5, 10),
         (83.4, 9.11), (88.4, 6.71), (91.3, 3.44), (92.3, 0.32)], 26.1, 1.05, 0.036, 0.018)

    # Low shards framing the bottom of the shot, kept under the sight line from the camera to the hero's feet.
    x = 7.5
    while x < 91:
        z, width = rng.uniform(17.2, 18.8), rng.uniform(0.8, 1.7)
        crest = [(x + width * dx, rng.uniform(low, high), z + rng.uniform(-0.2, 0.2))
                 for dx, low, high in ((-0.35, 0.4, 0.68), (0.3, 0.22, 0.46))]
        points = [(x - width, 0, z), (x - 0.15 * width, 0, z - 0.65), (x + width, 0, z),
                  (x + 0.1 * width, 0, z + 0.5), *crest]
        faces = [(0, 1, 4), (4, 1, 5), (1, 2, 5), (5, 2, 3), (5, 3, 4), (4, 3, 0), (0, 2, 1), (0, 3, 2)]
        vertices, triangles, _ = convex(points, faces, WOLX_BLACK)
        objects.pop()
        # One front facet catches a red rim along the crest.
        lit = [tri for tri in triangles if set(tri) == {1, 4, 5}]
        mesh(vertices, [tri for tri in triangles if tri not in lit], WOLX_BLACK)
        mesh(vertices, lit, RIB_GLOW, [(0, 0.5), (0.15, 0.84), (0, 0.5), (0, 0.5), (0, 1), (width / 4, 1)])
        x += rng.uniform(2.8, 5.4)


def bat():
    gem("Bat thorax", (0, -0.04, 0), (0.29, 0.26, 0.24), PLUM, 2)
    gem("Bat head", (0, 0.2, -0.12), (0.23, 0.19, 0.22), OBSIDIAN, 2)
    for sign in (-1, 1):
        stem("Ear", (sign * 0.13, 0.29, -0.15), (sign * 0.26, 0.55, -0.08), 0.115, 0, PLUM)
        gem("Eye", (sign * 0.083, 0.225, -0.31), (0.046, 0.04, 0.045), PINK)
        points = [(sign * x, y) for x, y in ((0.18, 0.1), (0.48, 0.4), (0.88, 0.37),
                  (1.26, 0.18), (0.95, 0.06), (0.78, -0.3), (0.57, -0.18), (0.36, -0.21))]
        start = len(objects)
        silhouette("Wing membrane", points, 0.08, 0.045, PLUM)
        for tip in (1, 3, 5, 7):
            stem("Wing rib", (sign * 0.22, 0.07, 0.035), (*points[tip], 0.035), 0.036, 0.009, VIOLET)
        wings.append((objects[start:], (sign * 0.2, 0.08, 0.07), sign))
        del objects[start:]


def viper():
    points = [(0.48, 0.14, 0.09), (0.26, 0.19, 0.38), (-0.39, 0.24, 0.32),
              (-0.44, 0.44, -0.08), (-0.01, 0.66, -0.14), (0.15, 0.96, 0.04),
              (-0.02, 1.3, 0.06), (0.35, 1.45, 0)]
    for i, (a, b) in enumerate(zip(points, points[1:])):
        stem("Segmented coil", a, b, 0.12 + i * 0.016, 0.15 + i * 0.015, OLIVE, 9)
        gem("Scale joint", b, (0.15 + i * 0.015,) * 3, OLIVE, 2)
        gem("Green scale", (b[0], b[1], b[2] - 0.17 - i * 0.008), (0.075, 0.068, 0.03), LIME)
    gem("Viper jaw", (0.43, 1.45, 0), (0.38, 0.19, 0.25), OLIVE, 2)
    for z in (-0.19, 0.19):
        gem("Viper eye", (0.48, 1.55, z), (0.079, 0.05, 0.041), LIME)
        stem("Fang", (0.68, 1.4, z), (0.66, 1.23, z), 0.05, 0, WHITE)


def spitter():
    stem("Stem", (0, 0, 0), (0, 1.92, 0.09), 0.35, 0.16, PLUM, 7)
    for sign in (-1, 1):
        silhouette("Thorn leaf", [(0, 0.54), (sign * 0.65, 0.53), (sign * 0.78, 1.04),
                   (sign * 0.4, 0.89), (0, 0.72)], -0.05, 0.12, OLIVE)
    for i in range(7):
        angle = i * 2 * pi / 7
        root = (0.18 * cos(angle), 2 + 0.18 * sin(angle), 0.08)
        tip = (0.74 * cos(angle), 2 + 0.73 * sin(angle), 0.03)
        stem("Spiked petal", root, tip, 0.19, 0.015, PLUM, 5)
        stem("Petal vein", (root[0], root[1], -0.115), tip, 0.043, 0.008, PINK)
    gem("Spore sac", (0, 2, -0.06), (0.29, 0.29, 0.27), PINK, 2)
    gem("Mouth", (0, 2, -0.3), (0.15, 0.125, 0.051), OBSIDIAN, 2)


def princess():
    stem("Dress", (0, 0, 0), (0, 1.05, 0), 0.42, 0.18, CLOTH, 10)
    stem("Bodice", (0, 0.78, 0), (0, 1.37, 0), 0.21, 0.26, WHITE, 9)
    gem("Hair", (0, 1.55, 0.07), (0.26, 0.39, 0.23), OBSIDIAN, 2)
    gem("Face", (0, 1.59, -0.065), (0.2, 0.25, 0.191), SKIN, 2)
    for sign in (-1, 1):
        stem("Arm", (sign * 0.22, 1.28, 0), (sign * 0.34, 0.79, -0.07), 0.1, 0.068, CLOTH)
        gem("Hand", (sign * 0.34, 0.78, -0.07), (0.071, 0.09, 0.072), SKIN, 2)
        gem("Eye", (sign * 0.065, 1.63, -0.234), (0.027, 0.024, 0.019), OBSIDIAN, 2)
        stem("Diadem", (sign * 0.15, 1.72, -0.16), (0, 1.82, -0.22), 0.028, 0.033, GOLD)
    gem("Diadem stone", (0, 1.81, -0.245), (0.06, 0.068, 0.039), CYAN)
    box("Belt", (0, 0.92, -0.17), (0.38, 0.064, 0.09), GOLD)


def heart():
    armor = material("Polished obsidian", (0.024, 0.019, 0.028), 0.12, 0.46, roughness=0.19)
    bevel = material("Obsidian bevel", (0.058, 0.048, 0.061), 0.17, 0.54, roughness=0.24)
    neon = material("Wolx red", (1, 0.012, 0.034), 1, 0, roughness=0.28)
    ruby = material("Exposed ruby", (0.42, 0.004, 0.014), 0.48, 0.27, roughness=0.31)
    ruby_edge = material("Fractured ruby", (0.90, 0.012, 0.026), 0.55, 0.15, roughness=0.24)
    points = [(0, 0.63), (-0.44, 0.99), (-0.84, 0.82), (-1.02, 0.32),
              (-0.78, -0.18), (0, -0.95), (0.78, -0.18), (1.02, 0.32),
              (0.84, 0.82), (0.44, 0.99)]
    silhouette("Recessed chassis", [mul(p, 0.95) for p in points], 0.06, 0.58, SHADOW)

    def plate(profile, inset_center, inset):
        area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(profile, profile[1:] + profile[:1]))
        if area < 0:
            profile = profile[::-1]
        inset_profile = [add(p, mul(sub(inset_center, p), inset)) for p in profile]
        count = len(profile)
        vertices = [(x, y, -0.17) for x, y in profile]
        vertices += [(x, y, -0.35) for x, y in profile]
        vertices += [(x, y, -0.49 + 0.035 * (y - inset_center[1]) + 0.042 * abs(x - inset_center[0]))
                     for x, y in inset_profile]
        mesh(vertices, triangulate(profile), armor)
        for ring, mat in ((0, armor), (count, bevel)):
            faces = []
            for i in range(ring, ring + count):
                j = ring + (i - ring + 1) % count
                faces.extend(((i, i + count, j + count), (i, j + count, j)))
            mesh(vertices, faces, mat)
        mesh(vertices, [(c + 2 * count, b + 2 * count, a + 2 * count)
                        for a, b, c in triangulate(inset_profile)], armor)

    shoulder = [(0.025, 0.65), (0.43, 0.99), (0.84, 0.82), (1.02, 0.37),
                (0.43, 0.58), (0.03, 0.31)]
    plate(shoulder, (0.48, 0.72), 0.22)
    plate([(-x, y) for x, y in shoulder], (-0.48, 0.72), 0.22)
    plate([(-1.02, 0.32), (-0.43, 0.53), (-0.055, 0.29), (-0.105, 0.073),
           (-0.067, -0.035), (-0.135, -0.2), (-0.042, -0.33), (-0.023, -0.92),
           (-0.78, -0.18)], (-0.47, 0.1), 0.13)
    plate([(1.02, 0.32), (0.43, 0.53), (0.12, 0.295), (0.20, 0.163),
           (0.145, 0.094), (0.18, -0.055), (0.093, -0.17), (0.105, -0.26),
           (0.024, -0.365), (0.023, -0.92), (0.78, -0.18)], (0.47, 0.1), 0.13)

    gem("Broken core", (0.014, 0.022, -0.385), (0.165, 0.216, 0.135), ruby, detail=2)
    gem("Raised shard", (0.058, 0.078, -0.492), (0.065, 0.088, 0.050), ruby_edge)
    gem("Split shard", (-0.039, -0.058, -0.481), (0.054, 0.078, 0.042), ruby_edge)

    # Miter the closed inlay so all ten original bends stay sharp at gameplay distance.
    mark = [(0, 0.63), (0.40, 0.85), (0.79, 0.39), (0.55, 0.07), (0.28, 0.19),
            (0, -0.8), (-0.28, 0.19), (-0.55, 0.07), (-0.79, 0.39), (-0.40, 0.85)]
    vertices = []
    for i, point in enumerate(mark):
        dx, dy = unit(sub(point, mark[i - 1]))
        ex, ey = unit(sub(mark[(i + 1) % len(mark)], point))
        normal = (dy, -dx)
        miter = add(normal, (ey, -ex))
        offset = mul(miter, 0.014 / dot(miter, normal))
        vertices.extend([(*add(point, offset), -0.544), (*sub(point, offset), -0.544)])
    faces = []
    for i in range(0, len(vertices), 2):
        j = (i + 2) % len(vertices)
        faces.extend(((i, j + 1, j), (i, i + 1, j + 1)))
    mesh(vertices, faces, neon)


def mouth():
    points = [(-1.8, 0.2), (-1.8, 1.5), (-1.06, 2.65), (0, 2.95),
              (1.18, 2.6), (1.72, 1.37), (1.71, 0.21)]
    silhouette("Maw", points, 0, 0.26, SHADOW)
    for (a, b) in zip(points, points[1:]):
        stem("Maw rim", (*a, -0.25), (*b, -0.25), 0.14, 0.13, PLUM)
    for i, x in enumerate((-1.33, -0.74, -0.12, 0.56, 1.15)):
        y = 2.71 - abs(x) * 0.45
        stem("Upper tooth", (x, y, -0.27), (x + 0.15, y - 0.55 - i % 2 * 0.2, -0.38), 0.2, 0, WHITE)
        stem("Lower tooth", (x, 0.26, -0.33), (x + 0.10, 0.78, -0.32), 0.14, 0, WHITE)
    gem("Light inside", (0, 1.32, -0.2), (0.37, 0.43, 0.02), CYAN)


def gate():
    # The membrane fills the existing span across the lane, with a folded lip facing the camera.
    sections = [(0.02, 0.70, 0.0), (0.49, 1.05, -0.20), (1.05, 1.24, 0.19),
                (1.65, 1.30, -0.21), (2.28, 1.24, 0.18), (2.90, 1.09, -0.17),
                (3.48, 0.79, 0.13), (4, 0.10, 0.0)]
    rings = [[(0, y, -width), (-0.06, y, crease),
              (0, y, width), (0.06, y, crease)] for y, width, crease in sections]
    sides = [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        faces = sides[:]
        if i == 0:
            faces.append((0, 1, 2, 3))
        if i == len(rings) - 2:
            faces.append((4, 5, 6, 7))
        convex(a + b, [tri for face in faces for tri in fan(face)], WOLX_MEMBRANE)
    for side in (-1, 1):
        points = [(side * 0.061, y, crease) for y, _, crease in sections]
        for a, b in zip(points, points[1:]):
            stem("Valve seam", a, b, 0.024, 0.024, WOLX_NEON, 4)
    edge = [(0.043 if i % 2 else -0.043, y, -width + 0.002)
            for i, (y, width, _) in enumerate(sections)]
    for a, b in zip(edge, edge[1:]):
        stem("Folded valve lip", a, b, 0.024, 0.024, WOLX_NEON, 4)
    # Turned three quarters towards the side camera so the closed valve reads as a barrier, not a blade.
    for vertices, _, _ in objects:
        vertices[:] = [(x - 0.55 * z, y, z) for x, y, z in vertices]


if __name__ == "__main__":
    models = {build.__name__: build for build in
              (dimension, interior, bat, viper, spitter, princess, heart, mouth, gate)}
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?", choices=models)
    model = parser.parse_args().model
    for name in (models if model is None else (model,)):
        export(name, models[name])
