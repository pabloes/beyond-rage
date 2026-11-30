"""
Disposicion del escenario de castillo (fuente unica de verdad).

La usan `tools/preview_castle.py` (render en Blender) y
`tools/gen_castle_composite.py` (escribe assets/scene/main.composite),
asi que lo que se ve en el render es lo que se ve en la escena.

Coordenadas DCL: X a lo largo del castillo (0..96), Y altura, Z profundidad (0..32).
La camara esta en z=11.6 mirando a +Z, el carril de juego en z=22.
"""

LANE_Z      = 22.0
WALL_Z      = 25.5     # plano del muro (coincide con el collider invisible)
WALL_FRONT  = 25.0     # cara vista del muro
PROP_Z      = 24.45    # props al pie del muro, detras de la barrera (z=23.8)
TREE_Z      = 27.6     # arboles detras del muro
BG_Z        = 30.8     # telon de fondo pintado

# (modulo, x, y, z, escala, rotY_grados)
LAYOUT = []

def add(module, x, y, z, scale=1.0, rot=0.0, light=None, name=None):
    LAYOUT.append(dict(module=module, x=x, y=y, z=z, scale=scale, rot=rot,
                       light=light, name=name))

# ── suelo del patio: 4 losas de 16 x 10 ───────────────────────────────────────
for i, x in enumerate((8, 24, 40, 56)):
    add('floor_slab', x, 0, LANE_Z, name='Floor Slab %d' % (i + 1))

# ── muro bajo: 5 tramos lisos + 3 modulos de arco, 8 m cada uno ───────────────
# x=60 es tramo liso a proposito: ahi esta la puerta del boss (x=62.6) y un arco
# dejaria el pilar derecho justo delante de ella.
WALL_ORDER = 'abcacb'
for i, x in enumerate((4, 12, 28, 36, 52, 60)):
    add('wall_segment_' + WALL_ORDER[i], x, 0, WALL_Z, name='Wall %d' % (i + 1))
for i, x in enumerate((20, 44)):
    add('wall_arch', x, 0, WALL_Z, name='Arch %d' % (i + 1))

# ── pretil de primer plano ────────────────────────────────────────────────────
for i, x in enumerate((8, 24, 40, 56)):
    add('front_ledge', x, 0, 17.3, name='Front Ledge %d' % (i + 1))

# ── pebeteros (con luz calida propia) ─────────────────────────────────────────
TORCH = dict(color=(1.0, 0.62, 0.30), intensity=14000, range=14)
for i, x in enumerate((6, 18, 30, 42, 54, 62)):
    add('brazier', x, 0, PROP_Z - 0.15, light=TORCH, name='Brazier %d' % (i + 1))

# ── estandartes: en los arcos cuelgan dentro del vano ─────────────────────────
for i, (x, y) in enumerate(((10, 0.70), (20, 1.90), (34, 0.70), (44, 1.90), (61.5, 0.70))):
    add('banner', x, y, 24.80, name='Banner %d' % (i + 1))

# ── cajas y barriles ──────────────────────────────────────────────────────────
for i, (x, y, rot) in enumerate(((3.2, 0, 8), (3.3, 1.1, -14), (25.6, 0, -6),
                                 (48.5, 0, 11), (57.4, 0, -4))):
    add('crate', x, y, PROP_Z, rot=rot, name='Crate %d' % (i + 1))
for i, (x, rot) in enumerate(((4.6, 0), (26.9, 20), (27.8, -35), (49.8, 12), (58.4, 25))):
    add('barrel', x, 0, PROP_Z - 0.25, rot=rot, name='Barrel %d' % (i + 1))

# ── arces rojos detras del muro ───────────────────────────────────────────────
for i, (x, s, rot) in enumerate(((5.0, 1.15, 20), (15.0, 0.95, -60), (33.0, 1.25, 130),
                                 (50.0, 1.0, 40), (62.8, 1.1, -110))):
    add('tree_red', x, 0, TREE_Z, scale=s, rot=rot, name='Tree %d' % (i + 1))

# ── telon de fondo pintado (1 entidad, 8 tris, delante del cielo del motor) ──
add('bg_panel', 32.0, 0.0, BG_Z, name='Far Backdrop')

# ── sala del trono: patio hasta x=64, extremo de la sala en x=96 ────────────
THRONE_WALL_Z = 27.1
THRONE_X = 89.0
for i, x in enumerate((72, 88), 1):
    add('throne_floor', x, 0, LANE_Z, name='Throne Floor %d' % i)
    add('throne_ledge', x, 0, 17.3, name='Throne Ledge %d' % i)
add('throne_runner', 80, 0, LANE_Z, name='Throne Carpet')

for i, x in enumerate((68.5, 77.5), 1):
    add('throne_gallery', x, 0, THRONE_WALL_Z, name='Throne Gallery %d' % i)
    add('banner', x, 1.35, 26.05, scale=1.42, name='Throne Banner %d' % i)
add('throne_apse', THRONE_X, 0, THRONE_WALL_Z, name='Throne Stained Glass Wall')
add('throne_portal', 64.35, 0, LANE_Z, name='Throne Entrance Portal')
add('throne_end', 95.72, 0, LANE_Z, name='Throne End Wall')
add('royal_throne', THRONE_X, 0, 25.28, name='Royal Throne')

THRONE_TORCH = dict(color=(1.0, 0.52, 0.22), intensity=12500, range=9)
for i, x in enumerate((66.5, 73.6, 82.65, 94.05), 1):
    add('brazier', x, 0, 24.64, light=THRONE_TORCH, name='Throne Brazier %d' % i)

# ── puerta cerrada del inicio (frena «Left Wall»; al final: no renumera) ──
add('entry_gate', 0.5, 0, LANE_Z, rot=180, name='Entry Gate')
