import {
  engine, Entity, Transform, MeshRenderer, Material, MaterialTransparencyMode, Tween, EasingFunction
} from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { LANE_Z } from './config'

/**
 * Visuals for Wolx's ground shockwave (textured crest + trail) and landing impact (ring, cracks, splash).
 * Purely cosmetic: gameplay (position, hitbox, damage) stays in ShockWaves / campaign.
 * Textures come from tools/gen_shockwave_fx.py. Emissive stays low so magenta reads instead of white.
 */
const FX = 'assets/images/fx/'
const TINT = Color3.create(1, 0.4, 0.88)
const FLAT = Quaternion.fromEulerDegrees(90, 0, 0)
const SIDE = Quaternion.fromEulerDegrees(0, 90, 0)
const FADE_OUT = 0.3
const TRAIL_GROW = 0.18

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

/** Travelling crest: crossed crest planes, spinning core and trailing energy. */
export class WaveCrest {
  private readonly root = engine.addEntity()
  private readonly parts: Part[]
  private readonly core: Part
  private readonly ribbon: Part
  private readonly streak: Part
  private age = 0
  private alpha = 1

  constructor(x: number, floorY: number, private readonly dir: number) {
    Transform.create(this.root, { position: Vector3.create(x, floorY, LANE_Z) })
    const trail = dir >= 0 ? 'shock_trail_R.png' : 'shock_trail_L.png'
    this.ribbon = part(this.root, trail, Vector3.create(0, 0.28, 0.06), Vector3.create(0, 0.55, 1), undefined, 1.2)
    this.streak = part(this.root, trail, Vector3.create(0, 0.02, 0), Vector3.create(0, 1.1, 1), FLAT, 1)
    this.core = part(this.root, 'charge-crystal.png', Vector3.create(0, 0.25, -0.04), Vector3.create(0.65, 0.58, 1), undefined, 1.2)
    this.parts = [
      this.ribbon, this.streak, this.core,
      part(this.root, 'shock_crest.png', Vector3.create(0, 0.42, 0), Vector3.create(1.1, 0.85, 1)),
      part(this.root, 'shock_crest.png', Vector3.create(0, 0.42, 0), Vector3.create(1.1, 0.85, 1), SIDE)
    ]
  }

  /** x: gameplay position; life: seconds left before ShockWaves drops the wave. */
  update(x: number, dt: number, life: number) {
    this.age += dt
    Transform.getMutable(this.root).position.x = x
    Transform.getMutable(this.core.e).rotation = Quaternion.fromEulerDegrees(0, 0, this.age * 540 * this.dir)
    const grow = Math.min(1, this.age / TRAIL_GROW)
    this.stretch(this.ribbon, 2.2 * grow)
    this.stretch(this.streak, 2.6 * grow)
    const k = Math.max(0, Math.min(1, life / FADE_OUT))
    if (k < this.alpha - 0.02) {
      this.alpha = k
      for (const p of this.parts) paint(p, k)
    }
  }

  private stretch(p: Part, len: number) {
    const t = Transform.getMutable(p.e)
    t.scale.x = len
    t.position.x = -this.dir * (len / 2 - 0.15)
  }

  remove() {
    for (const p of this.parts) engine.removeEntity(p.e)
    engine.removeEntity(this.root)
  }
}

// ── landing impact ──
type Impact = { root: Entity; ring: Part; crack: Part; splash: Part; size: number; age: number }
const impacts: Impact[] = []
const IMPACT = { ringDur: 0.55, splashDur: 0.5, crackDur: 1.1 }

/** Ground ring + cracks + upward splash at a landing point; size 1 = duel Wolx, scale up for the giant. */
export function spawnImpact(x: number, floorY: number, size = 1) {
  const root = engine.addEntity()
  Transform.create(root, { position: Vector3.create(x, floorY, LANE_Z) })
  const ring = part(root, 'fractured-ring.png', Vector3.create(0, 0.04, 0), Vector3.create(0.4 * size, 0.4 * size, 1), FLAT, 1.3)
  const crack = part(root, 'shock_crack.png', Vector3.create(0, 0.03, 0), Vector3.create(2.4 * size, 2.4 * size, 1), FLAT, 1.1)
  // Splash sits just behind the lane so Wolx and the hero stay in front of it.
  const splash = part(root, 'shock_splash.png', Vector3.create(0, 0.15 * size, 0.4), Vector3.create(1, 0.3, 1), undefined, 1.3)
  Tween.createOrReplace(ring.e, {
    mode: Tween.Mode.Scale({ start: Vector3.create(0.4 * size, 0.4 * size, 1), end: Vector3.create(3.4 * size, 3.4 * size, 1) }),
    duration: IMPACT.ringDur * 1000,
    easingFunction: EasingFunction.EF_EASEOUTQUAD
  })
  Tween.createOrReplace(splash.e, {
    mode: Tween.Mode.Move({ start: Vector3.create(0, 0.15 * size, 0.4), end: Vector3.create(0, 0.7 * size, 0.4) }),
    duration: IMPACT.splashDur * 1000,
    easingFunction: EasingFunction.EF_EASEOUTQUAD
  })
  impacts.push({ root, ring, crack, splash, size, age: 0 })
  splashScale(splash, size, 0)
}

function splashScale(p: Part, size: number, k: number) {
  const s = 0.4 + 0.6 * Math.sqrt(k)
  Transform.getMutable(p.e).scale = Vector3.create(3 * size * s, 1.4 * size * s, 1)
}

function removeImpact(i: Impact) {
  for (const p of [i.ring, i.crack, i.splash]) engine.removeEntity(p.e)
  engine.removeEntity(i.root)
}

engine.addSystem((dt: number) => {
  for (let n = impacts.length - 1; n >= 0; n--) {
    const i = impacts[n]
    i.age += dt
    if (i.age >= IMPACT.crackDur) {
      removeImpact(i)
      impacts.splice(n, 1)
      continue
    }
    paint(i.ring, Math.max(0, 1 - i.age / IMPACT.ringDur))
    const sk = Math.min(1, i.age / IMPACT.splashDur)
    paint(i.splash, 1 - sk)
    splashScale(i.splash, i.size, sk)
    // Cracks hold briefly, then fade out.
    paint(i.crack, Math.min(1, 1.6 * (1 - i.age / IMPACT.crackDur)))
  }
})

/** Removes every live impact (reset / checkpoint / end of fight). */
export function clearImpacts() {
  for (const i of impacts) removeImpact(i)
  impacts.length = 0
}
