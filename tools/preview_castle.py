"""
Render headless del escenario montado, con la camara del juego.

    blender -b --factory-startup -P tools/preview_castle.py -- <dir_gltf> <dir_png> [x1,x2,...]

Importa los .gltf de castle/, los coloca segun tools/castle_layout.py y renderiza
desde la posicion real de la camara lateral (config.ts: y=2.7, z=11.6, fov=55).
Solo para revisar: las luces y la camara viven aqui, nunca en los .glb.
"""
import bpy, math, os, sys
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MODEL_DIR = os.path.abspath(argv[0]) if argv else 'assets/Models/castle'
OUT_DIR = os.path.abspath(argv[1]) if len(argv) > 1 else '/tmp/castle_preview'
CAM_XS  = [float(v) for v in argv[2].split(',')] if len(argv) > 2 else [12.0, 32.0, 50.0]
os.makedirs(OUT_DIR, exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.abspath('tools'))
import castle_layout as L

CAM_Y, CAM_Z, FOV = 2.7, 11.6, 55.0

def wipe():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def to_blender(x, y, z):
    """DCL -> Blender."""
    return Vector((-x, -z, y))

# ─── importar cada modulo una vez y reusar la malla ───────────────────────────
wipe()
templates = {}
for name in sorted({e['module'] for e in L.LAYOUT}):
    path = os.path.join(MODEL_DIR, name + '.gltf')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    for o in new:
        if o.type != 'MESH':
            o.hide_viewport = True
    templates[name] = meshes
    for o in new:
        o.hide_render = True
    print('importado %-14s %d malla(s)' % (name, len(meshes)))

# ─── instanciar segun el layout ───────────────────────────────────────────────
placed = 0
for e in L.LAYOUT:
    for src in templates[e['module']]:
        o = bpy.data.objects.new(e['module'], src.data)
        bpy.context.collection.objects.link(o)
        # el import glTF mete un __root__ con rot X+90 y escala -1 en X: lo rehacemos
        rot = Matrix.Rotation(math.radians(-e['rot']), 4, 'Z')
        tr  = Matrix.Translation(to_blender(e['x'], e['y'], e['z']))
        sc  = Matrix.Diagonal((e['scale'], e['scale'], e['scale'], 1.0))
        o.matrix_world = tr @ rot @ sc @ src.matrix_world
        placed += 1
print('colocadas %d instancias' % placed)

# ─── luces de preview (NO van en los glb) ─────────────────────────────────────
world = bpy.context.scene.world or bpy.data.worlds.new('W')
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs[0].default_value = (0.42, 0.34, 0.62, 1)   # cielo crepuscular violeta
bg.inputs[1].default_value = 1.1

sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.data.angle = 1.6, 0.5
sun.data.color = (1.0, 0.72, 0.55)
sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.context.collection.objects.link(sun)

for e in L.LAYOUT:
    if not e.get('light'):
        continue
    light = e['light']
    lt = bpy.data.lights.new('torch', 'POINT')
    lt.energy = 900 * light['intensity'] / L.TORCH['intensity']
    lt.color, lt.shadow_soft_size = light['color'], 0.4
    lt.use_custom_distance, lt.cutoff_distance = True, light['range']
    lo = bpy.data.objects.new('torch', lt)
    lo.location = to_blender(e['x'], 2.35, e['z'])
    bpy.context.collection.objects.link(lo)

# ─── camara + render ──────────────────────────────────────────────────────────
cam_data = bpy.data.cameras.new('cam')
cam_data.sensor_fit = 'VERTICAL'
cam_data.angle_y = math.radians(FOV)
cam = bpy.data.objects.new('cam', cam_data)
bpy.context.collection.objects.link(cam)
bpy.context.scene.camera = cam
target = bpy.data.objects.new('target', None)
bpy.context.collection.objects.link(target)
c = cam.constraints.new('TRACK_TO')
c.target, c.track_axis, c.up_axis = target, 'TRACK_NEGATIVE_Z', 'UP_Y'

sc = bpy.context.scene
try:
    sc.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'Standard'

for cx in CAM_XS:
    cam.location = to_blender(cx, CAM_Y, CAM_Z)
    target.location = to_blender(cx, CAM_Y, CAM_Z + 10)
    bpy.context.view_layer.update()
    sc.render.filepath = os.path.join(OUT_DIR, 'castle_x%03d.png' % int(cx))
    bpy.ops.render.render(write_still=True)
    print('render -> %s' % sc.render.filepath)
