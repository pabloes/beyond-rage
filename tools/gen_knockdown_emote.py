#!/usr/bin/env python3
"""Genera assets/asset-packs/knockdown/Knockdown_emote.glb: derribo al perder una vida (~1,7 s).

Python puro (sin Blender), misma técnica que tools/gen_hurt_emote.py: plantilla
*_Native_emote.glb, pose base = último frame de su clip, rotaciones en espacio de mundo
pasadas al espacio local de cada hueso. Además baja la cadera (traslación de Avatar_Hips)
para que el cuerpo toque el suelo: latigazo → caída de espaldas → tumbado → sentarse →
cuclillas → de pie.

Uso: python3 tools/gen_knockdown_emote.py [plantilla.glb] [salida.glb]
"""
import json, math, os, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = sys.argv[1] if len(sys.argv) > 1 else f'{ROOT}/assets/asset-packs/land_native/Land_Native_emote.glb'
OUT = sys.argv[2] if len(sys.argv) > 2 else f'{ROOT}/assets/asset-packs/knockdown/Knockdown_emote.glb'

LIE_H = 0.13  # altura de la cadera tumbado/sentado (m)
# orden de aplicación: de padre a hijo
BONES = ['Avatar_Hips', 'Avatar_Spine', 'Avatar_Spine1', 'Avatar_Spine2', 'Avatar_Neck', 'Avatar_Head',
         'Avatar_LeftArm', 'Avatar_RightArm', 'Avatar_LeftForeArm', 'Avatar_RightForeArm',
         'Avatar_LeftUpLeg', 'Avatar_RightUpLeg', 'Avatar_LeftLeg', 'Avatar_RightLeg']
ARMS = ('Arm', 'ForeArm')

def P(hips=0, spine=0, head=0, arm=0, fore=0, thigh=0, knee=0):
    """pitch > 0 = parte alta hacia atrás (en piernas: muslo adelante); arm/fore = abrir hacia fuera."""
    return {'Avatar_Hips': hips, 'Avatar_Spine': spine, 'Avatar_Spine1': spine, 'Avatar_Spine2': spine,
            'Avatar_Neck': head * 0.5, 'Avatar_Head': head,
            'Avatar_LeftArm': arm, 'Avatar_RightArm': arm, 'Avatar_LeftForeArm': fore, 'Avatar_RightForeArm': fore,
            'Avatar_LeftUpLeg': thigh, 'Avatar_RightUpLeg': thigh, 'Avatar_LeftLeg': knee, 'Avatar_RightLeg': knee}

# (tiempo, fracción de bajada de cadera 0=de pie 1=suelo, pose)
KEYS = [
    (0.00, 0.00, P()),
    (0.08, 0.00, P(spine=10, head=14, arm=35, fore=20)),                               # latigazo atrás
    (0.30, 0.50, P(hips=45, spine=8, head=-10, arm=55, fore=20, thigh=25, knee=-40)),  # cayendo de espaldas
    (0.48, 1.00, P(hips=88, head=-15, arm=70, fore=10, thigh=10, knee=-10)),           # impacto
    (0.62, 1.00, P(hips=85, head=-5, arm=70, fore=15, thigh=15, knee=-20)),            # asentarse
    (1.00, 1.00, P(hips=86, head=-6, arm=68, fore=15, thigh=15, knee=-20)),            # tumbado
    (1.22, 1.00, P(hips=10, spine=-10, head=-10, arm=25, fore=10, thigh=120, knee=-96)),  # sentarse
    (1.42, 0.58, P(hips=-15, spine=-15, head=-5, arm=15, fore=5, thigh=95, knee=-120)),  # cuclillas
    (1.70, 0.00, P()),                                                                 # de pie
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
def add(a, b): return [x + y for x, y in zip(a, b)]
def mul(v, k): return [c*k for c in v]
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
node_count, skins = len(nodes), json.dumps(g.get('skins'))
name2i = {n.get('name'): i for i, n in enumerate(nodes)}
parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}

def acc_last(ai):
    acc = g['accessors'][ai]; bv = g['bufferViews'][acc['bufferView']]
    n = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[acc['type']]
    off = bin_off + bv.get('byteOffset', 0) + acc.get('byteOffset', 0) + (acc['count'] - 1) * 4 * n
    return list(struct.unpack_from('<' + 'f'*n, raw, off))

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
HIPS = name2i['Avatar_Hips']
missing = [b for b in BONES if (name2i.get(b), 'rotation') not in animated]
if (HIPS, 'translation') not in animated: missing.append('Avatar_Hips/translation')
if missing: sys.exit(f'la plantilla no anima {missing}')

def world(i, r, p=pos):
    """(rotación, posición, escala) de mundo del nodo i; la escala se acumula (Armature ×0,01)."""
    if i not in parent: return r[i], p[i], scl[i]
    pr, pp, ps = world(parent[i], r, p)
    return qmul(pr, r[i]), add(pp, qrot(pr, [p[i][k]*ps[k] for k in range(3)])), [ps[k]*scl[i][k] for k in range(3)]
def wpos(name, r, p=pos): return world(name2i[name], r, p)[1]

up = unit(sub(wpos('Avatar_Head', rot), wpos('Avatar_Hips', rot)))
fwd = sub(wpos('Avatar_LeftToeBase', rot), wpos('Avatar_LeftFoot', rot))
fwd = unit(sub(fwd, [c*dot(fwd, up) for c in up]))
left = unit(sub(wpos('Avatar_LeftArm', rot), wpos('Avatar_RightArm', rot)))
lat = unit(cross(fwd, up))
FEET = ['Avatar_LeftToeBase', 'Avatar_RightToeBase', 'Avatar_LeftFoot', 'Avatar_RightFoot']
ground = min(dot(wpos(b, rot), up) for b in FEET) - 0.03  # suela bajo el hueso del pie
stand_h = dot(wpos('Avatar_Hips', rot), up) - ground

def delta(name, deg):
    """Rotación de mundo: pitch con signo (>0 = arriba hacia atrás) o apertura del brazo (>0 = fuera/arriba)."""
    if name.endswith(ARMS):
        side = left if 'Left' in name else mul(left, -1)
        ax = fwd if dot(qrot(qaxis(fwd, 10), side), up) > 0 else mul(fwd, -1)
    else:
        ax = lat if dot(qrot(qaxis(lat, 10), up), fwd) < 0 else mul(lat, -1)
    return qaxis(ax, deg)

def pose_at(drop, pose):
    r, p = dict(rot), dict(pos)
    hq = delta('Avatar_Hips', pose['Avatar_Hips'])
    for name in BONES:
        i = name2i[name]
        d = delta(name, pose[name])
        if name.endswith(ARMS): d = qmul(qmul(hq, d), qinv(hq))  # brazos en el marco del cuerpo
        pr = world(parent[i], r)[0]
        r[i] = qnorm(qmul(qmul(qinv(pr), d), qmul(pr, r[i])))
    # bajar la cadera en vertical: delta de mundo → espacio local del padre (Armature)
    pr, _, ps = world(parent[HIPS], r)
    dl = qrot(qinv(pr), mul(up, -(stand_h - LIE_H) * drop))
    p[HIPS] = [pos[HIPS][k] + dl[k] / ps[k] for k in range(3)]
    return r, p

frames = [pose_at(d, pz) for _, d, pz in KEYS]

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

times = [t for t, _, _ in KEYS]
t_acc = add_data(struct.pack(f'<{len(times)}f', *times), len(times), 'SCALAR', [0.0], [times[-1]])
channels, samplers = [], []
for i, path in sorted(animated):
    if path == 'rotation':
        seq = [frames[0][0][i]]
        for r, _ in frames[1:]:
            seq.append([-c for c in r[i]] if dot(seq[-1], r[i]) < 0 else r[i])
        out = add_data(b''.join(struct.pack('<4f', *q) for q in seq), len(seq), 'VEC4')
    else:
        out = add_data(b''.join(struct.pack('<3f', *p[i]) for _, p in frames), len(frames), 'VEC3')
    samplers.append({'input': t_acc, 'output': out, 'interpolation': 'LINEAR'})
    channels.append({'sampler': len(samplers) - 1, 'target': {'node': i, 'path': path}})
g['animations'] = [{'name': 'Knockdown', 'channels': channels, 'samplers': samplers}]
g['buffers'][0]['byteLength'] = len(binry)

jb = json.dumps(g, separators=(',', ':')).encode()
while len(jb) % 4: jb += b' '
out = struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(jb) + 8 + len(binry))
out += struct.pack('<I4s', len(jb), b'JSON') + jb
out += struct.pack('<I4s', len(binry), b'BIN\x00') + bytes(binry)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'wb').write(out)

# ── validación: releer el GLB escrito ──
chk = open(OUT, 'rb').read()
magic, ver, total = struct.unpack('<4sII', chk[:12])
g2 = json.loads(chk[20:20 + struct.unpack('<I', chk[12:16])[0]])
assert magic == b'glTF' and ver == 2 and total == len(chk), 'cabecera'
assert len(g2['nodes']) == node_count and json.dumps(g2.get('skins')) == skins, 'nodos/skin distintos a la plantilla'
assert all(g2['accessors'][s['input']]['count'] == g2['accessors'][s['output']]['count'] for s in g2['animations'][0]['samplers'])
print(f'OK {len(channels)} canales, {len(KEYS)} keys, {times[-1]:.2f}s, {len(out)} bytes -> {OUT}')
print(f'  glTF v2, {node_count} nodos y skin iguales a la plantilla; cadera de pie {stand_h:.2f} m')
PTS = ['Avatar_Hips', 'Avatar_Head', 'Avatar_LeftHand', 'Avatar_RightHand', 'Avatar_LeftLeg', 'Avatar_RightLeg'] + FEET
for (t, _, _), (r, p) in zip(KEYS, frames):
    hs = {b: dot(wpos(b, r, p), up) - ground for b in PTS}
    low = min(hs, key=hs.get)
    print(f'  t={t:.2f}s cadera {hs["Avatar_Hips"]:+.2f} m, cabeza {hs["Avatar_Head"]:+.2f} m, más bajo {low} {hs[low]:+.2f} m')
