"""Render headless de un Galactic Gauntlet: puño hacia +X, rim light cian/magenta, fondo transparente."""
import bpy, bmesh, sys, math
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
GLB, OUT, VARIANT = argv[0], argv[1], argv[2]   # VARIANT: pulse | cannon
RES_W, RES_H = 1024, 512

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
sc = bpy.context.scene

# limpiar: fuera la icosfera auxiliar
for o in list(sc.objects):
    if o.type == 'MESH' and o.name.startswith('Icosphere'):
        bpy.data.objects.remove(o, do_unlink=True)

arm = next(o for o in sc.objects if o.type == 'MESH' and o.name == 'LP')
# congelar la pose de reposo y soltar el rig
for m in list(arm.modifiers):
    if m.type == 'ARMATURE':
        arm.modifiers.remove(m)
mw = arm.matrix_world.copy()
arm.parent = None
arm.matrix_world = mw
for o in list(sc.objects):
    if o.type == 'ARMATURE':
        bpy.data.objects.remove(o, do_unlink=True)

# quedarnos con un solo guantelete (lado +X)
bm = bmesh.new(); bm.from_mesh(arm.data)
kill = [v for v in bm.verts if (mw @ v.co).x < 0]
bmesh.ops.delete(bm, geom=kill, context='VERTS')
bm.to_mesh(arm.data); bm.free()
arm.data.update()

pts = [mw @ v.co for v in arm.data.vertices]
mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
ctr = (mn + mx) / 2
size = mx - mn
print('FIST bbox', [round(v, 3) for v in mn], [round(v, 3) for v in mx], 'size', [round(v, 3) for v in size])

# material: potenciar la textura emisiva del propio wearable
glow = 6.0 if VARIANT == 'cannon' else 4.0
for slot in arm.data.materials:
    bsdf = slot.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Emission Strength'].default_value = glow
        if VARIANT == 'cannon' and not bsdf.inputs['Emission Color'].is_linked:
            bsdf.inputs['Emission Color'].default_value = (1, 0.4, 1, 1)

# cámara ortográfica de frente (-Y → +Y): +X queda a la derecha de la imagen
cam_data = bpy.data.cameras.new('cam')
cam_data.type = 'ORTHO'
cam_data.ortho_scale = max(size.x, size.z * 2) * 1.12
cam = bpy.data.objects.new('cam', cam_data)
sc.collection.objects.link(cam)
cam.location = (ctr.x, ctr.y - 6, ctr.z)
cam.rotation_euler = (math.radians(90), 0, 0)
sc.camera = cam

def light(name, kind, loc, energy, color, size=1.0):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.size = size
    lo = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(lo)
    lo.location = loc
    d = ctr - Vector(loc)
    lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return lo

rim_a = (0.35, 0.9, 1.0) if VARIANT == 'pulse' else (1.0, 0.35, 0.95)
rim_b = (0.75, 0.4, 1.0)
light('key',  'AREA', (ctr.x - 0.5, ctr.y - 3, ctr.z + 1.5), 220, (0.85, 0.8, 1.0), 2.5)
light('rimA', 'AREA', (ctr.x + 1.2, ctr.y + 2.0, ctr.z + 0.6), 450, rim_a, 1.2)
light('rimB', 'AREA', (ctr.x - 1.4, ctr.y + 1.5, ctr.z - 0.6), 300, rim_b, 1.2)

# mundo oscuro (solo afecta a reflejos) y fondo transparente
world = bpy.data.worlds.new('w'); sc.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.02, 0.01, 0.05, 1)
sc.render.film_transparent = True

sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = 64
sc.render.resolution_x = RES_W
sc.render.resolution_y = RES_H
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'Standard'
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('RENDER OK', OUT)
