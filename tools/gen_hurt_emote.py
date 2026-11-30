#!/usr/bin/env python3
"""Genera assets/asset-packs/hurt/Hurt_emote.glb: reacción corta de daño (~0,42 s).

Python puro (sin Blender). Usa un *_Native_emote.glb como plantilla de esqueleto:
pose base = último frame de su clip (de pie, como entra en idle) y sobre ella
rota torso/cabeza hacia atrás y abre los brazos, con vuelta a reposo.
Las rotaciones se definen en espacio de mundo (ejes del personaje deducidos del
esqueleto) y se pasan al espacio local de cada hueso: no dependen de los ejes del rig.

Uso: python3 tools/gen_hurt_emote.py [plantilla.glb] [salida.glb]
"""
import json, math, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = sys.argv[1] if len(sys.argv) > 1 else f'{ROOT}/assets/asset-packs/land_native/Land_Native_emote.glb'
OUT = sys.argv[2] if len(sys.argv) > 2 else f'{ROOT}/assets/asset-packs/hurt/Hurt_emote.glb'

# (tiempo, peso del golpe): latigazo rápido, aguanta y vuelve a reposo
KEYS = [(0.0, 0.0), (0.07, 1.0), (0.16, 0.85), (0.28, 0.35), (0.42, 0.0)]
# rotaciones en el pico: pitch = parte alta hacia atrás; out = brazo hacia fuera/arriba
POSE = [
    ('Avatar_Spine', 'pitch', 8),
    ('Avatar_Spine1', 'pitch', 10),
    ('Avatar_Spine2', 'pitch', 10),
    ('Avatar_Neck', 'pitch', 8),
    ('Avatar_Head', 'pitch', 14),
    ('Avatar_LeftArm', 'out', 35),
    ('Avatar_RightArm', 'out', 35),
    ('Avatar_LeftForeArm', 'out', 20),
    ('Avatar_RightForeArm', 'out', 20),
]

# ── cuaterniones [x, y, z, w] ──
def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return [aw*bx + ax*bw + ay*bz - az*by, aw*by - ax*bz + ay*bw + az*bx,
            aw*bz + ax*by - ay*bx + az*bw, aw*bw - ax*bx - ay*by - az*bz]
def qinv(q): return [-q[0], -q[1], -q[2], q[3]]
def qnorm(q):
    m = math.sqrt(sum(c*c for c in q)) or 1
    return [c/m for c in q]
def qaxis(axis, deg):
    s = math.sin(math.radians(deg) / 2)
    return [axis[0]*s, axis[1]*s, axis[2]*s, math.cos(math.radians(deg) / 2)]
def qrot(q, v): return qmul(qmul(q, [*v, 0]), qinv(q))[:3]
def sub(a, b): return [x - y for x, y in zip(a, b)]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def dot(a, b): return sum(x*y for x, y in zip(a, b))
def unit(v):
    m = math.sqrt(dot(v, v)) or 1
    return [c/m for c in v]

# ── leer plantilla ──
raw = open(TEMPLATE, 'rb').read()
clen = struct.unpack('<I', raw[12:16])[0]
g = json.loads(raw[20:20 + clen])
bin_off = 20 + clen + 8
blen = struct.unpack('<I', raw[20 + clen:24 + clen])[0]
binry = bytearray(raw[bin_off:bin_off + blen])
nodes = g['nodes']
name2i = {n.get('name'): i for i, n in enumerate(nodes)}
parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}

def acc_last(ai):
    acc = g['accessors'][ai]; bv = g['bufferViews'][acc['bufferView']]
    n = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[acc['type']]
    off = bin_off + bv.get('byteOffset', 0) + acc.get('byteOffset', 0) + (acc['count'] - 1) * 4 * n
    return list(struct.unpack_from('<' + 'f'*n, raw, off))

# pose base: valores por defecto de los nodos + último frame del clip de la plantilla
rot = {i: n.get('rotation', [0, 0, 0, 1]) for i, n in enumerate(nodes)}
pos = {i: n.get('translation', [0, 0, 0]) for i, n in enumerate(nodes)}
scl = {i: n.get('scale', [1, 1, 1]) for i, n in enumerate(nodes)}
anim = g['animations'][0]
animated = set()
for ch in anim['channels']:
    i = ch['target']['node']; path = ch['target']['path']
    v = acc_last(anim['samplers'][ch['sampler']]['output'])
    if path == 'rotation': rot[i] = qnorm(v)
    elif path == 'translation': pos[i] = v
    else: continue
    animated.add((i, path))
missing = [b for b, _, _ in POSE if (name2i.get(b), 'rotation') not in animated]
if missing: sys.exit(f'la plantilla no anima {missing}')

def world(i, r):
    """(rotación, posición) de mundo del nodo i con las rotaciones locales r."""
    if i not in parent: return r[i], pos[i]
    pr, pp = world(parent[i], r)
    s = scl[parent[i]]
    return qmul(pr, r[i]), [a + b for a, b in zip(pp, qrot(pr, [pos[i][k]*s[k] for k in range(3)]))]
def wpos(name, r): return world(name2i[name], r)[1]

up = unit(sub(wpos('Avatar_Head', rot), wpos('Avatar_Hips', rot)))
fwd = sub(wpos('Avatar_LeftToeBase', rot), wpos('Avatar_LeftFoot', rot))
fwd = unit(sub(fwd, [c*dot(fwd, up) for c in up]))
left = unit(sub(wpos('Avatar_LeftArm', rot), wpos('Avatar_RightArm', rot)))

def bone_delta(name, kind, deg):
    """Rotación de mundo; el signo se elige para que vaya hacia atrás / hacia arriba."""
    if kind == 'pitch':
        q = qaxis(unit(cross(fwd, up)), deg)
        return q if dot(qrot(q, up), fwd) < 0 else qaxis(unit(cross(fwd, up)), -deg)
    side = left if 'Left' in name else [-c for c in left]
    q = qaxis(fwd, deg)
    return q if dot(qrot(q, side), up) > 0 else qaxis(fwd, -deg)

def pose_at(w):
    """Rotaciones locales con peso w; de padre a hijo (POSE está ordenado así)."""
    r = dict(rot)
    for name, kind, deg in POSE:
        i = name2i[name]
        pr = world(parent[i], r)[0]
        r[i] = qnorm(qmul(qmul(qinv(pr), bone_delta(name, kind, deg * w)), qmul(pr, r[i])))
    return r

frames = [pose_at(w) for _, w in KEYS]

# ── animación nueva (el clip de la plantilla queda sin referenciar) ──
while len(binry) % 4: binry.append(0)
def add_data(data, count, typ, vmin=None, vmax=None):
    off = len(binry); binry.extend(data)
    while len(binry) % 4: binry.append(0)
    g['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data)})
    a = {'bufferView': len(g['bufferViews']) - 1, 'componentType': 5126, 'count': count, 'type': typ}
    if vmin is not None: a['min'] = vmin; a['max'] = vmax
    g['accessors'].append(a)
    return len(g['accessors']) - 1

times = [t for t, _ in KEYS]
t_acc = add_data(struct.pack(f'<{len(times)}f', *times), len(times), 'SCALAR', [0.0], [times[-1]])
channels, samplers = [], []
for i, path in sorted(animated):
    if path == 'rotation':
        seq = [frames[0][i]]
        for f in frames[1:]:
            seq.append([-c for c in f[i]] if dot(seq[-1], f[i]) < 0 else f[i])
        out = add_data(b''.join(struct.pack('<4f', *q) for q in seq), len(seq), 'VEC4')
    else:
        out = add_data(struct.pack('<3f', *pos[i]) * len(KEYS), len(KEYS), 'VEC3')
    samplers.append({'input': t_acc, 'output': out, 'interpolation': 'LINEAR'})
    channels.append({'sampler': len(samplers) - 1, 'target': {'node': i, 'path': path}})
g['animations'] = [{'name': 'Hurt', 'channels': channels, 'samplers': samplers}]
g['buffers'][0]['byteLength'] = len(binry)

jb = json.dumps(g, separators=(',', ':')).encode()
while len(jb) % 4: jb += b' '
out = struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(jb) + 8 + len(binry))
out += struct.pack('<I4s', len(jb), b'JSON') + jb
out += struct.pack('<I4s', len(binry), b'BIN\x00') + bytes(binry)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'wb').write(out)

h0, h1 = wpos('Avatar_Head', frames[0]), wpos('Avatar_Head', frames[1])
l0, l1 = wpos('Avatar_LeftHand', frames[0]), wpos('Avatar_LeftHand', frames[1])
print(f'OK {len(channels)} canales, {len(KEYS)} keys, {times[-1]:.2f}s, {len(out)} bytes -> {OUT}')
print(f'  pico: cabeza Δadelante={dot(sub(h1, h0), fwd):+.3f} (u. rig), mano izq Δarriba={dot(sub(l1, l0), up):+.3f} Δfuera={dot(sub(l1, l0), left):+.3f}')
