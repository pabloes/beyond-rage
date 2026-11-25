"""
Escenario de castillo (Beyond Rage, fase 1) construido en Blender headless.

Uso:
    blender -b --factory-startup -P tools/build_castle.py -- <dir_texturas> <dir_salida>

Genera en <dir_salida> un .glb por modulo. Cada modulo se construye con el origen
en el centro-abajo y "mirando" hacia DCL -Z (el lado de la camara), de modo que se
coloca en main.composite con un Transform normal (rotacion 0).

Ejes: se autoran en coordenadas DCL locales y se convierten a Blender con
    Blender (x, y, z) = (-dcl_x, -dcl_z, dcl_y)
(ver skill add-3d-models / blender-authoring.md). Los modulos son simetricos en X,
asi que el espejo en X de DCL no los afecta.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix

# ─── argumentos ───────────────────────────────────────────────────────────────
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
TEX_DIR = os.path.abspath(argv[0]) if argv else 'assets/images/castle'
OUT_DIR = os.path.abspath(argv[1]) if len(argv) > 1 else 'assets/Models/castle'
TEX_OUT = 'tex'                       # carpeta compartida, relativa al .gltf
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, TEX_OUT), exist_ok=True)
random.seed(7)

# ─── paleta de respaldo (si falta la textura, color plano) ────────────────────
FALLBACK = {
    'wall_block':  (0.78, 0.65, 0.59, 1),
    'floor_stone': (0.70, 0.62, 0.58, 1),
    'wood_plank':  (0.55, 0.36, 0.18, 1),
    'roof_slate':  (0.30, 0.26, 0.36, 1),
    'moss_trim':   (0.62, 0.70, 0.24, 1),
    'leaves_red':  (0.78, 0.13, 0.22, 1),
    'banner_red':  (0.66, 0.14, 0.19, 1),
}

# ─── utilidades de escena ─────────────────────────────────────────────────────
def wipe():
    """Borra objetos y datos huerfanos: cada modulo empieza de cero."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.objects):
        for d in list(block):
            if d.users == 0:
                block.remove(d)

def B(dx, dy, dz):
    """DCL local -> Blender."""
    return Vector((-dx, -dz, dy))

# ─── materiales ───────────────────────────────────────────────────────────────
_mat_cache = {}

def mat(name, alpha=False, emissive=None, rough=0.85, metal=0.0, emissive_tex=None):
    """Principled BSDF con la textura <name>.png si existe; si no, color plano."""
    key = (name, alpha, emissive, rough, emissive_tex)
    if key in _mat_cache:
        return _mat_cache[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal

    if emissive is not None:
        col, strength = emissive
        bsdf.inputs['Base Color'].default_value = (*col, 1)
        bsdf.inputs['Emission Color'].default_value = (*col, 1)
        bsdf.inputs['Emission Strength'].default_value = strength
        _mat_cache[key] = m
        return m

    path = os.path.join(TEX_DIR, name + '.png')
    if os.path.exists(path):
        img = bpy.data.images.load(path, check_existing=True)
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = img
        tex.interpolation = 'Linear'
        tex.location = (-420, 240)
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        if alpha:
            nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
        if emissive_tex:
            # la propia textura hace de emision: el fuego brilla sin depender de las luces
            r, g, b, strength = emissive_tex
            nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
            bsdf.inputs['Emission Strength'].default_value = strength
    else:
        bsdf.inputs['Base Color'].default_value = FALLBACK.get(name, (0.8, 0.8, 0.8, 1))
        print('  [aviso] falta textura %s.png -> color plano' % name)

    if alpha:
        # El exportador glTF lee el metodo de render para elegir alphaMode.
        if hasattr(m, 'surface_render_method'):
            m.surface_render_method = 'BLENDED'
        if hasattr(m, 'blend_method'):
            m.blend_method = 'BLEND'
        m.use_backface_culling = False
    else:
        m.use_backface_culling = True   # caras traseras invisibles: menos overdraw
    _mat_cache[key] = m
    return m

# ─── construccion de malla ────────────────────────────────────────────────────
class Part:
    """Acumula geometria (en coords Blender) y la vuelca en un objeto."""
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []              # materiales en orden de slot
        self.layer = self.bm.faces.layers.int.new('slot')
        self.uvmode = self.bm.faces.layers.int.new('uvmode')

    def _slot(self, m):
        if m.name not in [x.name for x in self.mats]:
            self.mats.append(m)
        return [x.name for x in self.mats].index(m.name)

    def box(self, center, size, m, skip=()):
        """Caja en coords DCL locales. skip: caras a omitir ('-z','+z','-y',...)."""
        cx, cy, cz = center
        sx, sy, sz = size
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        corners = {}
        for ix in (-1, 1):
            for iy in (-1, 1):
                for iz in (-1, 1):
                    corners[(ix, iy, iz)] = self.bm.verts.new(
                        B(cx + ix * hx, cy + iy * hy, cz + iz * hz))
        faces = {
            '+x': [(1,-1,-1), (1,1,-1), (1,1,1), (1,-1,1)],
            '-x': [(-1,-1,1), (-1,1,1), (-1,1,-1), (-1,-1,-1)],
            '+y': [(-1,1,-1), (1,1,-1), (1,1,1), (-1,1,1)],
            '-y': [(-1,-1,1), (1,-1,1), (1,-1,-1), (-1,-1,-1)],
            '+z': [(-1,-1,1), (-1,1,1), (1,1,1), (1,-1,1)],
            '-z': [(1,-1,-1), (1,1,-1), (-1,1,-1), (-1,-1,-1)],
        }
        s = self._slot(m)
        for key, idxs in faces.items():
            if key in skip:
                continue
            f = self.bm.faces.new([corners[i] for i in idxs])
            f[self.layer] = s
            f[self.uvmode] = 0

    def poly(self, pts_dcl, m, uvmode=0):
        """Poligono arbitrario (lista de puntos DCL locales).

        uvmode 0 = proyeccion de caja escalada al mundo (textura tileable)
        uvmode 1 = la textura entera (0..1) estirada sobre el poligono
        """
        s = self._slot(m)
        vs = [self.bm.verts.new(B(*p)) for p in pts_dcl]
        f = self.bm.faces.new(vs)
        f[self.layer] = s
        f[self.uvmode] = uvmode

    def quad(self, p0, p1, p2, p3, m):
        self.poly([p0, p1, p2, p3], m)

    def prism(self, center, radius, height, sides, m, top_scale=1.0, rot=0.0, cap=True):
        """Prisma vertical (barril, tronco, torre) en coords DCL locales."""
        cx, cy, cz = center
        s = self._slot(m)
        bot, top = [], []
        for i in range(sides):
            a = rot + 2 * math.pi * i / sides
            bot.append(self.bm.verts.new(B(cx + radius * math.cos(a), cy,
                                           cz + radius * math.sin(a))))
            top.append(self.bm.verts.new(B(cx + radius * top_scale * math.cos(a),
                                           cy + height,
                                           cz + radius * top_scale * math.sin(a))))
        for i in range(sides):
            j = (i + 1) % sides
            f = self.bm.faces.new([bot[i], bot[j], top[j], top[i]])
            f[self.layer] = s
            f[self.uvmode] = 0
        if cap:
            f = self.bm.faces.new(top); f[self.layer] = s; f[self.uvmode] = 0
            f = self.bm.faces.new(list(reversed(bot))); f[self.layer] = s; f[self.uvmode] = 0

    def finish(self, uv_tile=2.0):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        for m in self.mats:
            me.materials.append(m)
        # slot por cara
        slot_attr = me.attributes.get('slot')
        if slot_attr:
            for i, poly in enumerate(me.polygons):
                poly.material_index = slot_attr.data[i].value
            me.attributes.remove(slot_attr)
        modes = []
        uv_attr = me.attributes.get('uvmode')
        if uv_attr:
            modes = [uv_attr.data[i].value for i in range(len(me.polygons))]
            me.attributes.remove(uv_attr)
        uv_project(me, uv_tile, modes)
        me.validate()
        return obj

def uv_project(me, tile, modes=None):
    """Proyeccion de caja escalada al mundo: la textura repite cada <tile> metros."""
    uv = me.uv_layers.new(name='UVMap') if not me.uv_layers else me.uv_layers.active
    data = uv.data
    CORNERS = ((0, 0), (1, 0), (1, 1), (0, 1))
    for pi, poly in enumerate(me.polygons):
        if modes and pi < len(modes) and modes[pi] == 1:
            for k, li in enumerate(poly.loop_indices):
                data[li].uv = CORNERS[k % 4]
            continue
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            if ax == 0:                       # cara mirando a X: usa Y,Z
                u, w = -v.y, v.z
            elif ax == 1:                     # cara mirando a Y: usa X,Z
                u, w = v.x, v.z
            else:                             # cara horizontal: usa X,Y
                u, w = v.x, v.y
            data[li].uv = (u / tile, w / tile)

def uv_fit(obj, bounds_axes=('x', 'z')):
    """UV 0..1 ajustado al bounding box (para banderas / planos con arte unico)."""
    me = obj.data
    uv = me.uv_layers.active or me.uv_layers.new(name='UVMap')
    co = [v.co for v in me.vertices]
    idx = {'x': 0, 'y': 1, 'z': 2}
    a, b = idx[bounds_axes[0]], idx[bounds_axes[1]]
    mina, maxa = min(c[a] for c in co), max(c[a] for c in co)
    minb, maxb = min(c[b] for c in co), max(c[b] for c in co)
    da, db = max(maxa - mina, 1e-6), max(maxb - minb, 1e-6)
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((v[a] - mina) / da, (v[b] - minb) / db)

# ─── export ───────────────────────────────────────────────────────────────────
def export(objs, filename):
    """Exporta .gltf + .bin + texturas en una carpeta compartida.

    Con GLB las imagenes van embebidas y cada modelo se trae su copia: wall_block
    aparecia 4 veces y moss_trim 5, y la escena iba a 25 de 31 texturas. En
    GLTF_SEPARATE los 12 modulos apuntan al mismo PNG en `tex/` y el motor lo carga
    una sola vez (son 13 texturas unicas).
    """
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
    path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format='GLTF_SEPARATE', export_texture_dir=TEX_OUT,
        use_selection=True, export_yup=True, export_apply=True,
        export_cameras=False, export_lights=False,
        export_animations=False, export_image_format='AUTO')
    base = os.path.splitext(path)[0]
    size = sum(os.path.getsize(f) for f in (path, base + '.bin') if os.path.exists(f))
    print('  -> %-28s %5d tris  %7.1f KB' % (filename, tris, size / 1024))
    return tris

# ─── helpers extra en Part ────────────────────────────────────────────────────
def _tube(self, p0, p1, r0, r1, sides, m, cap=True):
    """Cilindro/cono entre dos puntos cualesquiera (DCL local)."""
    s = self._slot(m)
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0).normalized()
    ref = Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    ring0, ring1 = [], []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        off = math.cos(a) * u + math.sin(a) * v
        ring0.append(self.bm.verts.new(B(*(p0 + off * r0))))
        ring1.append(self.bm.verts.new(B(*(p1 + off * r1))))
    for i in range(sides):
        j = (i + 1) % sides
        f = self.bm.faces.new([ring0[i], ring0[j], ring1[j], ring1[i]])
        f[self.layer] = s
        f[self.uvmode] = 0
    if cap and r1 > 1e-4:
        f = self.bm.faces.new(ring1); f[self.layer] = s; f[self.uvmode] = 0
    if cap and r0 > 1e-4:
        f = self.bm.faces.new(list(reversed(ring0))); f[self.layer] = s; f[self.uvmode] = 0

def _card(self, center, size, m, yaw=0.0, tilt=0.0):
    """Plano vertical con la textura entera (0..1): hojas, telas, cascadas."""
    cx, cy, cz = center
    w, h = size
    ca, sa = math.cos(yaw), math.sin(yaw)
    ct, st = math.cos(tilt), math.sin(tilt)
    pts = []
    for (ox, oy) in ((-w/2, 0), (w/2, 0), (w/2, h), (-w/2, h)):
        px = cx + ox * ca
        pz = cz + ox * sa + oy * st
        py = cy + oy * ct
        pts.append((px, py, pz))
    self.poly(pts, m, uvmode=1)

Part.tube = _tube
Part.card = _card

# ══════════════════════════════════════════════════════════════════════════════
#  MODULOS
#  Convencion: origen en el centro-abajo; la cara vista (hacia la camara) es -Z.
# ══════════════════════════════════════════════════════════════════════════════

WALL_W   = 8.0     # ancho de modulo de muro
WALL_H   = 4.12    # alto total con almenas (antes era un muro liso de 8 m)
WALL_D   = 1.0     # grosor del cuerpo

def build_floor():
    """Losa de patio de 16 x 10 m; se repite 4 veces a lo largo del pasillo."""
    p = Part('floor_slab')
    stone = mat('floor_stone', rough=0.9)
    p.box((0, -0.10, 0), (16, 0.20, 10), stone, skip=('-y',))
    # bordillo trasero (al pie del muro) y delantero
    p.box((0,  0.07,  4.70), (16, 0.14, 0.60), stone)
    p.box((0,  0.05, -4.80), (16, 0.10, 0.40), stone)
    o = p.finish(uv_tile=2.0)
    return [o]

def _crenellation(p, stone, y0, depth, width=WALL_W, n=4, broken=()):
    """Almenas: bloques separados sobre la cornisa; las de `broken` van a medias."""
    step = width / n
    for i in range(n):
        x = -width / 2 + step * (i + 0.5)
        h = 0.30 if i in broken else 0.66
        w = step * (0.48 if i in broken else 0.62)
        p.box((x, y0 + h / 2, 0), (w, h, depth), stone)

# Cada variante cambia sillares salientes, hiedra y almenas rotas: con 6 tramos
# en fila, una sola variante hacia un patron evidente cada 8 m.
WALL_VARIANTS = {
    'a': dict(blocks=((-2.4, 1.3, 1.2), (-0.6, 2.4, 0.9), (1.1, 1.0, 1.4),
                      (2.6, 2.6, 1.0), (3.2, 1.6, 0.8)),
              ivy=((-2.8, 2.2, 1.3), (1.4, 2.6, 1.0)),
              broken=()),
    'b': dict(blocks=((-3.0, 2.1, 1.0), (-1.4, 1.2, 1.3), (0.4, 2.7, 0.8),
                      (2.2, 1.5, 1.1)),
              ivy=((-0.6, 3.0, 1.6), (2.9, 1.8, 0.9)),
              broken=(1,)),
    'c': dict(blocks=((-3.3, 1.5, 0.9), (-1.0, 2.8, 1.2), (1.8, 1.9, 1.0),
                      (3.0, 1.1, 1.3), (0.2, 0.9, 0.9)),
              ivy=((-3.4, 1.9, 1.1), (0.2, 2.4, 1.4), (3.0, 1.6, 0.8)),
              broken=(2,)),
}

def build_wall(variant='a'):
    """Tramo de muro bajo con zocalo, cornisa, almenas, contrafuerte y hiedra."""
    v = WALL_VARIANTS[variant]
    p = Part('wall_segment_' + variant)
    stone = mat('wall_block', rough=0.88)
    ivy   = mat('moss_trim', alpha=True, rough=0.9)

    p.box((0, 0.45, 0.05), (WALL_W, 0.90, WALL_D + 0.30), stone)          # zocalo
    p.box((0, 2.05, 0.00), (WALL_W, 2.30, WALL_D), stone)                 # cuerpo
    p.box((0, 3.33, 0.00), (WALL_W, 0.26, WALL_D + 0.34), stone)          # cornisa
    _crenellation(p, stone, 3.46, WALL_D + 0.10, broken=v['broken'])
    p.box((-WALL_W / 2 + 0.5, 1.73, 0.05), (1.0, 3.46, WALL_D + 0.50), stone)  # contrafuerte

    # sillares que sobresalen: rompen el plano y recogen la luz de las antorchas
    for (bx, by, bw) in v['blocks']:
        p.box((bx, by, -WALL_D / 2 - 0.06), (bw, 0.46, 0.14), stone)

    # hiedra colgando de la cornisa (cards con alfa)
    for hx, hw, hh in v['ivy']:
        p.card((hx, 3.20 - hh, -WALL_D / 2 - 0.10), (hw, hh), ivy)
    o = p.finish(uv_tile=2.0)
    return [o]

def build_arch():
    """Modulo de puerta: dos pilares, arco de medio punto y remate almenado."""
    p = Part('wall_arch')
    stone = mat('wall_block', rough=0.88)
    ivy   = mat('moss_trim', alpha=True, rough=0.9)

    OPEN_HW, SPRING, R_IN, R_OUT = 1.70, 3.00, 1.70, 2.30
    PIER_H, DEPTH = 5.30, WALL_D + 0.10

    for sx in (-1, 1):
        cx = sx * (OPEN_HW + (WALL_W / 2 - OPEN_HW) / 2)
        w  = WALL_W / 2 - OPEN_HW
        p.box((cx, PIER_H / 2, 0), (w, PIER_H, DEPTH), stone)
        p.box((cx, 0.45, 0.05), (w + 0.25, 0.90, DEPTH + 0.30), stone)   # zocalo

    # dovelas del arco
    SEG = 9
    for i in range(SEG):
        a0 = math.pi * i / SEG
        a1 = math.pi * (i + 1) / SEG
        for z in (-DEPTH / 2 - 0.06, DEPTH / 2 + 0.06):
            p.poly([(R_IN * math.cos(a0), SPRING + R_IN * math.sin(a0), z),
                    (R_OUT * math.cos(a0), SPRING + R_OUT * math.sin(a0), z),
                    (R_OUT * math.cos(a1), SPRING + R_OUT * math.sin(a1), z),
                    (R_IN * math.cos(a1), SPRING + R_IN * math.sin(a1), z)][::1 if z < 0 else -1],
                   stone)
        # intrados y trasdos
        p.poly([(R_IN * math.cos(a0), SPRING + R_IN * math.sin(a0), -DEPTH / 2 - 0.06),
                (R_IN * math.cos(a1), SPRING + R_IN * math.sin(a1), -DEPTH / 2 - 0.06),
                (R_IN * math.cos(a1), SPRING + R_IN * math.sin(a1),  DEPTH / 2 + 0.06),
                (R_IN * math.cos(a0), SPRING + R_IN * math.sin(a0),  DEPTH / 2 + 0.06)], stone)
        p.poly([(R_OUT * math.cos(a0), SPRING + R_OUT * math.sin(a0),  DEPTH / 2 + 0.06),
                (R_OUT * math.cos(a1), SPRING + R_OUT * math.sin(a1),  DEPTH / 2 + 0.06),
                (R_OUT * math.cos(a1), SPRING + R_OUT * math.sin(a1), -DEPTH / 2 - 0.06),
                (R_OUT * math.cos(a0), SPRING + R_OUT * math.sin(a0), -DEPTH / 2 - 0.06)], stone)

    p.box((0, 5.55, 0), (WALL_W, 0.50, DEPTH), stone)                    # banda sobre el arco
    p.box((0, 5.93, 0), (WALL_W, 0.26, DEPTH + 0.34), stone)             # cornisa
    _crenellation(p, stone, 6.06, DEPTH + 0.10)
    p.card((-3.1, 4.70, -DEPTH / 2 - 0.12), (2.0, 1.1), ivy)
    o = p.finish(uv_tile=2.0)
    return [o]

def build_front_ledge():
    """Pretil de primer plano (z~17.3, en el borde de la plataforma): da profundidad al encuadre.

    Alto 0.62 m y en piedra oscura: la linea camara(y=2.7) -> borde del pretil pasa por
    debajo de los pies del heroe en el carril (z=22), asi que enmarca sin tapar la accion,
    y el tono frio lo separa del muro calido del fondo en vez de competir con el.
    """
    p = Part('front_ledge')
    dark = mat('roof_slate', rough=0.92)
    moss = mat('moss_trim', alpha=True, rough=0.9)
    p.box((0, 0.26, 0), (16, 0.52, 0.60), dark, skip=('+z', '-y'))
    p.box((0, 0.58, 0), (16, 0.12, 0.76), dark, skip=('+z',))
    for bx, bw in ((-5.6, 1.3), (-1.2, 1.0), (3.4, 1.5), (6.4, 0.9)):
        p.box((bx, 0.26, -0.33), (bw, 0.30, 0.08), dark)
    for mx, mw, mh in ((-6.2, 2.4, 0.45), (-0.4, 2.0, 0.34), (4.8, 2.8, 0.42)):
        p.card((mx, 0.56 - mh, -0.40), (mw, mh), moss)
    o = p.finish(uv_tile=2.0)
    return [o]

def build_brazier():
    """Pebetero: pie de piedra, cuenco con brasas y llama de 3 cards con alfa.

    La llama era un cono de geometria y parecia un cono de trafico; 3 cards cruzadas
    con `flame.png` leen como fuego desde cualquier angulo y cuestan 6 triangulos.
    """
    p = Part('brazier')
    stone = mat('roof_slate', rough=0.7, metal=0.1)
    fire  = mat('flame', alpha=True, rough=1.0, emissive_tex=(1.0, 0.55, 0.22, 2.4))
    coals = mat('embers', alpha=True, rough=1.0, emissive_tex=(1.0, 0.42, 0.14, 1.8))
    p.prism((0, 0.00, 0), 0.40, 0.22, 8, stone)
    p.prism((0, 0.22, 0), 0.20, 1.45, 8, stone, top_scale=1.15)
    p.prism((0, 1.60, 0), 0.26, 0.45, 8, stone, top_scale=1.75)          # cuenco
    p.poly([(-0.34, 2.02, -0.34), (0.34, 2.02, -0.34),
            (0.34, 2.02, 0.34), (-0.34, 2.02, 0.34)], coals, uvmode=1)   # brasas
    for i, yaw in enumerate((0.0, math.pi / 3, 2 * math.pi / 3)):
        p.card((0, 1.98, 0), (0.78 - 0.1 * i, 1.30 - 0.18 * i), fire, yaw=yaw)
    o = p.finish(uv_tile=1.0)
    return [o]

def build_banner():
    """Estandarte colgado: travesano + pano ondulado con alfa (2.5 m de caida)."""
    p = Part('banner')
    wood  = mat('wood_plank', rough=0.9)
    cloth = mat('banner_red', alpha=True, rough=0.95)
    p.box((0, 2.44, 0.06), (1.95, 0.12, 0.12), wood)
    STRIPS, W, H = 4, 1.60, 2.44
    for i in range(STRIPS):
        x0 = -W / 2 + W * i / STRIPS
        x1 = -W / 2 + W * (i + 1) / STRIPS
        z0 = -0.05 * math.sin(math.pi * i / STRIPS * 1.6)
        z1 = -0.05 * math.sin(math.pi * (i + 1) / STRIPS * 1.6)
        p.poly([(x0, 0, z0), (x1, 0, z1), (x1, H, z1), (x0, H, z0)], cloth, uvmode=1)
    o = p.finish(uv_tile=1.0)
    # el pano usa el PNG entero: ajusta las U por tira para no repetir el emblema
    me = o.data
    uv = me.uv_layers.active
    for poly in me.polygons:
        if len(poly.loop_indices) != 4:
            continue
        xs = [me.vertices[me.loops[li].vertex_index].co.x for li in poly.loop_indices]
        if max(xs) - min(xs) > 1.0:
            continue
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            u = (-v.x + W / 2) / W            # Blender x = -dcl x
            w = v.z / H
            uv.data[li].uv = (u, w)
    return [o]

def build_crate():
    """Caja de madera 1.1 m con refuerzos en aspa."""
    p = Part('crate')
    wood = mat('wood_plank', rough=0.9)
    S = 1.10
    p.box((0, S / 2, 0), (S, S, S), wood)
    for z, sgn in ((-S / 2 - 0.035, 1), (S / 2 + 0.035, -1)):
        for d in (1, -1):
            t, half = 0.085, S / 2 - 0.06
            nx, ny = d * 0.7071, 0.7071
            px, py = -ny * t, nx * t
            p.poly([(-half * d + px, S / 2 - half + py, z),
                    (half * d + px,  S / 2 + half + py, z),
                    (half * d - px,  S / 2 + half - py, z),
                    (-half * d - px, S / 2 - half - py, z)][::sgn], wood)
    for y in (0.07, S - 0.07):                                   # listones
        p.box((0, y, 0), (S + 0.03, 0.11, S + 0.03), wood)
    o = p.finish(uv_tile=1.1)
    return [o]

def build_barrel():
    """Barril abombado con dos aros."""
    p = Part('barrel')
    wood = mat('wood_plank', rough=0.9)
    iron = mat('roof_slate', rough=0.55, metal=0.3)
    p.prism((0, 0.00, 0), 0.34, 0.55, 10, wood, top_scale=1.26, cap=True)
    p.prism((0, 0.55, 0), 0.43, 0.55, 10, wood, top_scale=0.79, cap=True)
    for y in (0.22, 0.78):
        p.prism((0, y, 0), 0.445, 0.09, 10, iron, cap=False)
    o = p.finish(uv_tile=0.9)
    return [o]

def build_tree():
    """Arce rojo estilizado: tronco inclinado, ramas y cards de hojas con alfa."""
    p = Part('tree_red')
    bark   = mat('wood_plank', rough=0.95)
    leaves = mat('leaves_red', alpha=True, rough=0.9)
    p.tube((0, 0, 0), (0.35, 2.6, 0.15), 0.34, 0.20, 7, bark)
    branches = (((0.35, 2.6, 0.15), (1.5, 3.9, 0.5), 0.16, 0.07),
                ((0.35, 2.6, 0.15), (-1.2, 4.1, -0.2), 0.15, 0.07),
                ((0.35, 2.6, 0.15), (0.3, 4.6, -0.6), 0.14, 0.06),
                ((0.2, 1.7, 0.08), (-1.6, 2.9, 0.4), 0.13, 0.06))
    for a, b, r0, r1 in branches:
        p.tube(a, b, r0, r1, 5, bark)
    canopy = ((1.5, 3.6, 0.5, 3.4), (-1.3, 3.8, -0.2, 3.0), (0.3, 4.3, -0.6, 2.8),
              (-1.6, 2.7, 0.4, 2.4), (0.6, 4.9, 0.1, 2.6), (-0.4, 3.3, 0.9, 2.6))
    for i, (cx, cy, cz, w) in enumerate(canopy):
        for yaw in (0.0, math.pi / 2):
            p.card((cx, cy - w * 0.30, cz), (w, w * 0.78), leaves,
                   yaw=yaw + i * 0.4, tilt=0.12 * (-1) ** i)
    o = p.finish(uv_tile=1.0)
    return [o]

def build_bg_panel():
    """Telon de fondo lejano: 4 cards de 16 x 8 m con alfa, delante del cielo del motor.

    A 19 m de camara no hay sitio para un castillo de verdad, asi que la distancia va
    pintada (perspectiva aerea) en `bg_far_a..d.png`. Origen en el centro-abajo.
    """
    p = Part('bg_panel')
    W, H = 16.0, 11.0   # hasta el suelo: por el vano del arco se veia el canto del panel
    for i, suffix in enumerate('abcd'):
        m = mat('bg_far_' + suffix, alpha=True, rough=1.0)
        x0 = -32.0 + W * i
        x1 = x0 + W
        p.poly([(x0, 0, 0), (x1, 0, 0), (x1, H, 0), (x0, H, 0)], m, uvmode=1)
    o = p.finish(uv_tile=1.0)
    return [o]

# ─── main ─────────────────────────────────────────────────────────────────────
MODULES = (
    ('floor_slab.gltf',  build_floor),
    ('wall_segment_a.gltf', lambda: build_wall('a')),
    ('wall_segment_b.gltf', lambda: build_wall('b')),
    ('wall_segment_c.gltf', lambda: build_wall('c')),
    ('wall_arch.gltf',   build_arch),
    ('front_ledge.gltf', build_front_ledge),
    ('brazier.gltf',     build_brazier),
    ('banner.gltf',      build_banner),
    ('crate.gltf',       build_crate),
    ('barrel.gltf',      build_barrel),
    ('tree_red.gltf',    build_tree),
    ('bg_panel.gltf',    build_bg_panel),
)

def main():
    print('Texturas: %s' % TEX_DIR)
    print('Salida  : %s' % OUT_DIR)
    total = 0
    for filename, fn in MODULES:
        wipe()
        _mat_cache.clear()
        objs = fn()
        total += export(objs, filename)
    print('TOTAL %d triangulos en %d modulos' % (total, len(MODULES)))

main()
