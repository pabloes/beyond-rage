#!/usr/bin/env python3
"""Root motion de assets/Models/wolx.glb (Python puro, sin Blender).

Informe:  python3 tools/wolx_root_motion.py [glb]
Corregir: python3 tools/wolx_root_motion.py [glb] --fix [--threshold 0.05]

La deriva horizontal se mide en el espacio del modelo (Y arriba) sobre la
posición del hueso Hip compuesta con BoneRoot y Armature. --fix solo reescribe
en sitio los valores de la pista de traslación de Hip (mismo tamaño de buffer):
conserva la Y del modelo y todas las rotaciones.
"""
import argparse
import json
import math
import re
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GLB = ROOT / 'assets/Models/wolx.glb'
BOSS_TS = ROOT / 'src/boss.ts'
OUT_DIR = ROOT / '.tmp/wolx-rootmotion'
BONES = ('Armature', 'BoneRoot', 'Hip')
SCALES = (2.6, 4.1, 13.6)
FLOAT = 5126
NCOMP = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}


class Glb:
    def __init__(self, path):
        data = Path(path).read_bytes()
        magic, version, length = struct.unpack_from('<4sII', data, 0)
        if magic != b'glTF' or version != 2 or length != len(data):
            raise ValueError(f'{path}: cabecera GLB no válida')
        jlen, jtype = struct.unpack_from('<I4s', data, 12)
        if jtype != b'JSON':
            raise ValueError('falta el chunk JSON')
        self.json = json.loads(data[20:20 + jlen])
        off = 20 + jlen
        _, btype = struct.unpack_from('<I4s', data, off)
        if btype != b'BIN\x00':
            raise ValueError('falta el chunk BIN')
        self.bin_off = off + 8
        self.data = bytearray(data)
        self.nodes = self.json['nodes']
        self.parent = {c: i for i, n in enumerate(self.nodes) for c in n.get('children', [])}

    def _layout(self, acc_i):
        acc = self.json['accessors'][acc_i]
        if acc['componentType'] != FLOAT or 'sparse' in acc:
            raise ValueError(f'accessor {acc_i}: solo float no disperso')
        view = self.json['bufferViews'][acc['bufferView']]
        n = NCOMP[acc['type']]
        stride = view.get('byteStride') or 4 * n
        base = self.bin_off + view.get('byteOffset', 0) + acc.get('byteOffset', 0)
        return acc, n, stride, base

    def read(self, acc_i):
        acc, n, stride, base = self._layout(acc_i)
        return [struct.unpack_from(f'<{n}f', self.data, base + k * stride) for k in range(acc['count'])]

    def write(self, acc_i, values):
        acc, n, stride, base = self._layout(acc_i)
        assert len(values) == acc['count']
        for k, v in enumerate(values):
            struct.pack_into(f'<{n}f', self.data, base + k * stride, *v)
        if 'min' in acc:
            acc['min'] = [min(v[c] for v in values) for c in range(n)]
            acc['max'] = [max(v[c] for v in values) for c in range(n)]

    def save(self, path):
        jbytes = json.dumps(self.json, separators=(',', ':')).encode()
        jbytes += b' ' * (-len(jbytes) % 4)
        binpart = bytes(self.data[self.bin_off - 8:])
        body = struct.pack('<I4s', len(jbytes), b'JSON') + jbytes + binpart
        Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body)

    def node(self, name):
        return next(i for i, n in enumerate(self.nodes) if n.get('name') == name)


# --- matemáticas mínimas ---------------------------------------------------
def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qrot(q, v):
    x, y, z, _ = qmul(qmul(q, (*v, 0.0)), (-q[0], -q[1], -q[2], q[3]))
    return (x, y, z)


def qinv(q):
    n = sum(c * c for c in q)
    return (-q[0] / n, -q[1] / n, -q[2] / n, q[3] / n)


def lerp(a, b, t, quat=False):
    if quat and sum(x * y for x, y in zip(a, b)) < 0:
        b = tuple(-c for c in b)
    r = tuple(x + (y - x) * t for x, y in zip(a, b))
    if quat:
        n = math.sqrt(sum(c * c for c in r))
        r = tuple(c / n for c in r)
    return r


class Track:
    def __init__(self, glb, sampler, path):
        if sampler.get('interpolation', 'LINEAR') == 'CUBICSPLINE':
            raise ValueError('CUBICSPLINE no soportado')
        self.step = sampler.get('interpolation') == 'STEP'
        self.times = [t[0] for t in glb.read(sampler['input'])]
        self.values = glb.read(sampler['output'])
        self.output = sampler['output']
        self.quat = path == 'rotation'

    def at(self, t):
        ts, vs = self.times, self.values
        if t <= ts[0]:
            return vs[0]
        if t >= ts[-1]:
            return vs[-1]
        k = next(i for i in range(1, len(ts)) if ts[i] >= t)
        if self.step:
            return vs[k] if ts[k] == t else vs[k - 1]
        return lerp(vs[k - 1], vs[k], (t - ts[k - 1]) / (ts[k] - ts[k - 1]), self.quat)


def tracks(glb, anim):
    out = {}
    for ch in anim['channels']:
        name = glb.nodes[ch['target']['node']].get('name')
        if name in BONES:
            out[(name, ch['target']['path'])] = Track(glb, anim['samplers'][ch['sampler']], ch['target']['path'])
    return out


def trs(glb, tr, name, t):
    n = glb.nodes[glb.node(name)]
    g = lambda p, d: tr[(name, p)].at(t) if (name, p) in tr else tuple(n.get(p, d))
    return g('translation', (0, 0, 0)), g('rotation', (0, 0, 0, 1)), g('scale', (1, 1, 1))


def apply(x, p):
    t, r, s = x
    return tuple(a + b for a, b in zip(t, qrot(r, tuple(c * k for c, k in zip(p, s)))))


def unapply(x, p):
    t, r, s = x
    v = qrot(qinv(r), tuple(a - b for a, b in zip(p, t)))
    return tuple(c / k for c, k in zip(v, s))


def ancestors(glb, name):
    """Ancestros de `name`, del padre directo hacia la raíz de escena."""
    out, i = [], glb.parent.get(glb.node(name))
    while i is not None:
        out.append(glb.nodes[i].get('name'))
        i = glb.parent.get(i)
    return out


def to_model(glb, tr, name, local, t):
    p = local
    for anc in ancestors(glb, name):
        p = apply(trs(glb, tr, anc, t), p)
    return p


def from_model(glb, tr, name, p, t):
    for anc in reversed(ancestors(glb, name)):
        p = unapply(trs(glb, tr, anc, t), p)
    return p


def hip_world(glb, tr, t):
    return to_model(glb, tr, 'Hip', trs(glb, tr, 'Hip', t)[0], t)


# --- informe ---------------------------------------------------------------
def disp(vals):
    v0 = vals[0]
    net = tuple(b - a for a, b in zip(v0, vals[-1]))
    mx = tuple(max(abs(v[c] - v0[c]) for v in vals) for c in range(3))
    return net, mx


def fmt3(v):
    return '(' + ', '.join(f'{c:+.3f}' for c in v) + ')'


def horiz(v):
    return math.hypot(v[0], v[2])


def analyse(glb):
    res = {}
    for anim in glb.json['animations']:
        tr = tracks(glb, anim)
        ts = sorted({t for trk in tr.values() for t in trk.times})
        world = [hip_world(glb, tr, t) for t in ts]
        net, mx = disp(world)
        hmax = max(horiz(tuple(a - b for a, b in zip(w, world[0]))) for w in world)
        res[anim['name']] = dict(tr=tr, duration=ts[-1] - ts[0], world_net=net, world_max=mx,
                                 hnet=horiz(net), hmax=hmax)
    return res


def report(glb, used, title):
    lines = [f'== {title} ==', f'nodos: {len(glb.nodes)}  animaciones: {len(glb.json["animations"])}',
             'Metros del modelo, Y arriba. Columnas xS = escala de uso en la escena.', '']
    res = analyse(glb)
    for name, r in res.items():
        mark = ' [juego]' if name in used else ''
        lines.append(f'{name}{mark}  duración {r["duration"]:.3f}s')
        for bone in BONES:
            trk = r['tr'].get((bone, 'translation'))
            if not trk:
                lines.append(f'  {bone:8s} sin pista de traslación')
                continue
            net, mx = disp(trk.values)
            lines.append(f'  {bone:8s} local  neto {fmt3(net)}  máx {fmt3(mx)}  ({len(trk.values)} claves)')
        lines.append(f'  Hip en modelo  neto {fmt3(r["world_net"])}  máx {fmt3(r["world_max"])}')
        lines.append('  horizontal XZ neto/máx: ' + '  '.join(
            [f'{r["hnet"]:.3f}/{r["hmax"]:.3f} m'] +
            [f'x{s}: {r["hnet"] * s:.2f}/{r["hmax"] * s:.2f}' for s in SCALES]))
    return '\n'.join(lines) + '\n', res


# --- corrección -------------------------------------------------------------
def fix(glb, res, used, threshold):
    """Fija X/Z de modelo del Hip al primer fotograma en los clips usados con deriva neta.

    Se usa la deriva neta y no la máxima: los golpes adelantan la cadera y la devuelven,
    y fijarlos solo haría patinar los pies sin quitar ningún salto al cambiar de clip.
    """
    owners = {}
    for anim in glb.json['animations']:
        for s in anim['samplers']:
            owners.setdefault(s['output'], set()).add(anim['name'])
    fixed = []
    for anim in glb.json['animations']:
        name = anim['name']
        r = res[name]
        if name not in used or r['hnet'] <= threshold:
            continue
        tr = r['tr']
        trk = tr.get(('Hip', 'translation'))
        if trk is None:
            raise ValueError(f'{name}: la deriva no está en la pista de Hip; revisar a mano')
        if owners[trk.output] != {name}:
            raise ValueError(f'{name}: la pista de Hip se comparte con {owners[trk.output]}')
        p0 = hip_world(glb, tr, trk.times[0])
        new = []
        for t, local in zip(trk.times, trk.values):
            w = to_model(glb, tr, 'Hip', local, t)
            new.append(from_model(glb, tr, 'Hip', (p0[0], w[1], p0[2]), t))
        glb.write(trk.output, new)
        trk.values = new
        fixed.append(name)
    return fixed


def game_clips():
    block = re.search(r'WOLX_CLIP\s*=\s*\{(.*?)\}', BOSS_TS.read_text(), re.S).group(1)
    return set(re.findall(r"'([^']+)'", block))


def signature(glb):
    return ([a['name'] for a in glb.json['animations']], len(glb.nodes),
            [round(r['duration'], 6) for r in analyse(glb).values()])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('glb', nargs='?', default=str(DEFAULT_GLB))
    ap.add_argument('--fix', action='store_true')
    ap.add_argument('--threshold', type=float, default=0.05,
                    help='deriva horizontal neta (último - primer fotograma) tolerada, en metros del modelo')
    args = ap.parse_args()
    glb_path = Path(args.glb)
    used = game_clips()
    glb = Glb(glb_path)
    missing = used - {a['name'] for a in glb.json['animations']}
    if missing:
        sys.exit(f'clips de WOLX_CLIP ausentes en el GLB: {missing}')
    before, res = report(glb, used, 'ANTES' if args.fix else 'INFORME')
    print(before)
    if not args.fix:
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = [before, f'umbral de deriva horizontal neta: {args.threshold} m del modelo',
           'clips del juego: ' + ', '.join(sorted(used))]
    sig0 = signature(glb)
    fixed = fix(glb, res, used, args.threshold)
    if not fixed:
        out.append('Ningún clip del juego supera el umbral: GLB sin modificar; la causa está en el código.')
    else:
        backup = OUT_DIR / 'wolx.orig.glb'
        if not backup.exists():
            shutil.copy2(glb_path, backup)
        if backup.stat().st_size != glb_path.stat().st_size:
            sys.exit(f'copia {backup} con tamaño distinto; abortado sin escribir')
        glb.save(glb_path)
        again = Glb(glb_path)
        sig1 = signature(again)
        if sig0 != sig1:
            sys.exit('la relectura no conserva nombres/nodos/duraciones')
        after, _ = report(again, used, 'DESPUÉS')
        out += [f'clips corregidos: {", ".join(fixed)}',
                f'copia original: {backup} ({backup.stat().st_size} bytes)',
                f'relectura OK: {len(sig1[0])} animaciones, {sig1[1]} nodos, duraciones iguales', '', after]
    (OUT_DIR / 'report.txt').write_text('\n'.join(out) + '\n')
    print('\n'.join(out[1:6]))


if __name__ == '__main__':
    main()
