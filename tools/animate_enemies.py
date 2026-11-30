#!/usr/bin/env python3
"""Añade clips de esqueleto a los enemigos de Tripo (bat, viper, spitter) sin Blender.

Parte siempre de los originales de .tmp/enemy_glb_backup/ (si faltan, los copia allí antes de
escribir), así que se puede relanzar sin acumular animaciones.

    python3 tools/animate_enemies.py            # escribe los tres GLB y lista los clips
    python3 tools/animate_enemies.py --check    # solo valida/lista los GLB actuales

Las rotaciones se definen como giros alrededor de ejes del espacio del modelo (Z = plano de la
cámara lateral) aplicados en el pivote del hueso, encima de su pose de reposo.

Rig real:
- bat: alas = bone_1→bone_2→bone_3 (+X) y bone_4→bone_5→bone_6 (−X); cuerpo = bone_7 bajo tripo::Root.
- viper: tronco tripo::Spine_0 → Head_0 → Head_1 (cabeza hacia +X); cola Tail_0..Tail_6 hacia −X.
- spitter: el GLB no trae skin. Se le crea un rig de 4 huesos (Root, Stem, Neck, Head) siguiendo el
  tallo y se pesa cada vértice por altura (mezcla lineal entre los dos huesos vecinos).
"""
import json
import math
import os
import shutil
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, '.tmp', 'enemy_glb_backup')
DST_DIR = os.path.join(ROOT, 'assets', 'Models', 'campaign')
KINDS = ('bat', 'viper', 'spitter')

FLOAT, UBYTE, USHORT, UINT = 5126, 5121, 5123, 5125
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
DTYPE = {FLOAT: 'f4', UBYTE: 'u1', USHORT: 'u2', UINT: 'u4'}
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


# ---------- GLB I/O ----------

def read_glb(path):
    data = open(path, 'rb').read()
    magic, _, _ = struct.unpack('<4sII', data[:12])
    assert magic == b'glTF', path
    jlen, jtype = struct.unpack('<I4s', data[12:20])
    assert jtype == b'JSON'
    gltf = json.loads(data[20:20 + jlen])
    off = 20 + jlen
    blen, btype = struct.unpack('<I4s', data[off:off + 8])
    assert btype == b'BIN\x00'
    return gltf, bytearray(data[off + 8:off + 8 + blen])


def write_glb(path, gltf, binary):
    gltf['buffers'][0]['byteLength'] = len(binary)
    js = json.dumps(gltf, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    binary = bytes(binary) + b'\0' * (-len(binary) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON') + js)
        f.write(struct.pack('<I4s', len(binary), b'BIN\x00') + binary)


def read_accessor(gltf, binary, idx):
    a = gltf['accessors'][idx]
    bv = gltf['bufferViews'][a['bufferView']]
    n, dt = NCOMP[a['type']], np.dtype(DTYPE[a['componentType']])
    stride = bv.get('byteStride', dt.itemsize * n)
    start = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    rows = [np.frombuffer(binary, dtype=dt, count=n, offset=start + i * stride) for i in range(a['count'])] \
        if stride != dt.itemsize * n else None
    if rows is not None:
        return np.array(rows)
    return np.frombuffer(binary, dtype=dt, count=a['count'] * n, offset=start).reshape(a['count'], n).copy()


def add_accessor(gltf, binary, arr, comp, typ, target=None, minmax=False):
    arr = np.ascontiguousarray(arr, dtype=DTYPE[comp])
    binary.extend(b'\0' * (-len(binary) % 4))
    bv = {'buffer': 0, 'byteOffset': len(binary), 'byteLength': arr.nbytes}
    if target:
        bv['target'] = target
    binary.extend(arr.tobytes())
    gltf['bufferViews'].append(bv)
    acc = {'bufferView': len(gltf['bufferViews']) - 1, 'componentType': comp,
           'count': int(arr.shape[0]), 'type': typ}
    if minmax:
        flat = arr.reshape(arr.shape[0], -1)
        acc['min'] = [float(v) for v in flat.min(0)]
        acc['max'] = [float(v) for v in flat.max(0)]
    gltf['accessors'].append(acc)
    return len(gltf['accessors']) - 1


# ---------- math ----------

def quat_axis(axis, deg):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    h = math.radians(deg) / 2
    return np.array([*(a * math.sin(h)), math.cos(h)])


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz])


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def local_matrix(node):
    m = np.eye(4)
    m[:3, :3] = quat_mat(node.get('rotation', [0, 0, 0, 1])) * np.asarray(node.get('scale', [1, 1, 1]))
    m[:3, 3] = node.get('translation', [0, 0, 0])
    return m


class Rig:
    """Construye pistas de animación sobre los nodos de un glTF."""

    def __init__(self, gltf, binary):
        self.gltf, self.binary = gltf, binary
        self.parent = {c: i for i, n in enumerate(gltf['nodes']) for c in n.get('children', [])}
        self.by_name = {n.get('name'): i for i, n in enumerate(gltf['nodes'])}

    def node(self, name):
        return self.by_name[name]

    def world(self, i):
        m = local_matrix(self.gltf['nodes'][i])
        while i in self.parent:
            i = self.parent[i]
            m = local_matrix(self.gltf['nodes'][i]) @ m
        return m

    def parent_rot(self, i):
        return self.world(self.parent[i])[:3, :3] if i in self.parent else np.eye(3)

    def rot(self, name, times, axes):
        """axes: [(eje_modelo, [grados por key])]. Gira en el pivote del hueso sobre su reposo."""
        i = self.node(name)
        rest = np.asarray(self.gltf['nodes'][i].get('rotation', [0, 0, 0, 1]), float)
        pr = self.parent_rot(i)
        pinv = np.linalg.inv(pr / np.linalg.norm(pr, axis=0))  # ignora escala del padre
        out = []
        for k in range(len(times)):
            q = rest
            for axis, degs in axes:
                q = quat_mul(quat_axis(pinv @ np.asarray(axis, float), degs[k]), q)
            q = q / np.linalg.norm(q)
            if out and np.dot(out[-1], q) < 0:
                q = -q
            out.append(q)
        return (i, 'rotation', times, np.array(out))

    def move(self, name, times, offsets):
        """offsets en el espacio del padre, sumados a la traslación de reposo."""
        i = self.node(name)
        rest = np.asarray(self.gltf['nodes'][i].get('translation', [0, 0, 0]), float)
        return (i, 'translation', times, rest + np.asarray(offsets, float))

    def scale(self, name, times, values):
        return (self.node(name), 'scale', times, np.asarray(values, float))

    def add_clip(self, name, tracks):
        anim = {'name': name, 'channels': [], 'samplers': []}
        for node, path, times, values in tracks:
            t = add_accessor(self.gltf, self.binary, np.asarray(times).reshape(-1, 1), FLOAT, 'SCALAR', minmax=True)
            v = add_accessor(self.gltf, self.binary, values, FLOAT, 'VEC4' if path == 'rotation' else 'VEC3')
            anim['samplers'].append({'input': t, 'output': v, 'interpolation': 'LINEAR'})
            anim['channels'].append({'sampler': len(anim['samplers']) - 1, 'target': {'node': node, 'path': path}})
        self.gltf.setdefault('animations', []).append(anim)


def cycle(period, steps):
    """Keys de un bucle cerrado (el último = el primero) y su fase 0..2π."""
    t = np.linspace(0, period, steps + 1)
    return t, t / period * 2 * math.pi


def wave(phase, amp, lag=0.0):
    return list(amp * np.sin(phase - lag * 2 * math.pi))


# ---------- clips ----------

def animate_bat(rig):
    # fly: 4 Hz. Ala derecha (+X) sube con giro +Z, la izquierda con −Z; codo y punta con retraso.
    t, ph = cycle(0.25, 12)
    rig.add_clip('fly', [
        rig.rot('bone_1', t, [(Z, wave(ph, 38))]),
        rig.rot('bone_2', t, [(Z, wave(ph, 22, 0.12))]),
        rig.rot('bone_3', t, [(Z, wave(ph, 16, 0.24))]),
        rig.rot('bone_4', t, [(Z, wave(ph, -38))]),
        rig.rot('bone_5', t, [(Z, wave(ph, -22, 0.12))]),
        rig.rot('bone_6', t, [(Z, wave(ph, -16, 0.24))]),
        # el cuerpo sube al final del batido hacia abajo
        rig.move('tripo::Root', t, [[0, -0.035 * math.sin(p), 0] for p in ph]),
    ])
    # dive: alas plegadas hacia abajo con un temblor rápido en las puntas.
    t, ph = cycle(0.2, 8)
    flutter = wave(ph, 5)
    rig.add_clip('dive', [
        rig.rot('bone_1', t, [(Z, [-55 + f for f in flutter])]),
        rig.rot('bone_2', t, [(Z, [-35] * len(t))]),
        rig.rot('bone_3', t, [(Z, [-25 + f for f in flutter])]),
        rig.rot('bone_4', t, [(Z, [55 - f for f in flutter])]),
        rig.rot('bone_5', t, [(Z, [35] * len(t))]),
        rig.rot('bone_6', t, [(Z, [25 - f for f in flutter])]),
    ])


def animate_viper(rig):
    # idle: vaivén del tronco y la cabeza en el plano de cámara + ola horizontal en la cola.
    t, ph = cycle(1.6, 16)
    tracks = [
        rig.rot('tripo::Spine_0', t, [(Z, wave(ph, 4)), (Y, wave(ph, 3, 0.25))]),
        rig.rot('tripo::Head_0', t, [(Z, wave(ph, 6, 0.15))]),
        rig.rot('tripo::Head_1', t, [(Z, wave(ph, 5, 0.3)), (Y, wave(ph, 4, 0.1))]),
    ]
    for k in range(2, 6):
        tracks.append(rig.rot(f'tripo::Tail_{k}', t, [(Y, wave(ph, 7, 0.15 * k))]))
    rig.add_clip('idle', tracks)
    # attack (1,25 s = telegraphTime 0,9 + beamTime 0,35): echa atrás la cabeza (+Z la sube y la
    # retrasa) durante el aviso, la lanza al disparar y vuelve al reposo al acabar el rayo.
    t = [0, 0.3, 0.85, 0.93, 1.05, 1.25]
    rig.add_clip('attack', [
        rig.rot('tripo::Spine_0', t, [(Z, [0, 5, 10, -6, -6, 0])]),
        rig.rot('tripo::Head_0', t, [(Z, [0, 10, 18, -12, -10, 0])]),
        rig.rot('tripo::Head_1', t, [(Z, [0, 6, 12, -10, -8, 0])]),
        rig.rot('tripo::Tail_2', t, [(Y, [0, 6, 10, -4, -3, 0])]),
    ])


SPITTER_JOINTS = [  # nombre, posición en el modelo (sigue el tallo curvo), altura de anclaje del peso
    ('Root', (0.0, 0.0, -0.03), 0.12),
    ('Stem', (0.03, 0.25, -0.10), 0.30),
    ('Neck', (-0.12, 0.45, -0.13), 0.48),
    ('Head', (0.12, 0.62, -0.03), 0.64),
]


def rig_spitter(gltf, binary):
    """Crea skin + huesos en un GLB sin esqueleto y devuelve el Rig."""
    nodes = gltf['nodes']
    mesh_node = next(i for i, n in enumerate(nodes) if 'mesh' in n)
    first = len(nodes)
    prev = None
    for k, (name, pos, _) in enumerate(SPITTER_JOINTS):
        local = np.subtract(pos, SPITTER_JOINTS[k - 1][1]) if k else np.asarray(pos)
        nodes.append({'name': f'spitter::{name}', 'translation': [float(v) for v in local]})
        if prev is not None:
            nodes[prev]['children'] = [len(nodes) - 1]
        prev = len(nodes) - 1
    joints = list(range(first, first + len(SPITTER_JOINTS)))
    nodes.append({'name': 'Armature', 'children': [mesh_node, joints[0]]})
    scene = gltf['scenes'][gltf.get('scene', 0)]
    scene['nodes'] = [len(nodes) - 1 if n == mesh_node else n for n in scene['nodes']]

    ibm = np.array([np.eye(4) for _ in joints])
    for k, (_, pos, _) in enumerate(SPITTER_JOINTS):
        ibm[k][:3, 3] = -np.asarray(pos)
    ibm_acc = add_accessor(gltf, binary, ibm.transpose(0, 2, 1).reshape(len(joints), 16), FLOAT, 'MAT4')
    gltf['skins'] = [{'name': 'SpitterRig', 'joints': joints, 'skeleton': joints[0], 'inverseBindMatrices': ibm_acc}]
    nodes[mesh_node]['skin'] = 0

    anchors = np.array([a for _, _, a in SPITTER_JOINTS])
    for prim in gltf['meshes'][nodes[mesh_node]['mesh']]['primitives']:
        y = read_accessor(gltf, binary, prim['attributes']['POSITION'])[:, 1]
        hi = np.clip(np.searchsorted(anchors, y), 1, len(anchors) - 1)
        lo = hi - 1
        w_hi = np.clip((y - anchors[lo]) / (anchors[hi] - anchors[lo]), 0, 1).astype('f4')
        j = np.zeros((len(y), 4), 'u1')
        w = np.zeros((len(y), 4), 'f4')
        j[:, 0], j[:, 1] = lo, hi
        w[:, 0], w[:, 1] = 1 - w_hi, w_hi
        # JOINTS con peso 0 deben ser índices válidos; se deja el del hueso bajo.
        prim['attributes']['JOINTS_0'] = add_accessor(gltf, binary, j, UBYTE, 'VEC4', target=34962)
        prim['attributes']['WEIGHTS_0'] = add_accessor(gltf, binary, w, FLOAT, 'VEC4', target=34962)
    return Rig(gltf, binary)


def animate_spitter(rig):
    # idle: balanceo del tallo con la cabeza siguiendo con retraso.
    t, ph = cycle(2.0, 16)
    rig.add_clip('idle', [
        rig.rot('spitter::Stem', t, [(Z, wave(ph, 3))]),
        rig.rot('spitter::Neck', t, [(Z, wave(ph, 5, 0.12)), (X, wave(ph, 2, 0.3))]),
        rig.rot('spitter::Head', t, [(Z, wave(ph, 7, 0.25)), (X, wave(ph, 3, 0.4))]),
    ])
    # attack: se encoge durante el aviso (0,55 s) y se estira al escupir; vuelve en 1 s.
    t = [0, 0.5, 0.56, 0.66, 0.8, 1.0]
    rig.add_clip('attack', [
        rig.scale('spitter::Stem', t, [[1, 1, 1], [1.1, 0.82, 1.1], [0.92, 1.2, 0.92],
                                       [0.95, 1.12, 0.95], [1.03, 0.96, 1.03], [1, 1, 1]]),
        rig.scale('spitter::Head', t, [[1, 1, 1], [0.92, 0.92, 0.92], [1.18, 1.18, 1.18],
                                       [1.1, 1.1, 1.1], [0.98, 0.98, 0.98], [1, 1, 1]]),
        rig.rot('spitter::Neck', t, [(X, [0, 10, -12, -8, 2, 0])]),
    ])


# ---------- validación / informe ----------

def check(path):
    gltf, binary = read_glb(path)
    for i, bv in enumerate(gltf['bufferViews']):
        assert bv.get('byteOffset', 0) + bv['byteLength'] <= len(binary), f'bufferView {i} fuera del buffer'
    for i, a in enumerate(gltf['accessors']):
        bv = gltf['bufferViews'][a['bufferView']]
        size = np.dtype(DTYPE[a['componentType']]).itemsize * NCOMP[a['type']]
        stride = bv.get('byteStride', size)
        assert a.get('byteOffset', 0) + stride * (a['count'] - 1) + size <= bv['byteLength'], f'accessor {i} desborda'
    nnodes = len(gltf['nodes'])
    lines = []
    for skin in gltf.get('skins', []):
        nj = len(skin['joints'])
        for n in gltf['nodes']:
            if n.get('skin') is None:
                continue
            for prim in gltf['meshes'][n['mesh']]['primitives']:
                j = read_accessor(gltf, binary, prim['attributes']['JOINTS_0'])
                w = read_accessor(gltf, binary, prim['attributes']['WEIGHTS_0']).astype(float)
                assert j.max() < nj, 'índice de joint fuera de rango'
                assert np.allclose(w.sum(1), 1, atol=2e-3), 'pesos sin normalizar'
    for anim in gltf.get('animations', []):
        dur, bones = 0.0, []
        for ch in anim['channels']:
            s = anim['samplers'][ch['sampler']]
            t = read_accessor(gltf, binary, s['input'])[:, 0]
            v = gltf['accessors'][s['output']]
            assert np.all(np.diff(t) > 0), 'tiempos no crecientes'
            assert v['count'] == len(t), 'nº de keys distinto'
            assert ch['target']['node'] < nnodes
            if ch['target']['path'] == 'rotation':
                q = read_accessor(gltf, binary, s['output'])
                assert np.allclose(np.linalg.norm(q, axis=1), 1, atol=1e-4), 'cuaternión no unitario'
            dur = max(dur, float(t[-1]))
            bones.append(f"{gltf['nodes'][ch['target']['node']].get('name')}.{ch['target']['path']}")
        lines.append(f"  {anim['name']}: {len(anim['channels'])} canales, {dur:.3f} s — {', '.join(bones)}")
    print(f'{os.path.relpath(path, ROOT)}: OK ({os.path.getsize(path)} B, '
          f"{len(gltf.get('skins', [{}])[0].get('joints', []))} joints)")
    print('\n'.join(lines) or '  (sin animaciones)')


def build(kind):
    src = os.path.join(SRC_DIR, f'{kind}.glb')
    dst = os.path.join(DST_DIR, f'{kind}.glb')
    if not os.path.exists(src):
        gltf, _ = read_glb(dst)
        if gltf.get('animations'):
            sys.exit(f'{dst} ya tiene animaciones y no hay copia original en {SRC_DIR}')
        os.makedirs(SRC_DIR, exist_ok=True)
        shutil.copy2(dst, src)
    gltf, binary = read_glb(src)
    if kind == 'spitter':
        rig = rig_spitter(gltf, binary)
        animate_spitter(rig)
    else:
        rig = Rig(gltf, binary)
        (animate_bat if kind == 'bat' else animate_viper)(rig)
    write_glb(dst, gltf, binary)


if __name__ == '__main__':
    for kind in KINDS:
        if '--check' not in sys.argv:
            build(kind)
        check(os.path.join(DST_DIR, f'{kind}.glb'))
