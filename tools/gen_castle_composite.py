"""
Escribe assets/scene/main.composite a partir de tools/castle_layout.py.

    python3 tools/gen_castle_composite.py [ruta_composite]

El composite es la fuente de verdad de la escena: `sdk-commands` lo compila a
main.crdt al arrancar o construir. Aqui se juntan dos cosas:
  * los colliders invisibles del carril (suelo, muros, barreras y puerta del boss)
    y el punto de aparicion del jefe;
  * los GltfContainer del escenario de castillo, que salen del layout.
Los modelos van sin collider (mask 0): quien frena al jugador son las cajas invisibles.
"""
import json, os, sys, math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import castle_layout as L

OUT = sys.argv[1] if len(sys.argv) > 1 else 'assets/scene/main.composite'
MODEL_DIR = 'assets/Models/castle'

CL_PHYSICS = 2

transforms, names, gltfs, renderers, colliders, materials, lights = {}, {}, {}, {}, {}, {}, {}
_next = [512]

def new_entity(name):
    eid = str(_next[0]); _next[0] += 1
    names[eid] = {'json': {'value': name}}
    return eid

def xform(eid, pos, scale=(1, 1, 1), rot_y=0.0):
    half = math.radians(rot_y) / 2
    transforms[eid] = {'json': {
        'position': {'x': pos[0], 'y': pos[1], 'z': pos[2]},
        'scale': {'x': scale[0], 'y': scale[1], 'z': scale[2]},
        'rotation': {'x': 0, 'y': math.sin(half), 'z': 0, 'w': math.cos(half)},
        'parent': 0}}

def box_collider(name, pos, scale):
    """Caja invisible: solo fisica, sin render."""
    eid = new_entity(name)
    xform(eid, pos, scale)
    colliders[eid] = {'json': {'collisionMask': CL_PHYSICS,
                               'mesh': {'$case': 'box', 'box': {}}}}
    return eid

# ── 1. colliders del carril (invisibles: el aspecto lo ponen los modelos) ────
box_collider('Floor Collider',    (48.0, -0.1, 22.0),  (96, 0.2, 10))
box_collider('Back Wall Collider',(48.0, 4.0, 25.5),   (96, 8, 1))
box_collider('Front Barrier',     (48.0, 4.0, 20.0),   (96, 8, 0.3))
box_collider('Back Barrier',      (48.0, 4.0, 23.8),   (96, 8, 0.3))
box_collider('Left Wall',         (0.5, 4.0, 22.0),    (1, 8, 10))
box_collider('Right Wall',        (95.5, 4.0, 22.0),   (1, 8, 10))

# ── 2. puerta del boss: unico primitivo que sigue viendose ────────────────────
door = new_entity('Boss Door')
xform(door, (62.6, 2.0, 22.0), (0.6, 4, 3.2))
renderers[door] = {'json': {'mesh': {'$case': 'box', 'box': {'uvs': []}}}}
colliders[door] = {'json': {'collisionMask': CL_PHYSICS, 'mesh': {'$case': 'box', 'box': {}}}}
materials[door] = {'json': {'material': {'$case': 'pbr', 'pbr': {
    'albedoColor': {'r': 0.1, 'g': 0.02, 'b': 0.1, 'a': 1},
    'roughness': 0.6, 'metallic': 0.2,
    'emissiveColor': {'r': 1, 'g': 0.25, 'b': 0.85}, 'emissiveIntensity': 2.5}}}}

# ── 3. escenario de castillo ──────────────────────────────────────────────────
for e in L.LAYOUT:
    eid = new_entity(e['name'] or e['module'])
    s = e['scale']
    xform(eid, (e['x'], e['y'], e['z']), (s, s, s), e['rot'])
    gltfs[eid] = {'json': {
        'src': '%s/%s.gltf' % (MODEL_DIR, e['module']),
        'visibleMeshesCollisionMask': 0,      # la fisica la dan las cajas invisibles
        'invisibleMeshesCollisionMask': 0}}
    if e.get('light'):
        lid = new_entity((e['name'] or 'Light') + ' Light')
        xform(lid, (e['x'], 2.35, e['z']))
        c = e['light']['color']
        lights[lid] = {'json': {
            'active': True,
            'color': {'r': c[0], 'g': c[1], 'b': c[2]},
            'intensity': e['light']['intensity'],
            'range': e['light']['range'],
            'shadow': False,
            'type': {'$case': 'point', 'point': {}}}}

xform(new_entity('Wolx Spawn'), (88, 0, L.LANE_Z))

# ── 4. volcado ────────────────────────────────────────────────────────────────
components = [
    ('core::Transform', transforms),
    ('core::GltfContainer', gltfs),
    ('core::MeshRenderer', renderers),
    ('core::MeshCollider', colliders),
    ('core::Material', materials),
    ('core::LightSource', lights),
]
out = {'version': 1, 'components': []}
for name, data in components:
    if data:
        out['components'].append({'name': name, 'data': data})
out['components'].append({
    'name': 'core-schema::Name',
    'jsonSchema': {'type': 'object',
                   'properties': {'value': {'type': 'string',
                                            'serializationType': 'utf8-string'}},
                   'serializationType': 'map'},
    'data': names})

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, 'w') as f:
    json.dump(out, f, indent=1)
    f.write('\n')
print('%s: %d entidades (%d modelos, %d luces, %d colliders)'
      % (OUT, len(names), len(gltfs), len(lights), len(colliders)))
