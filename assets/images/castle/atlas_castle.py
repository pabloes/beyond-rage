"""Une texturas del castillo en atlas para bajar del límite del Explorer (AR-193).

    python3 assets/images/castle/atlas_castle.py

Ejecutar desde la raíz después de tools/build_castle.py o tools/gen_throne_gate.py:
ambos vuelven a exportar texturas sueltas. Reescribe los .gltf/.bin afectados,
parte los triángulos que repiten una textura atlasada y borra de tex/ lo que ya
no usa ningún modelo. Sobre modelos ya convertidos no cambia nada.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

SOURCES = Path(__file__).resolve().parent
MODELS = SOURCES.parents[1] / 'Models/castle'
SIZE = 1024  # lado máximo: más grande se arriesga a que el cliente lo reescale
GUTTER = 8
EPS = 1e-4

# atlas -> textura -> (x, y, ancho, alto, margen_x, margen_y). El margen repite la
# textura por el lado contrario, igual que el sampler REPEAT original.
G = (GUTTER, GUTTER)
ATLASES = {
    # Los paneles del telón ocupan todo el ancho y cierran en vertical (arriba
    # transparente, abajo opaco): no necesitan margen ni reescalado.
    'atlas_bg_ab': {'bg_far_a': (0, 0, 1024, 512, 0, 0), 'bg_far_b': (0, 512, 1024, 512, 0, 0)},
    'atlas_bg_cd': {'bg_far_c': (0, 0, 1024, 512, 0, 0), 'bg_far_d': (0, 512, 1024, 512, 0, 0)},
    'atlas_decor': {
        'leaves_red': (0, 0, 512, 512, *G), 'moss_trim': (512, 0, 512, 512, *G),
        'throne_glass': (0, 512, 512, 512, *G), 'throne_velvet': (512, 512, 512, 512, *G),
    },
    'atlas_props': {
        'banner_red': (0, 0, 512, 1024, *G), 'flame': (512, 0, 256, 512, *G),
        'embers': (768, 0, 256, 256, *G), 'throne_gate': (768, 256, 256, 256, *G),
        'throne_runner': (512, 512, 512, 512, *G),
    },
}
CELLS = {name: (atlas, cell) for atlas, cells in ATLASES.items() for name, cell in cells.items()}
DTYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTHS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def source_image(name):
    path = MODELS / 'tex' / f'{name}.png'
    if not path.exists():
        path = SOURCES / f'{name}.png'
    return Image.open(path).convert('RGBA')


def build_atlas(atlas):
    canvas = np.zeros((SIZE, SIZE, 4), np.uint8)
    for name, (x, y, w, h, gx, gy) in ATLASES[atlas].items():
        src = np.array(source_image(name))
        sh, sw = src.shape[:2]
        size = (w - 2 * gx, h - 2 * gy)
        if size != (sw, sh):
            pad = 16
            wide = np.pad(src, ((pad, pad), (pad, pad), (0, 0)), 'wrap')
            # canal a canal: premultiplicar ennegrecería el borde de las siluetas
            src = np.dstack([np.array(Image.fromarray(wide[..., c]).resize(
                size, Image.LANCZOS, box=(pad, pad, pad + sw, pad + sh))) for c in range(4)])
        canvas[y:y + h, x:x + w] = np.pad(src, ((gy, gy), (gx, gx), (0, 0)), 'wrap')
    Image.fromarray(canvas).save(MODELS / 'tex' / f'{atlas}.png', optimize=True)


def split(polygon, column, line):
    """Parte un polígono convexo (vértices x atributos) por atributo[column] == line."""
    low, high = [], []
    for a, b in zip(polygon, np.roll(polygon, -1, axis=0)):
        da, db = a[column] - line, b[column] - line
        if da <= EPS:
            low.append(a)
        if da >= -EPS:
            high.append(a)
        if (da < -EPS and db > EPS) or (da > EPS and db < -EPS):
            cut = a + (b - a) * (da / (da - db))
            cut[column] = line
            low.append(cut)
            high.append(cut)
    return [np.array(p) for p in (low, high) if len(p) >= 3]


def remap(vertices, indices, uv_at, cell):
    x, y, w, h, gx, gy = cell
    out, order, seen = [], [], {}
    for triangle in indices.reshape(-1, 3):
        pieces = [vertices[triangle]]
        for column in (uv_at, uv_at + 1):
            values = pieces[0][:, column] if len(pieces) == 1 else np.concatenate(pieces)[:, column]
            for line in range(int(np.floor(values.min() + EPS)) + 1, int(np.ceil(values.max() - EPS))):
                pieces = [part for p in pieces for part in
                          (split(p, column, line) if p[:, column].min() < line - EPS
                           and p[:, column].max() > line + EPS else [p])]
        for piece in pieces:
            piece = piece.copy()
            uv = piece[:, uv_at:uv_at + 2]
            uv = np.clip(uv - np.floor(uv.mean(0)), 0, 1)
            piece[:, uv_at:uv_at + 2] = (np.array((x + gx, y + gy)) +
                                         uv * (w - 2 * gx, h - 2 * gy)) / SIZE
            piece = piece.astype(np.float32)
            ids = []
            for vertex in piece:
                key = vertex.tobytes()
                if key not in seen:
                    seen[key] = len(out)
                    out.append(vertex)
                ids.append(seen[key])
            for i in range(1, len(ids) - 1):
                order += (ids[0], ids[i], ids[i + 1])
    return np.array(out), np.array(order)


def texture_refs(material):
    refs = [material.get('pbrMetallicRoughness', {}).get('baseColorTexture'),
            material.get('emissiveTexture')]
    return [r for r in refs if r]


def convert(path):
    gltf = json.loads(path.read_text())
    images = [Path(i['uri']).stem for i in gltf['images']]
    if not any(name in CELLS for name in images):
        return set()
    assert not gltf.keys() & {'animations', 'skins'}, path
    raw = (path.parent / gltf['buffers'][0]['uri']).read_bytes()

    def read(index):
        acc = gltf['accessors'][index]
        view = gltf['bufferViews'][acc['bufferView']]
        width = WIDTHS[acc['type']]
        assert view.get('byteStride') in (None, width * DTYPES[acc['componentType']]().itemsize)
        return np.frombuffer(raw, DTYPES[acc['componentType']], acc['count'] * width,
                             view.get('byteOffset', 0) + acc.get('byteOffset', 0)).reshape(-1, width)

    buffer, views, accessors = bytearray(), [], []

    def write(array, kind, component, target, bounds=False):
        buffer.extend(b'\0' * (-len(buffer) % 4))
        data = array.astype(DTYPES[component]).tobytes()
        views.append({'buffer': 0, 'byteLength': len(data), 'byteOffset': len(buffer), 'target': target})
        buffer.extend(data)
        acc = {'bufferView': len(views) - 1, 'componentType': component, 'count': len(array), 'type': kind}
        if bounds:
            acc['min'] = array.min(0).tolist()
            acc['max'] = array.max(0).tolist()
        accessors.append(acc)
        return len(accessors) - 1

    # los materiales apuntan aún a las texturas viejas mientras se remapean las UV
    sources = [images[t['source']] for t in gltf['textures']]
    used = set()
    for mesh in gltf['meshes']:
        for prim in mesh['primitives']:
            refs = texture_refs(gltf['materials'][prim['material']])
            names = {sources[r['index']] for r in refs}
            attributes = list(prim['attributes'])
            data = [read(prim['attributes'][a]) for a in attributes]
            kinds = [gltf['accessors'][prim['attributes'][a]]['type'] for a in attributes]
            assert all(d.dtype == np.float32 for d in data), path
            indices = read(prim['indices']).ravel()
            target = next((n for n in names if n in CELLS), None)
            if target:
                assert len(names) == 1, (path, names)
                widths = [d.shape[1] for d in data]
                starts = np.cumsum([0] + widths)
                vertices, indices = remap(np.hstack(data).astype(float), indices,
                                          starts[attributes.index('TEXCOORD_0')], CELLS[target][1])
                data = [vertices[:, starts[i]:starts[i + 1]] for i in range(len(widths))]
                if 'NORMAL' in attributes:
                    n = data[attributes.index('NORMAL')]
                    n /= np.linalg.norm(n, axis=1, keepdims=True)
                used.add(CELLS[target][0])
            prim['attributes'] = {a: write(d, k, 5126, 34962, a == 'POSITION')
                                  for a, d, k in zip(attributes, data, kinds)}
            component = 5123 if indices.max() < 65535 else 5125
            prim['indices'] = write(indices.reshape(-1, 1), 'SCALAR', component, 34963)

    uris = []
    for material in gltf['materials']:
        for ref in texture_refs(material):
            name = sources[ref['index']]
            uri = f"tex/{CELLS[name][0] if name in CELLS else name}.png"
            if uri not in uris:
                uris.append(uri)
            ref['index'] = uris.index(uri)
    gltf['images'] = [{'mimeType': 'image/png', 'name': Path(u).stem, 'uri': u} for u in uris]
    gltf['textures'] = [{'sampler': 0, 'source': i} for i in range(len(uris))]
    # un único sampler: con samplers distintos el cliente duplicaría la textura
    gltf['samplers'] = [{'magFilter': 9729, 'minFilter': 9987}]
    gltf['accessors'], gltf['bufferViews'] = accessors, views
    gltf['buffers'][0]['byteLength'] = len(buffer)
    (path.parent / gltf['buffers'][0]['uri']).write_bytes(buffer)
    path.write_text(json.dumps(gltf, indent='\t'))
    return used


def main():
    used = set()
    for path in sorted(MODELS.glob('*.gltf')):
        used |= convert(path)
    for atlas in sorted(used):
        build_atlas(atlas)
    referenced = {Path(i['uri']).name for p in MODELS.glob('*.gltf')
                  for i in json.loads(p.read_text())['images']}
    for png in sorted((MODELS / 'tex').glob('*.png')):
        if png.name not in referenced:
            png.unlink()
            print('borrada', png.name)
    print('texturas del castillo:', len(referenced))


if __name__ == '__main__':
    main()
