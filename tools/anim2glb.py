#!/usr/bin/env python3
"""Convierte clips .anim nativos de unity-explorer en un _emote.glb DCL.
Usa el GLB de un emote oficial como plantilla de esqueleto y reemplaza la animación."""
import re, json, struct, zlib, sys, math

ANIM_DIR = sys.argv[1]
TEMPLATE = sys.argv[2]
OUT = sys.argv[3]
VARIANT = sys.argv[4] if len(sys.argv) > 4 else 'A'
PUNCH_GLB = sys.argv[5] if len(sys.argv) > 5 else None
FPS = 30
TIME_SCALE = 1.0

# ── 1. parsear un .anim: curvas de cuaternión y posición con path hasheado ──
def parse_anim(path):
    s = open(path).read()
    stop = float(re.search(r'm_StopTime: ([0-9.eE+-]+)', s).group(1))

    def section(name, nxt):
        i = s.find(name); j = s.find(nxt, i)
        return s[i:j]

    def parse_curves(text, vec4):
        # bloques "- curve:" ... "path: NNN"
        out = {}
        blocks = re.split(r'\n  - curve:\n', text)[1:]
        for b in blocks:
            pm = re.search(r'\n    path: (\S+)', b)
            if not pm: continue
            h = pm.group(1)  # el path en texto es la clave
            keys = []
            for km in re.finditer(r'time: ([0-9.eE+-]+)\s*\n\s*value: \{x: ([0-9.eE+-]+), y: ([0-9.eE+-]+), z: ([0-9.eE+-]+)(?:, w: ([0-9.eE+-]+))?\}', b):
                t = float(km.group(1))
                v = [float(km.group(2)), float(km.group(3)), float(km.group(4))]
                if vec4: v.append(float(km.group(5)))
                keys.append((t, v))
            if keys: out[h] = keys
        return out

    rot = parse_curves(section('m_RotationCurves:', 'm_CompressedRotationCurves:'), True)
    pos = parse_curves(section('m_PositionCurves:', 'm_ScaleCurves:'), False)
    return {'stop': stop, 'rot': rot, 'pos': pos, 'paths': set(rot) | set(pos)}

def sample(keys, t):
    if t <= keys[0][0]: return keys[0][1]
    if t >= keys[-1][0]: return keys[-1][1]
    for i in range(len(keys) - 1):
        t0, v0 = keys[i]; t1, v1 = keys[i + 1]
        if t0 <= t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 0
            return [a + (b - a) * f for a, b in zip(v0, v1)]
    return keys[-1][1]

def norm_q(q):
    m = math.sqrt(sum(c * c for c in q)) or 1
    return [c / m for c in q]


def parse_gltf_anim(path):
    """Lee la animación 0 de un GLB → {node_name: {'rot': [(t,q)...], 'pos': [(t,v)...]}} en espacio glTF."""
    raw = open(path, 'rb').read()
    clen = struct.unpack('<I', raw[12:16])[0]
    gj = json.loads(raw[20:20 + clen])
    boff = 20 + clen + 8
    def acc_data(ai):
        acc = gj['accessors'][ai]
        bv = gj['bufferViews'][acc['bufferView']]
        off = boff + bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
        n = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[acc['type']]
        out = []
        for i in range(acc['count']):
            out.append(list(struct.unpack_from('<' + 'f' * n, raw, off + i * 4 * n)))
        return out
    anim = gj['animations'][0]
    res = {}
    for ch in anim['channels']:
        tgt = ch['target']
        name = gj['nodes'][tgt['node']].get('name', '')
        kind = {'rotation': 'rot', 'translation': 'pos'}.get(tgt['path'])
        if not kind: continue
        sam = anim['samplers'][ch['sampler']]
        times = [t[0] for t in acc_data(sam['input'])]
        vals = acc_data(sam['output'])
        res.setdefault(name, {})[kind] = list(zip(times, vals))
    return res

LOWER_BONES = {'Avatar_Hips', 'Avatar_LeftUpLeg', 'Avatar_LeftLeg', 'Avatar_LeftFoot', 'Avatar_LeftToeBase',
               'Avatar_RightUpLeg', 'Avatar_RightLeg', 'Avatar_RightFoot', 'Avatar_RightToeBase'}

# ── 2. componer la línea de tiempo ──
import os
MODE = os.environ.get('EMOTE_MODE', 'jump')
JOG_TIMESCALE = 8.0 / 6.5   # el clip Jog está autorado a 8 m/s; el héroe corre a 6.5
GLTF_SRC = None             # fuente glTF para el tren superior (runpunch)
if MODE == 'run':
    jog = parse_anim(f'{ANIM_DIR}/Jog.anim')
    cyc = 0.6666667 * JOG_TIMESCALE
    all_paths = jog['paths']
    SEGS = [(jog, i * cyc, cyc, 0.0) for i in range(4)]
    TOTAL = 4 * cyc
    TIME_SCALE = JOG_TIMESCALE
elif MODE == 'runpunch':
    jog = parse_anim(f'{ANIM_DIR}/Jog.anim')
    cyc = 0.6666667 * JOG_TIMESCALE
    all_paths = jog['paths']
    SEGS = [(jog, 0.0, cyc, 0.0)]
    TOTAL = cyc
    TIME_SCALE = JOG_TIMESCALE
    GLTF_SRC = parse_gltf_anim(PUNCH_GLB)
elif MODE == 'land':
    end = parse_anim(f'{ANIM_DIR}/Jump_End.anim')
    all_paths = end['paths']
    SEGS = [(end, 0.0, 0.2667, 0.0)]
    TOTAL = 0.2667
elif MODE == 'fall':
    fall = parse_anim(f'{ANIM_DIR}/Jump_Fall_Loop.anim')
    all_paths = fall['paths']
    SEGS = [(fall, 0.0, 0.6667, 0.0), (fall, 0.6667, 0.6667, 0.0)]
    TOTAL = 1.3333
else:
    start = parse_anim(f'{ANIM_DIR}/Jump_Start.anim')
    rise  = parse_anim(f'{ANIM_DIR}/Jump_Rise_Loop.anim')
    all_paths = start['paths'] | rise['paths']
    SEGS = [
        (start, 0.0, 0.2, 0.0),
        (rise, 0.2, 0.6667, 0.0),
    ]
    TOTAL = 0.8667
BLEND = 0.1  # mezcla al entrar en cada segmento

frames = [i / FPS for i in range(int(TOTAL * FPS) + 1)]

def value_at(kind, h, tg):
    cur = None; prev = None
    for clip, t0, dur, off in SEGS:
        if t0 <= tg <= t0 + dur + 1e-9:
            cur = (clip, t0, off); break
        if tg > t0 + dur: prev = (clip, t0, dur, off)
    if cur is None:
        clip, t0, dur, off = SEGS[-1]; cur = (clip, t0, off)
    clip, t0, off = cur
    keys = clip[kind].get(h)
    if not keys: return None
    v = sample(keys, off + (tg - t0) / TIME_SCALE)
    # blend corto con el segmento anterior
    if prev and tg - t0 < BLEND:
        pclip, pt0, pdur, poff = prev
        pkeys = pclip[kind].get(h)
        if pkeys:
            pv = sample(pkeys, poff + pdur / TIME_SCALE)
            f = (tg - t0) / BLEND
            if kind == 'rot' and sum(a * b for a, b in zip(pv, v)) < 0:
                pv = [-c for c in pv]
            v = [a + (b - a) * f for a, b in zip(pv, v)]
    return norm_q(v) if kind == 'rot' else v

# ── 3. conversión de ejes Unity → glTF ──
def conv_q(q):
    x, y, z, w = q
    if VARIANT == 'A': return [x, -y, -z, w]
    if VARIANT == 'B': return [-x, y, z, w]
    if VARIANT == 'C': return [x, y, z, w]
    return [-x, -y, z, w]
def conv_p(p):
    x, y, z = p
    if VARIANT in ('A', 'B'): return [-x, y, z]
    if VARIANT == 'C': return [x, y, z]
    return [x, y, -z]

# ── 4. GLB plantilla ──
raw = open(TEMPLATE, 'rb').read()
magic, ver, length = struct.unpack('<4sII', raw[:12])
clen, ctype = struct.unpack('<I4s', raw[12:20])
g = json.loads(raw[20:20 + clen])
bin_off = 20 + clen + 8
blen = struct.unpack('<I', raw[20 + clen:24 + clen])[0]
binry = bytearray(raw[bin_off:bin_off + blen])

name2node = {n.get('name'): i for i, n in enumerate(g['nodes'])}

# nodos animables presentes en la plantilla, por último segmento del path
targets = {}
for p in all_paths:
    leaf = p.split('/')[-1]
    if leaf in name2node:
        targets[p] = (leaf, name2node[leaf])

while len(binry) % 4: binry.append(0)

accessors = g['accessors']; views = g['bufferViews']
def add_data(data_bytes, comp_type, count, acc_type, vmin=None, vmax=None):
    off = len(binry)
    binry.extend(data_bytes)
    while len(binry) % 4: binry.append(0)
    views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data_bytes)})
    acc = {'bufferView': len(views) - 1, 'componentType': comp_type, 'count': count, 'type': acc_type}
    if vmin is not None: acc['min'] = vmin; acc['max'] = vmax
    accessors.append(acc)
    return len(accessors) - 1

times_bytes = b''.join(struct.pack('<f', t) for t in frames)
t_acc = add_data(times_bytes, 5126, len(frames), 'SCALAR', [0.0], [frames[-1]])

channels = []; samplers = []
n_rot = n_pos = 0
def gltf_value(name, kind, tg):
    keys = GLTF_SRC.get(name, {}).get(kind)
    if not keys: return None
    # normalizar: el punch (0.667s) se estira a TOTAL para ir al compás del ciclo de piernas
    src_dur = keys[-1][0] or 1
    v = sample(keys, (tg / TOTAL) * src_dur)
    return norm_q(v) if kind == 'rot' else v

for h, (leaf, node_i) in sorted(targets.items(), key=lambda kv: kv[1][0]):
    use_gltf = GLTF_SRC is not None and leaf not in LOWER_BONES and leaf in GLTF_SRC
    if use_gltf:
        rots = [gltf_value(leaf, 'rot', t) for t in frames]
        if all(r is not None for r in rots):
            fixed = [rots[0]]
            for q in rots[1:]:
                if sum(a * b for a, b in zip(fixed[-1], q)) < 0: q = [-c for c in q]
                fixed.append(q)
            data = b''.join(struct.pack('<4f', *q) for q in fixed)
            acc = add_data(data, 5126, len(fixed), 'VEC4')
            samplers.append({'input': t_acc, 'output': acc, 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node_i, 'path': 'rotation'}})
            n_rot += 1
        poss = [gltf_value(leaf, 'pos', t) for t in frames]
        if all(p is not None for p in poss):
            data = b''.join(struct.pack('<3f', *p) for p in poss)
            acc = add_data(data, 5126, len(poss), 'VEC3')
            samplers.append({'input': t_acc, 'output': acc, 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node_i, 'path': 'translation'}})
            n_pos += 1
        continue
    rots = [value_at('rot', h, t) for t in frames]
    if all(r is not None for r in rots):
        # continuidad de signo entre frames
        fixed = [conv_q(rots[0])]
        for q in rots[1:]:
            q = conv_q(q)
            if sum(a * b for a, b in zip(fixed[-1], q)) < 0: q = [-c for c in q]
            fixed.append(q)
        data = b''.join(struct.pack('<4f', *q) for q in fixed)
        acc = add_data(data, 5126, len(fixed), 'VEC4')
        samplers.append({'input': t_acc, 'output': acc, 'interpolation': 'LINEAR'})
        channels.append({'sampler': len(samplers) - 1, 'target': {'node': node_i, 'path': 'rotation'}})
        n_rot += 1
    poss = [value_at('pos', h, t) for t in frames]
    if all(p is not None for p in poss):
        data = b''.join(struct.pack('<3f', *conv_p(p)) for p in poss)
        acc = add_data(data, 5126, len(poss), 'VEC3')
        samplers.append({'input': t_acc, 'output': acc, 'interpolation': 'LINEAR'})
        channels.append({'sampler': len(samplers) - 1, 'target': {'node': node_i, 'path': 'translation'}})
        n_pos += 1

g['animations'] = [{'name': {'land':'LandNative','fall':'FallNative','run':'RunNative','runpunch':'RunPunch'}.get(MODE,'JumpNative'), 'channels': channels, 'samplers': samplers}]
g['buffers'][0]['byteLength'] = len(binry)

jb = json.dumps(g, separators=(',', ':')).encode()
while len(jb) % 4: jb += b' '
out = struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(jb) + 8 + len(binry))
out += struct.pack('<I4s', len(jb), b'JSON') + jb
out += struct.pack('<I4s', len(binry), b'BIN\x00') + bytes(binry)
open(OUT, 'wb').write(out)
print(f'OK variant={VARIANT}: {n_rot} canales rot, {n_pos} canales pos, {len(frames)} frames, {len(out)} bytes → {OUT}')
