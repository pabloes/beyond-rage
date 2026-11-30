"""Model Wolx's interior in Blender, bake its lighting into textures and write interior.glb and gate.glb.

Run from the repository root:
  blender -b --factory-startup --python tools/build_wolx_interior.py [-- --draft | --export-only | --only=ribs,rocks]

Needs the ai-studio originals in tools/ref/textures/wolx-interior-pro/. Baked maps go to its baked/ folder;
--export-only rebuilds the GLBs from those maps.

Build coordinates are X = scene x, Y = scene z (depth), Z = height over the stage floor; the side camera looks
along +Y. The gate is built around its own entity (X and Y relative to it).
"""

import json
from math import ceil, cos, pi, radians, sin
from pathlib import Path
from random import Random
import struct
import sys

import bpy
from mathutils import Vector
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
TEXTURES = ROOT / "tools/ref/textures/wolx-interior-pro"
BAKED = TEXTURES / "baked"
MODELS = ROOT / "assets/Models/campaign"
DRAFT = "--draft" in sys.argv
EXPORT_ONLY = "--export-only" in sys.argv

# Linear values of the style palette (#FF1C34 and #C00018).
RED = (1.0, 0.0116, 0.0343)
DEEP_RED = (0.527, 0.0, 0.009)
SILVER = (0.74, 0.74, 0.76)
# Painted lights, as directions from the surface: two cold keys on the camera side and a red bounce from below.
KEY = Vector((-0.55, -0.55, 0.63)).normalized()
FILL = Vector((0.72, -0.5, 0.48)).normalized()
GLOW = Vector((0.25, 0.15, -0.95)).normalized()
VIEW = Vector((0, -1, 0))

LEFT, RIGHT = 0.2, 95.8
FRONT, BACK = 15.5, 29.2
WALL_TOP = 13.5


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- geometry

class Mesh:
    def __init__(self):
        self.verts, self.tris, self.uvs, self.rim, self.low = [], [], [], [], []

    def vert(self, p, rim=0.0, low=None):
        self.verts.append(Vector(p))
        self.rim.append(rim)
        self.low.append(max(0.0, 1 - p[2] / 2.6) if low is None else low)
        return len(self.verts) - 1

    def tri(self, a, b, c, uv=None, outward=None):
        """Adds a triangle; `outward` is a point its front face must look away from."""
        if outward is not None:
            pa, pb, pc = (self.verts[i] for i in (a, b, c))
            if (pb - pa).cross(pc - pa).dot((pa + pb + pc) / 3 - Vector(outward)) < 0:
                b, c = c, b
                uv = uv and (uv[0], uv[2], uv[1])
        self.tris.append((a, b, c))
        self.uvs.append(uv)

    def extend(self, other):
        base = len(self.verts)
        self.verts += other.verts
        self.rim += other.rim
        self.low += other.low
        self.tris += [tuple(i + base for i in tri) for tri in other.tris]
        self.uvs += other.uvs
        return self


def spline(points, count):
    """Catmull-Rom through the control points, resampled to `count` stations."""
    p = [Vector(q) for q in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for i in range(count):
        s = i / (count - 1) * (len(points) - 1)
        k = min(int(s), len(points) - 2)
        t = s - k
        a, b, c, d = p[k:k + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def profile(values, t):
    s = t * (len(values) - 1)
    k = min(int(s), len(values) - 2)
    return lerp(values[k], values[k + 1], s - k)


def tube(points, radius, sides=3):
    """Thin neon line; `radius` is a number or a list along the path."""
    m = Mesh()
    points = [Vector(p) for p in points]
    radii = radius if isinstance(radius, list) else [radius, radius]
    rings = []
    for i, p in enumerate(points):
        axis = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        u = axis.cross(Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))).normalized()
        v = axis.cross(u)
        r = profile(radii, i / (len(points) - 1))
        rings.append([m.vert(p + (u * cos(2 * pi * j / sides) + v * sin(2 * pi * j / sides)) * r)
                      for j in range(sides)])
    for i in range(len(rings) - 1):
        center = (points[i] + points[i + 1]) / 2
        for j in range(sides):
            a, b = rings[i][j], rings[i][(j + 1) % sides]
            c, d = rings[i + 1][j], rings[i + 1][(j + 1) % sides]
            m.tri(a, b, d, outward=center)
            m.tri(a, d, c, outward=center)
    return m


RINGS, SIDES, STRIPS = 20, 7, 3


def sweep(path, widths, strip, seed, inner=1, rim_radius=0.032, cracks=3, jitter=0.16):
    """Faceted blade swept along a path: returns (body, neon).

    Every sweep has the same topology, so any path can reuse the baked strip of a rib variant. The inner ridge
    (the concave side of a "(" rib, flipped with `inner`) carries the neon rim.
    """
    rng = Random(seed)
    centers = spline(path, RINGS)
    lengths = [0.0]
    for a, b in zip(centers, centers[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    body, neon = Mesh(), Mesh()
    frames, rings = [], []
    for i, c in enumerate(centers):
        t = i / (RINGS - 1)
        tangent = (centers[min(i + 1, RINGS - 1)] - centers[max(i - 1, 0)]).normalized()
        inward = Vector((tangent.z, 0, -tangent.x)).normalized() * inner
        front = tangent.cross(inward).normalized()
        if front.y > 0:
            front.negate()
        width = profile(widths, t)
        a, b = width / 2, width * 0.36
        frames.append((c, inward, front, a, b))
        ring = []
        for j in range(SIDES):
            theta = 2 * pi * (j + 0.5 * (i % 2)) / SIDES
            scale = 1 + rng.uniform(-jitter, jitter)
            p = c + (inward * cos(theta) * a + front * sin(theta) * b) * scale
            p += tangent * rng.uniform(-0.22, 0.22) * (0 < i < RINGS - 1)
            ring.append(body.vert(p, rim=max(0.0, cos(theta)) ** 3))
        rings.append(ring)

    def uv(i, j, u=None):
        v = (j + 0.5 * (i % 2)) / (SIDES + 0.5)
        u = 0.004 + 0.992 * lengths[i] / lengths[-1] if u is None else u
        return (u, (strip + 0.015 + 0.97 * v) / STRIPS)

    for i in range(RINGS - 1):
        center = (centers[i] + centers[i + 1]) / 2
        for j in range(SIDES):
            quad = ([((i, j), (i, j + 1), (i + 1, j)), ((i + 1, j), (i, j + 1), (i + 1, j + 1))] if i % 2 == 0 else
                    [((i, j), (i + 1, j + 1), (i + 1, j)), ((i, j), (i, j + 1), (i + 1, j + 1))])
            for corners in quad:
                body.tri(*(rings[r][s % SIDES] for r, s in corners),
                         uv=tuple(uv(*corner) for corner in corners), outward=center)
    for end, step, margin in ((0, 1, 0.0), (RINGS - 1, -1, 1.0)):
        reach = profile(widths, margin) * 0.5
        tip = body.vert(centers[end] + (centers[end] - centers[end + step]).normalized() * reach)
        for j in range(SIDES):
            inside = abs(margin - 0.003)
            body.tri(rings[end][j], rings[end][(j + 1) % SIDES], tip,
                     uv=(uv(end, j, inside), uv(end, j + 1, inside), uv(end, j, margin)), outward=centers[end + step])

    def surface(i, theta, lift):
        c, inward, front, a, b = frames[i]
        return c + inward * cos(theta) * a * lift + front * sin(theta) * b * lift

    if rim_radius:
        ridge = [surface(i, 0.12 * sin(i * 2.3), 1.04) for i in range(1, RINGS - 1)]
        neon.extend(tube(ridge, [rim_radius * 0.3, rim_radius, rim_radius * 1.2, rim_radius * 0.8, rim_radius * 0.15]))
        for n in range(cracks):
            i = int(lerp(3, RINGS - 8, (n + rng.random() * 0.6) / cracks))
            points = [surface(i + k, theta + rng.uniform(-0.15, 0.15), 1.09)
                      for k, theta in enumerate((0.05, 0.55, 1.0, 1.25, 1.7))]
            neon.extend(tube(points, [rim_radius * 0.8, rim_radius * 0.45, 0.004]))
    return body, neon


def shard(rng, base, rx, ry, tip, sides=5):
    """Pointed obsidian crystal from an elliptic base to `tip`."""
    m = Mesh()
    base, tip = Vector(base), Vector(tip)
    start = rng.uniform(0, 2 * pi)
    rings = []
    for t, scale in ((0, 1), (rng.uniform(0.35, 0.55), rng.uniform(0.55, 0.72))):
        ring = []
        for j in range(sides):
            angle = start + 2 * pi * (j + t) / sides + rng.uniform(-0.25, 0.25)
            offset = Vector((cos(angle) * rx, sin(angle) * ry, 0)) * scale * rng.uniform(0.75, 1.2)
            p = base.lerp(tip, t * rng.uniform(0.8, 1.15)) + offset
            p.z = max(p.z, base.z) if tip.z >= base.z else min(p.z, base.z)
            ring.append(m.vert(p))
        rings.append(ring)
    apex = m.vert(tip)
    core = base.lerp(tip, 0.35)
    for j in range(sides):
        a, b = rings[0][j], rings[0][(j + 1) % sides]
        c, d = rings[1][j], rings[1][(j + 1) % sides]
        m.tri(a, b, d, outward=core)
        m.tri(a, d, c, outward=core)
        m.tri(c, d, apex, outward=core)
    return m


def crest(m, rng, radius):
    """Neon crack from a shard tip down its most camera-facing edge."""
    tip, middle = m.verts[-1], m.verts[len(m.verts) // 2:-1]
    near = min(middle, key=lambda p: p.y - abs(p.x - tip.x) * 0.2)
    foot = min(m.verts[:len(m.verts) // 2], key=lambda p: p.y + (p - near).length * 0.3)
    lift = Vector((0, -0.025, 0.012))
    bend = near.lerp(foot, 0.5) + Vector((rng.uniform(-0.1, 0.1), -0.06, 0))
    return tube([tip + lift, near + lift, bend + lift, foot + lift], [radius, radius * 0.8, 0.003])


# ---------------------------------------------------------------- kit

def rib_paths():
    # (dx, dy, height) from the foot: back of the stage at the bottom, curving up and over towards the camera.
    return [
        ([(0.2, 0, -0.3), (-0.75, -0.1, 1.0), (-1.15, -0.35, 2.7), (-0.75, -0.9, 4.5), (0.3, -1.7, 6.1),
          (1.9, -2.6, 7.5), (3.8, -3.3, 8.5), (5.9, -3.8, 9.2)], [1.15, 1.7, 1.45, 1.05, 0.8, 0.55, 0.15]),
        ([(0.1, 0, -0.3), (-0.55, -0.1, 1.3), (-0.65, -0.4, 3.1), (-0.15, -1.0, 4.9), (0.95, -1.8, 6.5),
          (2.5, -2.6, 7.7), (4.3, -3.2, 8.5)], [1.0, 1.45, 1.15, 0.9, 0.65, 0.4, 0.1]),
        ([(0.5, 0, -0.3), (-0.9, -0.15, 0.9), (-1.55, -0.45, 2.4), (-1.25, -1.1, 4.1), (-0.2, -1.9, 5.7),
          (1.7, -2.8, 7.1), (4.2, -3.5, 8.2), (6.8, -4.0, 8.9)], [1.3, 1.9, 1.35, 1.15, 0.85, 0.5, 0.12]),
    ]


def fang(rng, root, tip, radius, sides=6, rings=5):
    m = Mesh()
    root, tip = Vector(root), Vector(tip)
    bend = Vector((0.1 * abs(tip.z - root.z), -0.12, 0))
    previous = None
    for i in range(rings):
        t = i / rings
        c = root.lerp(tip, t) + bend * sin(pi * t) * 0.75
        r = radius * (1 - t) ** 0.8
        ring = [m.vert(c + Vector((cos(a) * r, sin(a) * r * 0.75, 0)) * rng.uniform(0.9, 1.1), rim=t)
                for a in (2 * pi * (j + 0.5 * (i % 2)) / sides + 0.3 for j in range(sides))]
        if previous:
            for j in range(sides):
                k = (j + 1) % sides
                m.tri(previous[j], previous[k], ring[j if i % 2 else k], outward=c)
                m.tri(previous[k] if i % 2 else previous[j], ring[k], ring[j], outward=c)
        previous = ring
    apex = m.vert(tip, rim=1)
    for j in range(sides):
        m.tri(previous[j], previous[(j + 1) % sides], apex, outward=root.lerp(tip, 0.8))
    return m


def fangs():
    rng = Random(5)
    m = Mesh()
    for x, z, length, radius in ((7.5, 6.35, 2.5, 0.52), (9.5, 6.45, 3.6, 0.9), (11.8, 6.45, 2.6, 0.62),
                                 (13.45, 6.35, 1.75, 0.46), (14.8, 6.1, 1.2, 0.34), (15.95, 5.85, 0.8, 0.25),
                                 (16.85, 5.6, 0.5, 0.17)):
        m.extend(fang(rng, (x, 25.15, z), (x + length * 0.14, 24.65, z - length), radius))
    for x, z, length, radius in ((7.7, 0.2, 2.0, 0.55), (10.55, 0.3, 2.1, 0.66), (12.65, 0.3, 1.35, 0.44),
                                 (14.1, 0.25, 0.8, 0.3), (15.35, 0.2, 0.5, 0.2)):
        m.extend(fang(rng, (x, 24.9, z), (x + length * 0.2, 24.7, z + length), radius))
    return m


def cluster(seed, spec, crests=1, radius=0.018):
    """Shards given as (x, y, rx, ry, tip dx, tip dy, height): returns (body, neon)."""
    rng = Random(seed)
    body, neon = Mesh(), Mesh()
    for n, (x, y, rx, ry, dx, dy, h) in enumerate(spec):
        piece = shard(rng, (x, y, 0), rx, ry, (x + dx, y + dy, h))
        if n < crests:
            neon.extend(crest(piece, rng, radius))
        body.extend(piece)
    return body, neon


def rock_kit():
    kit = {}
    # Foreground: low and wide, always under the sight line from the camera to the hero's feet (height <= 0.95).
    kit["fore0"] = cluster(1, [(0, 0, 1.25, 0.55, -0.55, 0.1, 0.9), (0.9, 0.2, 0.9, 0.5, 0.75, 0, 0.55),
                               (-1.0, -0.2, 0.8, 0.4, -0.5, -0.1, 0.4)], 2)
    kit["fore1"] = cluster(2, [(0, 0, 1.6, 0.5, 0.9, 0, 0.7), (-1.1, 0.25, 0.8, 0.45, -0.2, 0, 0.95),
                               (1.5, -0.1, 0.7, 0.35, 0.5, 0, 0.35)], 1)
    kit["fore2"] = cluster(3, [(0, 0, 1.9, 0.6, -1.0, 0.05, 0.5), (0.8, 0.1, 0.8, 0.4, 0.15, 0, 0.82)], 2)
    # Spiked feet of the ribs.
    kit["spikes0"] = cluster(11, [(0, 0, 0.75, 0.5, -0.35, -0.2, 2.5), (-0.9, -0.2, 0.7, 0.45, -0.8, -0.2, 1.4),
                                  (0.8, -0.15, 0.75, 0.45, 0.55, -0.2, 1.1), (0.2, -0.5, 0.9, 0.35, 0.1, -0.3, 0.55)])
    kit["spikes1"] = cluster(12, [(0, 0, 0.85, 0.55, 0.45, -0.15, 1.9), (-0.8, -0.1, 0.8, 0.5, -0.25, -0.2, 2.2),
                                  (1.0, -0.3, 0.8, 0.4, 0.8, -0.2, 0.75)], 2)
    # Ridges along the foot of the far wall.
    kit["ridge0"] = cluster(21, [(0, 0, 2.2, 0.5, -0.8, 0, 2.2), (1.7, -0.1, 1.8, 0.45, 0.4, 0, 1.2),
                                 (-1.8, -0.15, 1.4, 0.4, -0.5, 0, 0.9)], 2, 0.022)
    kit["ridge1"] = cluster(22, [(0, 0, 2.6, 0.5, 1.2, 0, 1.45), (-1.5, -0.1, 1.5, 0.4, 0.2, 0, 1.9),
                                 (2.0, -0.15, 1.2, 0.4, 0.8, 0, 0.7)], 2, 0.022)
    # Black mass hanging behind the upper fangs.
    rng = Random(31)
    jaw = Mesh()
    x = 5.6
    while x < 19.5:
        root = 6.0 - max(0, x - 12) * 0.14
        jaw.extend(shard(rng, (x, 25.95 + rng.uniform(-0.15, 0.25), 9.6 + rng.uniform(-0.5, 0.9)),
                         rng.uniform(1.0, 1.7), 0.55, (x + rng.uniform(0.2, 1.4), 25.7, root + rng.uniform(-0.1, 0.5)), 6))
        x += rng.uniform(0.9, 1.5)
    for v, p in enumerate(jaw.verts):
        jaw.low[v] = max(0.0, 1 - (p.z - 6) / 2.2)
    kit["jaw"] = (jaw, Mesh())
    return kit


def ceiling():
    """One repeatable stretch of the faceted roof, from the far wall up and over towards the camera."""
    rng = Random(41)
    width, nx, ns = (RIGHT - LEFT) / 6, 12, 5
    m = Mesh()
    jitter = [[(rng.uniform(-0.45, 0.45), rng.uniform(-0.4, 0.4), rng.uniform(-0.5, 0.5)) for _ in range(ns + 1)]
              for _ in range(nx)]
    grid = []
    for i in range(nx + 1):
        column = []
        for k in range(ns + 1):
            s = k / ns
            dx, dy, dz = jitter[i % nx][k]
            if i in (0, nx):
                dx = 0
            column.append(m.vert((i * width / nx + dx, 28.75 - 4.9 * s + dy * (0 < k < ns), 7.5 + 3.9 * s + dz),
                                 low=max(0.0, 1 - s * 2.5)))
        grid.append(column)
    for i in range(nx):
        for k in range(ns):
            a, b, c, d = grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]
            for tri in (((a, b, c), (a, c, d)) if (i + k) % 2 else ((a, b, d), (b, c, d))):
                center = sum((m.verts[v] for v in tri), Vector()) / 3
                m.tri(*tri, outward=center + Vector((0, 0.4, 1)))
    for n in range(7):
        x = (n + rng.uniform(0.1, 0.9)) * width / 7
        s = rng.uniform(0.05, 0.45)
        top = Vector((x, 28.6 - 4.9 * s, 8.0 + 3.9 * s))
        m.extend(shard(rng, top, rng.uniform(0.35, 0.7), 0.3,
                       top + Vector((rng.uniform(-0.5, 0.5), -0.2, -rng.uniform(0.8, 1.9))), 5))
    return m, width


# Valve: face coordinates are s across the lane, h height and r relief towards the hero's side.
def valve_point(s, h, r):
    # Turned three quarters towards the side camera so the closed valve reads as a barrier, not a blade.
    return (-r - 0.62 * s, s, h)


def half_width(h):
    return 1.34 * max(0.0, sin(pi * min(1, max(0, (h + 0.45) / 4.65)))) ** 0.55


def valve():
    """Overlapping leaf blades closing on a jagged seam: returns (body, neon)."""
    rng = Random(51)
    body, neon = Mesh(), Mesh()
    heights = [i * 0.5 for i in range(9)]
    for a, b in zip(heights, heights[1:]):
        quad = [body.vert(valve_point(s, h, -0.06), low=0.2)
                for s, h in ((-half_width(a), a), (half_width(a), a), (half_width(b), b), (-half_width(b), b))]
        body.tri(quad[0], quad[1], quad[2], outward=(3, 0, a))
        body.tri(quad[0], quad[2], quad[3], outward=(3, 0, a))
    for side in (-1, 1):
        for k in range(7):
            top = 0.95 + k * 0.52
            stations = []
            for i in range(6):
                t = i / 5
                s = side * lerp(half_width(min(top, 3.95)) * 1.02, 0.07, t)
                h = top - 1.15 * t ** 0.85 + (side > 0) * 0.12
                thickness = 0.62 * sin(pi * (0.12 + 0.82 * t))
                lift = 0.05 + 0.012 * k + rng.uniform(-0.02, 0.02)
                points = [(s, max(0.01, h - thickness * 0.55), lift - 0.03), (s, max(0.02, h), lift + 0.2),
                          (s, max(0.03, h + thickness * 0.45), lift)]
                stations.append([body.vert(valve_point(*p), rim=t ** 3, low=max(0.0, 1 - p[1] / 1.6)) for p in points])
            for a, b in zip(stations, stations[1:]):
                for j in (0, 1):
                    inside = body.verts[a[1]] + Vector((0.8, 0, 0))
                    body.tri(a[j], b[j], b[j + 1], outward=inside)
                    body.tri(a[j], b[j + 1], a[j + 1], outward=inside)
            if k % 2 == (side > 0):
                edge = [body.verts[st[0]] + Vector((-0.035, 0, 0)) for st in stations[1:]]
                neon.extend(tube(edge, [0.003, 0.012, 0.018]))
    seam = [valve_point((0.1 if i % 2 else -0.08) * (0 < i < 12), 0.02 + i * 0.325, 0.36) for i in range(13)]
    neon.extend(tube(seam, [0.03, 0.055, 0.05, 0.04, 0.008]))
    for i in (2, 4, 6, 8, 10):
        s, h = seam[i][1], seam[i][2]
        side = 1 if s > 0 else -1
        branch = [seam[i], valve_point(side * 0.34, h + 0.2, 0.31), valve_point(side * 0.55, h + 0.52, 0.27)]
        neon.extend(tube(branch, [0.022, 0.012, 0.002]))
    for side in (-1, 1):
        for r, grow, width, seed in ((0.18, 1.0, 0.3, 52), (-0.02, 1.13, 0.22, 54)):
            path = [valve_point(side * half_width(h) * grow, h * (1 + (grow - 1) * 0.6), r)
                    for h in (0.0, 0.6, 1.3, 2.0, 2.7, 3.35, 3.85, 4.15)]
            lip, rim = sweep(path, [width * 0.8, width, width, width * 0.6, 0.08], 0, seed + side, inner=-side,
                             rim_radius=0.016, cracks=0)
            body.extend(lip)
            neon.extend(rim)
    return body, neon


# ---------------------------------------------------------------- shading and baking

class Graph:
    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, *inputs, **props):
        node = self.tree.nodes.new(kind)
        for name, value in props.items():
            setattr(node, name, value)
        for index, value in inputs:
            if isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, node.inputs[index])
            else:
                node.inputs[index].default_value = value
        return node

    def math(self, op, a, b=0.0, clamp=False):
        return self.node("ShaderNodeMath", (0, a), (1, b), operation=op, use_clamp=clamp).outputs[0]

    def mul(self, *factors):
        out = factors[0]
        for factor in factors[1:]:
            out = self.math("MULTIPLY", out, factor)
        return out

    def vector(self, op, a, b):
        return self.node("ShaderNodeVectorMath", (0, a), (1, b), operation=op)

    def add(self, *terms):
        out = terms[0]
        for term in terms[1:]:
            out = self.vector("ADD", out, term).outputs[0]
        return out

    def scale(self, color, factor):
        return self.node("ShaderNodeVectorMath", (0, color), (3, factor), operation="SCALE").outputs[0]

    def dot(self, a, b):
        return self.vector("DOT_PRODUCT", a, b).outputs["Value"]

    def lit(self, normal, direction, power=1.0, wrap=0.0):
        value = self.math("DIVIDE", self.math("ADD", self.dot(normal, tuple(direction)), wrap), 1 + wrap, clamp=True)
        return self.math("POWER", value, power)

    def ramp(self, value, low, high):
        t = self.math("DIVIDE", self.math("SUBTRACT", value, low), high - low, clamp=True)
        return self.mul(t, t, self.math("SUBTRACT", 3.0, self.math("MULTIPLY", t, 2.0)))

    def noise(self, position, scale, offset=0.0):
        moved = self.add(position, (offset,) * 3)
        return self.node("ShaderNodeTexNoise", ("Vector", moved), ("Scale", scale), ("Detail", 1.0)).outputs[0]

    def surface(self):
        geometry = self.node("ShaderNodeNewGeometry")
        normal, position = geometry.outputs["True Normal"], geometry.outputs["Position"]
        return normal, position, self.node("ShaderNodeSeparateXYZ", (0, position)).outputs

    def attribute(self, name):
        return self.node("ShaderNodeAttribute", attribute_name=name).outputs[2]

    def edges(self, normal, radius, gain):
        """Bevel-shader mask: bright exactly along the facet edges."""
        bevel = self.node("ShaderNodeBevel", ("Radius", radius), samples=8).outputs["Normal"]
        return self.math("MULTIPLY", self.math("SUBTRACT", 1.0, self.dot(bevel, normal)), gain, clamp=True)

    def occlusion(self, distance):
        return self.node("ShaderNodeAmbientOcclusion", ("Distance", distance), samples=8).outputs["AO"]

    def image(self, image, u, v, extension="REPEAT"):
        vector = self.node("ShaderNodeCombineXYZ", (0, u), (1, v)).outputs[0]
        return self.node("ShaderNodeTexImage", ("Vector", vector), image=image, extension=extension).outputs["Color"]


def load_image(name, seamless=()):
    """Loads an ai-studio original; `seamless` blends it with a half-shifted copy along those array axes."""
    image = bpy.data.images.load(str(TEXTURES / name), check_existing=not seamless)
    if not seamless:
        return image
    width, height = image.size
    pixels = np.empty(width * height * 4, np.float32)
    image.pixels.foreach_get(pixels)
    rgba = pixels.reshape(height, width, 4)
    for axis in seamless:
        size = rgba.shape[axis]
        weight = np.sin(np.linspace(0, pi, size)) ** 0.8
        shape = [1, 1, 1]
        shape[axis] = size
        weight = weight.reshape(shape)
        rgba = rgba * weight + np.roll(rgba, size // 2, axis=axis) * (1 - weight)
    blended = bpy.data.images.new(f"{name} seamless", width, height, alpha=True)
    blended.pixels.foreach_set(np.ascontiguousarray(rgba, np.float32).ravel())
    blended.pack()
    return blended


def obsidian(g, *, spec=1.0, edge_white=1.0, edge_red=1.0, under=1.0, rim=0.0, streaks=1.0, occlusion=1.0):
    """Polished black obsidian as seen by the side camera: painted facet reflections, edge glints and red light."""
    normal, position, (x, y, z) = g.surface()
    detail = g.image(load_image("facets-original.png"), g.mul(g.math("ADD", x, y), 0.13), g.mul(z, 0.16), "MIRROR")
    streak = g.ramp(g.dot(detail, (0, 1, 0)), 0.18, 0.75)
    # Cold reflections, broken up by large soft noise so only some facets (and parts of facets) flash.
    broken = g.ramp(g.noise(position, 0.55), 0.42, 0.72)
    half_key, half_fill = (KEY + VIEW).normalized(), (FILL + VIEW).normalized()
    mirror = g.math("ADD", g.mul(g.lit(normal, half_key, 14.0), 0.55), g.mul(g.lit(normal, half_fill, 24.0), 0.4))
    gradient = g.math("ADD", 0.12, g.mul(g.ramp(g.noise(position, 1.7, 5.0), 0.34, 0.68), 1.35))
    silver = g.mul(mirror, g.math("ADD", g.mul(broken, 0.9), 0.04), gradient, spec)
    silver = g.math("ADD", silver, g.mul(streak, streaks, 0.07, broken, g.lit(normal, KEY, 1.0, 0.5)))
    sheen = g.math("ADD", 0.0012, g.mul(g.lit(normal, KEY, 3.0), 0.006))
    # Only a few edges flash, in short runs: a glint on every edge would read as a wireframe.
    edge = g.edges(normal, 0.04, 14.0)
    glint = g.mul(edge, g.ramp(g.noise(position, 0.75, 7.0), 0.6, 0.72), g.lit(normal, KEY, 2.0, 0.3), edge_white, 2.2)
    white = g.math("ADD", g.math("ADD", silver, sheen), glint)
    low = g.attribute("low")
    inner = g.math("POWER", g.attribute("rim"), 2.0)
    red = g.math("ADD", g.mul(edge, g.math("ADD", g.lit(normal, GLOW, 1.0, 0.65), g.mul(low, 0.35)),
                              g.ramp(g.noise(position, 0.8, 3.0), 0.48, 0.7), edge_red, 0.6),
                 g.mul(g.math("ADD", g.mul(g.lit(normal, GLOW, 2.0), 0.05), g.mul(g.math("POWER", low, 2.2), 0.07)),
                       under))
    red = g.math("ADD", red, g.mul(inner, rim, g.math("ADD", 0.25, g.noise(position, 0.9, 11.0))))
    color = g.add(g.scale(SILVER, white), g.scale(RED, red))
    ao = g.math("POWER", g.occlusion(0.9), 1.6)
    return g.scale(color, g.math("ADD", 1 - occlusion, g.mul(ao, occlusion)))


def neon_lines(g, color):
    """Painted veins as pure palette red: thin halo, no white or pink cores."""
    return g.scale(RED, g.math("POWER", g.dot(color, (1, 0, 0)), 1.35))


def rib_shader(g):
    _, _, (x, _, z) = g.surface()
    base = obsidian(g, spec=0.7, edge_white=0.9, edge_red=0.8, under=0.8, rim=0.4)
    # Third strip: arteries, covered in branching veins.
    veins = neon_lines(g, g.image(load_image("veins-web-original.png"), g.mul(x, 0.16), g.mul(z, 0.2), "MIRROR"))
    return g.add(base, g.scale(veins, g.mul(g.math("GREATER_THAN", g.attribute("strip"), 1.5), 0.7)))


def rock_shader(g):
    return obsidian(g, spec=0.4, edge_white=0.8, edge_red=0.7, under=0.1, streaks=0.4)


def ceiling_shader(g):
    _, _, (x, _, z) = g.surface()
    # Zoomed in so the trunks read thick; mirrored about the module centre so neighbouring modules match.
    across = g.math("ABSOLUTE", g.math("SUBTRACT", g.math("DIVIDE", x, (RIGHT - LEFT) / 12), 1.0))
    veins = g.image(load_image("veins-tree-original.png"), g.math("ADD", 0.06, g.mul(across, 0.46)),
                    g.math("DIVIDE", g.math("SUBTRACT", z, 4.8), 9.0), "MIRROR")
    base = obsidian(g, spec=0.45, edge_white=0.6, edge_red=0.5, under=0.5, streaks=0.5, occlusion=0.8)
    fade = g.math("SUBTRACT", 1.0, g.ramp(z, 9.4, 11.4))
    return g.scale(g.add(base, g.scale(neon_lines(g, veins), 0.62)), fade)


def fang_shader(g):
    normal, _, (x, _, z) = g.surface()
    painted = g.image(load_image("fang-original.png"), g.mul(x, 0.17), g.mul(z, 0.17), "MIRROR")
    ivory = g.add(g.scale(painted, 0.5), (0.34, 0.32, 0.31))
    light = g.math("ADD", 0.16, g.mul(g.lit(normal, Vector((-0.35, -0.8, 0.48)).normalized(), 1.6, 0.2), 0.78))
    # The throat glows behind and to the left: side and downward facets turn red.
    red = g.math("ADD", g.mul(g.lit(normal, Vector((-0.9, -0.15, -0.4)).normalized(), 1.4, 0.15), 0.75),
                 g.mul(g.math("SUBTRACT", 1.0, g.attribute("rim"), clamp=True), 0.1))
    edge = g.edges(normal, 0.035, 16.0)
    color = g.add(g.scale(ivory, light), g.scale(RED, red), g.scale((1, 0.95, 0.93), g.mul(edge, 0.4, light)))
    return g.scale(color, g.math("ADD", 0.3, g.mul(g.occlusion(0.8), 0.7)))


# (painting, x of its left edge, width, horizon as a fraction from its top, brightness), blended at SEAMS.
BACKDROPS = (
    ("wall-throat-original.png", 6.0, 29.0, 0.74, 1.0),
    ("wall-corridor-original.png", 22.5, 21.0, 0.76, 0.7),
    ("far-corridor-original.png", 40.0, 26.0, 0.715, 0.85),
    ("far-chamber-original.png", 63.0, 28.0, 0.8, 1.05),
)
SEAMS = (24.0, 43.0, 63.5)


def wall_shader(g):
    normal, position, (x, _, z) = g.surface()
    color = (0.0, 0.0, 0.0)
    for i, (name, left, width, horizon, gain) in enumerate(BACKDROPS):
        image = load_image(name)
        height = width * image.size[1] / image.size[0]
        v = g.math("ADD", g.math("DIVIDE", z, height), 1 - horizon)
        painting = g.image(image, g.math("DIVIDE", g.math("SUBTRACT", x, left), width),
                           g.math("MINIMUM", v, 0.995), "MIRROR")
        weight = g.ramp(x, SEAMS[i - 1] - 2.2, SEAMS[i - 1] + 2.2) if i else 1.0
        if i < len(SEAMS):
            weight = g.mul(weight, g.math("SUBTRACT", 1.0, g.ramp(x, SEAMS[i] - 2.2, SEAMS[i] + 2.2)))
        color = g.add(color, g.scale(painting, g.mul(weight, gain)))
    # The relief tilts each facet, so the painting breaks into real planes with their own glints.
    facet = g.math("ADD", 0.5, g.mul(g.lit(normal, KEY), 0.95))
    glint = g.mul(g.edges(normal, 0.05, 30.0), g.ramp(g.noise(position, 0.7, 2.0), 0.55, 0.72),
                  g.lit(normal, KEY, 1.0, 0.3), 0.2)
    haze = g.mul(g.math("POWER", g.math("SUBTRACT", 1.0, g.math("DIVIDE", z, 3.4), clamp=True), 2.0), 0.07)
    color = g.add(g.scale(color, facet), g.scale(SILVER, glint), g.scale(DEEP_RED, haze))
    fade = g.mul(g.math("SUBTRACT", 1.0, g.ramp(z, 9.8, 12.9)), g.ramp(x, 0.3, 4.0),
                 g.math("SUBTRACT", 1.0, g.ramp(x, 92.0, 95.6)))
    return g.scale(color, fade)


def floor_shader(g):
    _, _, (x, y, _) = g.surface()
    plates = g.image(load_image("plates-original.png", seamless=(1,)), g.math("DIVIDE", x, (RIGHT - LEFT) / 8),
                     g.math("DIVIDE", g.math("SUBTRACT", y, FRONT), BACK - FRONT))
    color = g.scale(plates, g.math("ADD", 0.26, g.mul(g.ramp(y, 17.0, 27.5), 0.5)))
    horizon = g.math("ADD", g.mul(g.ramp(y, 24.5, 29.0), 0.16), 0.002)
    return g.add(color, g.scale(DEEP_RED, horizon))


def wipe():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)


def new_material(name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.node_tree.nodes.clear()
    return material, Graph(material.node_tree)


def emissive_material(color, strength):
    material, g = new_material("emitter")
    emission = g.node("ShaderNodeEmission", ("Color", (*color, 1)), ("Strength", strength))
    g.node("ShaderNodeOutputMaterial", (0, emission.outputs[0]))
    return material


def to_object(name, mesh, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(v) for v in mesh.verts], [], mesh.tris)
    for attribute in ("rim", "low"):
        layer = data.attributes.new(attribute, "FLOAT", "POINT")
        layer.data.foreach_set("value", np.array(getattr(mesh, attribute), np.float32))
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


class Atlas:
    """Pieces that share one baked texture. The offsets only spread them apart for baking."""

    def __init__(self, name, size, shader, strength, smart=False):
        self.name, self.size, self.shader, self.strength, self.smart = name, size, shader, strength, smart
        self.pieces = []

    def add(self, body, neon=None, offset=(0, 0, 0), strip=0.0):
        self.pieces.append((body, neon or Mesh(), Vector(offset), strip))

    def unwrap(self):
        merged = Mesh()
        for body, _, offset, _ in self.pieces:
            copy = Mesh().extend(body)
            copy.verts = [v + offset for v in copy.verts]
            merged.extend(copy)
        wipe()
        obj = to_object(self.name, merged, emissive_material((0, 0, 0), 0))
        obj.data.uv_layers.new(name="UVMap")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=radians(70), island_margin=0.006)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = obj.data.uv_layers.active.uv
        assert len(obj.data.polygons) == len(merged.tris)
        corners = iter([tuple(uv[i].vector) for polygon in obj.data.polygons for i in polygon.loop_indices])
        for body, *_ in self.pieces:
            body.uvs = [(next(corners), next(corners), next(corners)) for _ in body.tris]

    def bake(self):
        wipe()
        material, g = new_material(self.name)
        emission = g.node("ShaderNodeEmission", ("Color", self.shader(g)), ("Strength", 1.0))
        # A dark red diffuse response lets the neon geometry really light the surfaces around it.
        diffuse = g.node("ShaderNodeBsdfDiffuse", ("Color", (0.035, 0.006, 0.008, 1)))
        both = g.node("ShaderNodeAddShader", (0, emission.outputs[0]), (1, diffuse.outputs[0]))
        g.node("ShaderNodeOutputMaterial", (0, both.outputs[0]))
        target = bpy.data.images.new(f"{self.name} bake", *self.size, float_buffer=True)
        image_node = g.node("ShaderNodeTexImage", image=target)
        material.node_tree.nodes.active = image_node

        neon_light = emissive_material(RED, 5.0)
        objects = []
        for n, (body, neon, offset, strip) in enumerate(self.pieces):
            obj = to_object(f"{self.name} {n}", body, material)
            obj.location = offset
            layer = obj.data.attributes.new("strip", "FLOAT", "POINT")
            layer.data.foreach_set("value", np.full(len(body.verts), strip, np.float32))
            uv = obj.data.uv_layers.new(name="UVMap")
            uv.uv.foreach_set("vector", np.array(body.uvs, np.float32).ravel())
            objects.append(obj)
            if neon.tris:
                to_object(f"neon {n}", neon, neon_light).location = offset
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.bake(type="COMBINED", margin=12, use_clear=True)
        pixels = np.empty(self.size[0] * self.size[1] * 4, np.float32)
        target.pixels.foreach_get(pixels)
        save_map(pixels.reshape(self.size[1], self.size[0], 4)[..., :3], self.name)


def box_blur(a, radius):
    for axis in (0, 1):
        pad = [(radius + 1, radius) if i == axis else (0, 0) for i in range(a.ndim)]
        total = np.pad(a, pad, mode="edge").cumsum(axis=axis)
        size = a.shape[axis]
        high = np.take(total, range(2 * radius + 1, 2 * radius + 1 + size), axis=axis)
        a = (high - np.take(total, range(size), axis=axis)) / (2 * radius + 1)
    return a


def save_map(linear, name):
    """Neon halo, highlight roll-off and the black/red/silver palette, saved as an sRGB JPEG."""
    linear = np.nan_to_num(np.clip(linear.astype(np.float64), 0, 8))
    hot = np.clip(linear[..., 0] - linear[..., 1] - 0.3, 0, 1)
    halo = box_blur(box_blur(hot, 3), 3) * 0.22 + box_blur(box_blur(hot, 10), 10) * 0.14
    linear = linear + halo[..., None] * np.array(RED)
    linear = np.where(linear > 0.8, 0.8 + 0.2 * (1 - np.exp(-(linear - 0.8) / 0.35)), linear)
    srgb = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * np.maximum(linear, 0.0031308) ** (1 / 2.4) - 0.055)
    # Never violet or pink: green does not exceed red, blue does not exceed green.
    srgb[..., 1] = np.minimum(srgb[..., 1], srgb[..., 0])
    srgb[..., 2] = np.minimum(srgb[..., 2], srgb[..., 1] * 1.04)
    height, width = srgb.shape[:2]
    image = bpy.data.images.new(f"{name} out", width, height)
    rgba = np.ones((height, width, 4), np.float32)
    rgba[..., :3] = np.clip(srgb, 0, 1)
    image.pixels.foreach_set(rgba.ravel())
    BAKED.mkdir(exist_ok=True)
    image.filepath_raw = str(BAKED / f"{name}.jpg")
    image.file_format = "JPEG"
    image.save(quality=90)


# ---------------------------------------------------------------- GLB

def write_glb(name, groups, atlases):
    """groups: material key -> list of (mesh, placement, mirrored under the floor)."""
    data = bytearray()
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"name": name, "mesh": 0}], "meshes": [{"primitives": []}], "materials": [],
           "bufferViews": [], "accessors": [], "images": [], "textures": [],
           "samplers": [{"wrapS": wrap, "wrapT": 33071, "minFilter": 9987, "magFilter": 9729}
                        for wrap in (33071, 10497)],
           "extensionsUsed": ["KHR_materials_emissive_strength"]}

    def view(payload, target=None):
        data.extend(b"\x00" * (-len(data) % 4))
        entry = {"buffer": 0, "byteOffset": len(data), "byteLength": len(payload)}
        if target:
            entry["target"] = target
        data.extend(payload)
        doc["bufferViews"].append(entry)
        return len(doc["bufferViews"]) - 1

    def accessor(array, bounds=False):
        array = array.astype("<f4")
        entry = {"bufferView": view(array.tobytes(), 34962), "componentType": 5126,
                 "count": len(array), "type": f"VEC{array.shape[1]}"}
        if bounds:
            entry["min"] = array.min(axis=0).tolist()
            entry["max"] = array.max(axis=0).tolist()
        doc["accessors"].append(entry)
        return len(doc["accessors"]) - 1

    for key, items in groups.items():
        positions, uvs = [], []
        for mesh, placement, mirrored in items:
            verts = [placement(v) for v in mesh.verts]
            for tri, uv in zip(mesh.tris, mesh.uvs):
                # Nothing higher than this can be seen reflected from the side camera.
                if mirrored and min(verts[i].z for i in tri) > 6:
                    continue
                for corner in (0, 2, 1) if mirrored else (0, 1, 2):
                    v = verts[tri[corner]]
                    positions.append((-v.x, -v.z if mirrored else v.z, v.y))
                    if uv:
                        uvs.append((uv[corner][0], 1 - uv[corner][1]))
        positions = np.array(positions)
        triangles = positions.reshape(-1, 3, 3)
        normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        length = np.linalg.norm(normals, axis=1)
        keep = np.repeat(length > 1e-9, 3)
        normals = np.repeat(normals / np.maximum(length, 1e-9)[:, None], 3, axis=0)
        attributes = {"POSITION": accessor(positions[keep], bounds=True), "NORMAL": accessor(normals[keep])}
        # Black metal reflects nothing, so the stage lights cannot grey it: all colour is the baked emissive.
        material = {"name": key, "pbrMetallicRoughness": {"baseColorFactor": [0, 0, 0, 1], "metallicFactor": 1,
                                                          "roughnessFactor": 1}}
        if key == "Wolx neon":
            material["emissiveFactor"] = list(RED)
            material["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": 2.0}}
        elif key != "Wolx night":
            atlas = atlases[key]
            attributes["TEXCOORD_0"] = accessor(np.array(uvs)[keep])
            payload = (BAKED / f"{key}.jpg").read_bytes()
            doc["images"].append({"name": key, "mimeType": "image/jpeg", "bufferView": view(payload)})
            doc["textures"].append({"sampler": int(key == "floor"), "source": len(doc["images"]) - 1})
            material.update(name=f"Wolx {key}", emissiveFactor=[1, 1, 1],
                            emissiveTexture={"index": len(doc["textures"]) - 1},
                            extensions={"KHR_materials_emissive_strength": {"emissiveStrength": atlas.strength}})
            if key == "floor":
                material["pbrMetallicRoughness"]["baseColorFactor"] = [0, 0, 0, 0.64]
                material["alphaMode"] = "BLEND"
        doc["materials"].append(material)
        doc["meshes"][0]["primitives"].append({"attributes": attributes, "material": len(doc["materials"]) - 1})
    data.extend(b"\x00" * (-len(data) % 4))
    doc["buffers"] = [{"byteLength": len(data)}]
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    with (MODELS / f"{name}.glb").open("wb") as output:
        output.write(struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data)))
        output.write(struct.pack("<I4s", len(header), b"JSON") + header)
        output.write(struct.pack("<I4s", len(data), b"BIN\x00") + data)
    count = sum(doc["accessors"][p["attributes"]["POSITION"]]["count"] for p in doc["meshes"][0]["primitives"]) // 3
    print(f"{name}.glb: {count} triangles, {(MODELS / f'{name}.glb').stat().st_size:,} bytes")


# ---------------------------------------------------------------- level

def place(offset=(0, 0, 0), scale=1.0, pivot=(0, 0, 0)):
    offset, pivot = Vector(offset), Vector(pivot)
    return lambda v: (v - pivot) * scale + offset


def build():
    ribs = Atlas("ribs", (1024, 1024), rib_shader, 1.2)
    rocks = Atlas("rocks", (1024, 1024), rock_shader, 1.15, smart=True)
    roof = Atlas("roof", (1024, 512), ceiling_shader, 1.0, smart=True)
    teeth = Atlas("fangs", (512, 512), fang_shader, 0.95, smart=True)
    floor = Atlas("floor", (1024, 1024), floor_shader, 1.35)
    leaves = Atlas("valve", (512, 1024), rock_shader, 1.15, smart=True)
    walls = [Atlas(f"wall-{i}", (1024, 512), wall_shader, 0.85) for i in range(4)]
    groups, gate_groups = {}, {}

    def put(key, mesh, placement=None, reflect=True, into=groups):
        if mesh.tris:
            # The mirrored copy under the translucent floor is the floor reflection.
            for mirrored in (False, True)[:1 + reflect]:
                into.setdefault(key, []).append((mesh, placement or place(), mirrored))

    # Rib variants: baked once on the canonical sweep, instanced along the corridor.
    variants = []
    for i, (path, widths) in enumerate(rib_paths()):
        foot = Vector((i * 14.0, 27.6, 0))
        body, neon = sweep([foot + Vector(p) for p in path], widths, i, 70 + i, cracks=4 if i < 2 else 2,
                           rim_radius=0.036 if i < 2 else 0.05)
        ribs.add(body, neon, strip=float(i))
        variants.append((body, neon, foot))

    def rib(variant, x, depth, scale):
        body, neon, foot = variants[variant]
        placement = place((x, depth, 0), scale, foot)
        put("ribs", body, placement)
        put("Wolx neon", neon, placement)

    def swept(path, widths, strip, seed, **options):
        body, neon = sweep(path, widths, strip, seed, **options)
        put("ribs", body)
        put("Wolx neon", neon)

    for n, x in enumerate((21.2, 25.3, 29.4, 39.6, 44.0, 48.6, 53.1)):
        rib((0, 1, 0, 2, 1, 0, 1)[n], x, 27.5, (1.0, 1.05, 0.95)[n % 3])
    # A second, smaller row deeper in gives the tunnel its repetition.
    for n, x in enumerate((19.6, 23.5, 27.6, 31.8, 38.0, 42.2, 46.6, 51.0, 55.4, 62.5)):
        rib((1, 0, 1)[n % 3], x, 28.45, 0.6 + 0.05 * (n % 2))

    # Throat: gums along the fang roots and a thick tendon rising to the roof.
    swept([(5.2, 25.7, 4.9), (8.0, 25.35, 6.5), (10.8, 25.3, 6.75), (13.8, 25.45, 6.45), (17.0, 25.9, 5.7),
           (20.8, 26.9, 4.2)], [1.2, 1.7, 1.5, 1.15, 0.8], 1, 81, rim_radius=0.045, cracks=2)
    swept([(5.4, 25.6, 0.35), (8.2, 25.2, 0.25), (11.5, 25.25, 0.22), (15.0, 25.7, 0.12), (18.8, 26.6, -0.1)],
          [0.9, 1.15, 0.9, 0.6, 0.2], 0, 82, inner=-1, rim_radius=0.035, cracks=0)
    for n, (dx, depth, width) in enumerate(((0, 26.7, 1.35), (0.9, 26.2, 0.75), (-0.8, 27.1, 0.9))):
        swept([(17.2 + dx * 1.8, depth + 0.6, -0.2), (19.3 + dx, depth + 0.3, 1.4), (20.7 + dx * 0.4, depth, 3.8),
               (22.4 - dx * 0.2, depth - 0.8, 6.4), (24.8 - dx, depth - 1.9, 8.8), (27.0 - dx, depth - 2.6, 10.2)],
              [width * 1.5, width * 1.1, width * 0.75, width * 0.85, width * 0.5], 1, 83 + n,
              cracks=1, rim_radius=0.024)

    for n, (x, width) in enumerate(((2.6, 2.4), (4.6, 1.5))):
        swept([(x - 1.2, 26.4 - n, -0.3), (x + 0.4, 26.2 - n, 2.0), (x, 25.9 - n, 4.5), (x + 0.9, 25.3 - n, 7.0),
               (x + 3.2, 24.4 - n, 9.6)], [width * 1.4, width, width * 0.8, width * 0.7, width * 0.3], n, 86 + n,
              cracks=3, rim_radius=0.03)

    # Gate frames: twisted bands around a pointed oval behind the lane, roots spreading over the floor.
    for index, x in enumerate((36, 59)):
        for layer, (grow, depth, width) in enumerate(((1.0, 24.4, 0.95), (1.32, 25.3, 0.85), (1.7, 26.4, 0.7))):
            for side in (-1, 1):
                points = [(x + side * dx * grow, depth - 0.1 * z, z * (1 + (grow - 1) * 0.55)) for dx, z in
                          ((1.55, -0.2), (1.35, 0.6), (1.85, 1.7), (2.05, 2.9), (1.6, 4.1), (0.7, 5.05),
                           (-0.25, 5.65))]
                swept(points, [width * 1.5, width * 0.85, width, width * 0.8, width * 0.15], layer % 2,
                      90 + index * 10 + layer * 2 + side, inner=-side, rim_radius=0.034 - 0.006 * layer, cracks=2)
        for side in (-1, 1):
            swept([(x + side * 1.5, 24.7, 0.9), (x + side * 2.6, 25.0, 0.35), (x + side * 4.1, 25.4, 0.05)],
                  [0.9, 0.55, 0.08], 0, 130 + side, inner=-side, rim_radius=0.018, cracks=0)

    # Heart chamber: concentric ribbed vault centred on the heart, and its arteries.
    for layer, (radius, depth, width) in enumerate(((6.4, 28.5, 0.95), (9.2, 27.7, 1.25), (12.6, 26.6, 1.7))):
        for side in (-1, 1):
            points = []
            for k in range(7):
                angle, wobble = radians(-6 + k * 15.8), 1.04 if k % 2 else 0.97
                points.append((78 + side * radius * cos(angle) * wobble, depth - 0.25 * k * layer,
                               0.6 + radius * sin(angle) * 0.88))
            swept(points, [width * 1.5, width, width * 0.85, width * 0.55, width * 0.25], layer % 2,
                  140 + layer * 2 + side, inner=side, rim_radius=0.03 + 0.008 * layer, cracks=3)
    for n, (path, width) in enumerate((
            ([(69.5, 24.3, 11.2), (72.4, 23.8, 9.0), (73.6, 24.2, 6.7), (75.6, 23.9, 5.7), (76.9, 23.5, 2.8)], 1.0),
            ([(78.9, 25.0, 11.8), (77.7, 24.6, 9.2), (78.5, 24.4, 6.8), (77.9, 24.0, 5.0), (78.1, 23.8, 2.5)], 1.25),
            ([(87.0, 24.2, 11.0), (83.6, 24.0, 9.3), (82.6, 24.4, 6.4), (80.4, 24.0, 5.5), (79.1, 23.5, 2.7)], 0.9),
            ([(81.8, 25.8, 11.6), (81.0, 25.5, 8.2), (82.2, 25.8, 5.4), (81.3, 25.3, 3.2)], 0.65),
            ([(73.8, 26.0, 11.4), (74.6, 25.6, 8.4), (73.2, 25.8, 5.6), (74.8, 25.2, 3.0)], 0.6))):
        swept(path, [width * 1.5, width, width * 0.9, width * 0.6, width * 0.3], 2, 160 + n, rim_radius=0.028,
              cracks=3, jitter=0.2)

    kit = rock_kit()
    for i, (name, (body, neon)) in enumerate(kit.items()):
        rocks.add(body, neon, (0, 20, 0) if name == "jaw" else (i * 9.0, 0, 0))

    def rock(name, position, scale=1.0, reflect=True):
        body, neon = kit[name]
        put("rocks", body, place(position, scale), reflect)
        put("Wolx neon", neon, place(position, scale), reflect)

    rock("jaw", (0, 0, 0))
    rng = Random(7)
    for x in (22.3, 26.2, 30.2, 40.8, 45.3, 49.8, 54.2):
        rock(f"spikes{rng.randrange(2)}", (x - rng.uniform(0.6, 1.2), 27.0 + rng.uniform(-0.2, 0.2), 0),
             rng.uniform(0.85, 1.1))
    for x, scale in ((17.6, 1.0), (33.4, 1.1), (38.6, 0.9), (56.4, 0.9), (62.0, 1.15), (65.8, 0.9),
                     (90.2, 1.25), (94.0, 1.0)):
        rock(f"spikes{rng.randrange(2)}", (x, 26.3, 0), scale)
    x = 2.5
    while x < 93:
        calm = 70 < x < 86
        rock(f"ridge{rng.randrange(2)}", (x, 27.9, 0), rng.uniform(0.35, 0.5) if calm else rng.uniform(0.6, 1.0))
        x += rng.uniform(3.2, 5.0)
    x = 5.0
    while x < 92:
        rock(f"fore{rng.randrange(3)}", (x, rng.uniform(16.9, 17.8), -0.02), rng.uniform(0.85, 1.0), False)
        x += rng.uniform(2.7, 4.3)

    module, width = ceiling()
    roof.add(module)
    for i in range(6):
        # The throat has its own gums and the heart chamber its vault, so the roof stays higher over them.
        put("roof", module, place((LEFT + i * width, 0, 1.3 if i in (0, 4, 5) else 0.0)))

    jaws = fangs()
    teeth.add(jaws)
    put("fangs", jaws)
    put("Wolx neon", tube([(5.6, 24.5, 5.35), (8.3, 24.45, 6.2), (10.8, 24.45, 6.35), (14.0, 24.55, 6.02),
                           (17.4, 25.0, 5.2)], [0.015, 0.04, 0.035, 0.008]))

    segment = (RIGHT - LEFT) / 8
    slab = Mesh()
    corners = [slab.vert((x, y, 0)) for x, y in ((LEFT, FRONT), (LEFT + segment, FRONT),
                                                 (LEFT + segment, BACK), (LEFT, BACK))]
    for tri, uv in (((0, 1, 2), ((0, 0), (1, 0), (1, 1))), ((0, 2, 3), ((0, 0), (1, 1), (0, 1)))):
        slab.tri(*(corners[i] for i in tri), uv=uv)
    floor.add(slab)
    for i in range(8):
        put("floor", slab, place((i * segment, 0, 0)), False)
    # Far wall: a low-relief faceted sheet in four panels that carries the painted depth.
    bounds = (LEFT, *SEAMS, RIGHT)
    rng = Random(61)
    xs = [LEFT]
    for left, right in zip(bounds, bounds[1:]):
        count = ceil((right - left) / 1.9)
        xs += [left + (right - left) * (k + 1) / count for k in range(count)]
    zs = [-0.05, 1.3, 2.8, 4.4, 6.1, 7.8, 9.6, 11.4, WALL_TOP]
    points = {}
    for i, x in enumerate(xs):
        for k, z in enumerate(zs):
            free_x = min(abs(x - b) for b in bounds) > 0.01
            free_z = 0 < k < len(zs) - 1
            points[i, k] = Vector((x + rng.uniform(-0.65, 0.65) * free_x,
                                   28.85 + rng.uniform(-0.32, 0.32), z + rng.uniform(-0.6, 0.6) * free_z))
    for atlas, left, right in zip(walls, bounds, bounds[1:]):
        sheet = Mesh()
        for i, (a, b) in enumerate(zip(xs, xs[1:])):
            if not left <= (a + b) / 2 < right:
                continue
            for k in range(len(zs) - 1):
                quad = [points[i, k], points[i + 1, k], points[i + 1, k + 1], points[i, k + 1]]
                for tri in (((0, 1, 2), (0, 2, 3)) if (i + k) % 2 else ((0, 1, 3), (1, 2, 3))):
                    indices = [sheet.vert(quad[v]) for v in tri]
                    uv = tuple((min(1, max(0, (quad[v].x - left) / (right - left))),
                                min(1, max(0, quad[v].z / WALL_TOP))) for v in tri)
                    sheet.tri(*indices, uv=uv, outward=(quad[0].x, 40, quad[0].z))
        atlas.add(sheet)
        put(atlas.name, sheet)

    # Black shell around the set, so no sky shows behind, below or past the ends.
    shell = Mesh()
    for x0, x1, y0, y1 in ((LEFT - 0.1, RIGHT + 0.1, 29.5, 29.5), (LEFT - 0.1, LEFT - 0.1, 24.5, 29.5),
                           (RIGHT + 0.1, RIGHT + 0.1, 24.5, 29.5)):
        quad = [Vector(p) for p in ((x0, y0, -15), (x1, y1, -15), (x1, y1, 28), (x0, y0, 28))]
        ids = [shell.vert(p) for p in quad]
        center = sum(quad, Vector()) / 4
        away = center + (center - Vector((48, 15, 3))) * 0.2
        shell.tri(ids[0], ids[1], ids[2], outward=away)
        shell.tri(ids[0], ids[2], ids[3], outward=away)
    put("Wolx night", shell, reflect=False)

    gate_body, gate_neon = valve()
    leaves.add(gate_body, gate_neon)
    put("valve", gate_body, reflect=False, into=gate_groups)
    put("Wolx neon", gate_neon, reflect=False, into=gate_groups)

    atlases = [ribs, rocks, roof, teeth, floor, leaves, *walls]
    for atlas in atlases:
        if atlas.smart:
            atlas.unwrap()
    if not EXPORT_ONLY:
        only = [name for arg in sys.argv if arg.startswith("--only=") for name in arg[7:].split(",")]
        for atlas in atlases:
            if not only or atlas.name in only:
                atlas.bake()
                print("baked", atlas.name, flush=True)
    by_name = {atlas.name: atlas for atlas in atlases}
    write_glb("interior", groups, by_name)
    write_glb("gate", gate_groups, by_name)


def setup():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12 if DRAFT else 64
    scene.cycles.seed = 1
    preferences = bpy.context.preferences.addons["cycles"].preferences
    try:
        preferences.compute_device_type = "METAL"
        preferences.get_devices()
        for device in preferences.devices:
            device.use = True
        scene.cycles.device = "GPU"
    except TypeError:
        scene.cycles.device = "CPU"
    scene.world = bpy.data.worlds.new("black")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)


if __name__ == "__main__":
    wipe()
    setup()
    build()
