import {
  engine, Entity, Transform, MeshRenderer, Material, MaterialTransparencyMode, Billboard, BillboardMode
} from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { ENEMY, LANE_Z } from './config'

/**
 * Visuals for the Spitter's spore bomb (in flight) and its ground burst. Purely cosmetic:
 * trajectory, blast radius and damage stay in projectiles.ts. Textures: tools/gen_spore_fx.py.
 */
const FX = 'assets/images/fx/'
const TINT = Color3.create(1, 0.45, 0.92)
const FLAT = Quaternion.fromEulerDegrees(90, 0, 0)
/** Borde visible de fractured-ring.png respecto a la mitad del sprite. */
const RING_EDGE = 0.78
const TRAIL_LEN = 1.1

type Part = { e: Entity; tex: string; glow: number }

function part(parent: Entity, tex: string, pos: Vector3, scale: Vector3, rotation = Quaternion.Identity(), glow = 1.4): Part {
  const e = engine.addEntity()
  Transform.create(e, { parent, position: pos, scale, rotation })
  MeshRenderer.setPlane(e)
  const p = { e, tex: FX + tex, glow }
  paint(p, 1)
  return p
}

function paint(p: Part, k: number) {
  const texture = Material.Texture.Common({ src: p.tex })
  Material.setPbrMaterial(p.e, {
    texture,
    emissiveTexture: texture,
    albedoColor: Color4.create(TINT.r, TINT.g, TINT.b, k),
    emissiveColor: TINT,
    emissiveIntensity: p.glow * k,
    transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
    castShadows: false
  })
}

/** Spore in flight on an existing projectile entity: spinning seed, pulsing halo, trail along the velocity. 3 child entities. */
export class SporeBomb {
  private readonly core: Part
  private readonly halo: Part
  private readonly trail: Part
  private age = 0

  constructor(private readonly root: Entity) {
    // Same convention as the fist sprites: Y billboard keeps local +x on world +x for the side camera.
    Billboard.createOrReplace(root, { billboardMode: BillboardMode.BM_Y })
    this.trail = part(root, 'spore_trail.png', Vector3.Zero(), Vector3.create(0, 0.32, 1), undefined, 1.1)
    this.halo = part(root, 'spore_halo.png', Vector3.create(0, 0, -0.01), Vector3.create(1, 1, 1), undefined, 1.2)
    this.core = part(root, 'spore_core.png', Vector3.create(0, 0, -0.02), Vector3.create(0.6, 0.6, 1), undefined, 1.8)
  }

  update(vx: number, vy: number, dt: number) {
    this.age += dt
    Transform.getMutable(this.core.e).rotation = Quaternion.fromEulerDegrees(0, 0, -this.age * 420 * Math.sign(vx || 1))
    const pulse = 0.9 + 0.18 * Math.sin(this.age * 16)
    Transform.getMutable(this.halo.e).scale = Vector3.create(pulse, pulse, 1)
    // Trail head sits on the spore, tail points back along the parabola.
    const len = TRAIL_LEN * Math.min(1, this.age / 0.15)
    const a = Math.atan2(vy, vx)
    const t = Transform.getMutable(this.trail.e)
    t.rotation = Quaternion.fromEulerDegrees(0, 0, (a * 180) / Math.PI)
    t.position = Vector3.create(-Math.cos(a) * len / 2, -Math.sin(a) * len / 2, 0)
    t.scale.x = len
  }

  remove() {
    for (const p of [this.core, this.halo, this.trail]) engine.removeEntity(p.e)
  }
}

// ── ground burst ──
type Burst = { root: Entity; flash: Part; ring: Part; splash: Part; motes: Part; age: number }
const bursts: Burst[] = []
const DUR = { flash: 0.2, ring: 0.45, total: 0.55 }
const RING_END = (2 * ENEMY.spitter.blastRadius) / RING_EDGE

/** Flash + ground ring reaching the blast radius + rising petals and motes. 5 entities, ~0.55 s. */
export function spawnSporeBurst(x: number, floorY: number) {
  const root = engine.addEntity()
  Transform.create(root, { position: Vector3.create(x, floorY, LANE_Z) })
  bursts.push({
    root,
    ring: part(root, 'fractured-ring.png', Vector3.create(0, 0.04, 0), Vector3.create(0.3, 0.3, 1), FLAT, 1.4),
    // Splash and motes sit just behind the lane so the hero stays in front of them.
    splash: part(root, 'spore_splash.png', Vector3.create(0, 0.1, 0.3), Vector3.create(1, 0.5, 1), undefined, 1.3),
    motes: part(root, 'spore_motes.png', Vector3.create(0, 0.5, 0.35), Vector3.create(1.8, 1.8, 1), undefined, 1.3),
    flash: part(root, 'spore_flash.png', Vector3.create(0, 0.35, -0.05), Vector3.create(0.6, 0.6, 1), undefined, 2),
    age: 0
  })
}

function removeBurst(b: Burst) {
  for (const p of [b.flash, b.ring, b.splash, b.motes]) engine.removeEntity(p.e)
  engine.removeEntity(b.root)
}

engine.addSystem((dt: number) => {
  for (let n = bursts.length - 1; n >= 0; n--) {
    const b = bursts[n]
    b.age += dt
    if (b.age >= DUR.total) {
      removeBurst(b)
      bursts.splice(n, 1)
      continue
    }
    const k = b.age / DUR.total
    // Flash: pops big then shrinks away.
    const fk = Math.min(1, b.age / DUR.flash)
    const fs = 0.6 + 1.4 * Math.sin(Math.min(1, fk * 1.6) * Math.PI * 0.5)
    Transform.getMutable(b.flash.e).scale = Vector3.create(fs, fs, 1)
    paint(b.flash, 1 - fk)
    // Ring: ease-out to exactly the damage radius, then fades.
    const rk = Math.min(1, b.age / DUR.ring)
    const rs = 0.3 + (RING_END - 0.3) * (1 - (1 - rk) * (1 - rk))
    Transform.getMutable(b.ring.e).scale = Vector3.create(rs, rs, 1)
    paint(b.ring, Math.min(1, 1.6 * (1 - k)))
    // Petals open upward, motes drift up; both fade out.
    const sk = Math.sqrt(k)
    const st = Transform.getMutable(b.splash.e)
    st.scale = Vector3.create(1 + 1.6 * sk, 0.5 + 0.9 * sk, 1)
    st.position.y = st.scale.y / 2 - 0.05
    paint(b.splash, 1 - k)
    Transform.getMutable(b.motes.e).position.y = 0.5 + 0.7 * k
    paint(b.motes, Math.min(1, 2 * (1 - k)))
  }
})

/** Removes every live burst (reset / clearProjectiles). */
export function clearSporeFx() {
  for (const b of bursts) removeBurst(b)
  bursts.length = 0
}
