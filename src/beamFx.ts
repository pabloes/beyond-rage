import {
  engine, Entity, Transform, MeshRenderer, Tween, TweenLoop, TweenSequence,
  EasingFunction, TextureWrapMode
} from '@dcl/sdk/ecs'
import { Color3, Quaternion, Vector2, Vector3 } from '@dcl/sdk/math'
import { gs } from './gameState'
import { setFxMaterial as paint } from './fxSprite'

/**
 * Visuals for Wolx's beam: textured crossed planes with scrolling UVs, a mouth orb, a contracting
 * charge ring and a ground impact flash. Purely cosmetic: gameplay keeps reading Transform of the
 * root entity, and every visual lives in children, so remove with removeBeamFx (with children).
 * Grayscale textures let each attack retain its own tint.
 */
const FLAT = Quaternion.fromEulerDegrees(90, 0, 0)

function child(parent: Entity, position: Vector3, scale: Vector3, rotation = Quaternion.Identity()) {
  const e = engine.addEntity()
  Transform.create(e, { parent, position, scale, rotation })
  return e
}

function plane(parent: Entity, position: Vector3, scale: Vector3, rotation?: Quaternion) {
  const e = child(parent, position, scale, rotation)
  MeshRenderer.setPlane(e)
  return e
}

/** Removes a beam/orb/flash root and all its visual children. */
export function removeBeamFx(e: Entity | null | undefined) {
  if (e !== null && e !== undefined) engine.removeEntityWithChildren(e)
}

/**
 * Dresses a gameplay beam root (unit mesh space: X = length, Y = height, Z = thickness, set by its
 * scale) with a camera-facing energy band, a crossed top plane and a
 * pulsing halo. `dir` (+1/-1) sets the UV flow direction. `ends` = [length, height, thickness] in
 * metres when the root scale is fixed, to add an undistorted muzzle orb and end flare. `girth`
 * thickens the visuals without touching the root box; the halo grows less so its glow stays high.
 */
export function dressBeam(root: Entity, color: Color3, dir: number, ends?: [number, number, number], girth = 1) {
  const flow = (e: Entity, speed: number) =>
    Tween.setTextureMoveContinuous(e, Vector2.create(-dir, 0), speed)
  const band = plane(root, Vector3.Zero(), Vector3.create(1, girth, 1))
  paint(band, 'fractured-beam', color, 1, 1.8, TextureWrapMode.TWM_REPEAT)
  flow(band, 1.6)
  const top = plane(root, Vector3.Zero(), Vector3.create(1, 0.7 * girth, 1), FLAT)
  paint(top, 'fractured-beam', color, 0.9, 1.4, TextureWrapMode.TWM_REPEAT)
  flow(top, 1.2)
  const haloGirth = 1 + (girth - 1) * 0.4
  const halo = plane(root, Vector3.create(0, 0, 0.02), Vector3.create(1, 1.25 * haloGirth, 1))
  paint(halo, 'beam_core', color, 0.35, 0.65)
  pulse(halo, Vector3.create(1, 1.05 * haloGirth, 1), Vector3.create(1, 1.45 * haloGirth, 1), 140)
  if (!ends) return
  const [length, height, thickness] = ends
  const unit = (s: number) => Vector3.create(s / length, s / height, s / thickness)
  const muzzle = plane(root, Vector3.create(-dir * 0.5, 0, -0.6), unit(height * 0.9))
  paint(muzzle, 'charge-crystal', color, 1, 1.6)
  pulse(muzzle, unit(height * 0.8), unit(height * 1.05), 110)
  const flare = plane(root, Vector3.create(dir * 0.5, 0, -0.6), unit(height * 0.8))
  paint(flare, 'combat-burst', color, 0.9, 1.4)
  pulse(flare, unit(height * 0.6), unit(height * 0.95), 90)
}

function pulse(e: Entity, a: Vector3, b: Vector3, ms: number) {
  Tween.createOrReplace(e, {
    mode: Tween.Mode.Scale({ start: a, end: b }),
    duration: ms,
    easingFunction: EasingFunction.EF_EASESINE
  })
  TweenSequence.createOrReplace(e, { sequence: [], loop: TweenLoop.TL_YOYO })
}

/** Glowing orb (+ spinning ring) facing the side camera; recolour with setOrbColor. */
export function createOrb(position: Vector3, size: number, color: Color3) {
  const root = engine.addEntity()
  Transform.create(root, { position })
  const orb = plane(root, Vector3.Zero(), Vector3.create(size, size, 1))
  pulse(orb, Vector3.create(size * 0.85, size * 0.85, 1), Vector3.create(size * 1.1, size * 1.1, 1), 160)
  const ring = plane(root, Vector3.create(0, 0, -0.02), Vector3.create(size * 1.3, size * 1.3, 1))
  Tween.setRotateContinuous(ring, Quaternion.fromEulerDegrees(0, 0, 1), 220)
  orbs.set(root, [orb, ring])
  setOrbColor(root, color, 2)
  return root
}

const orbs = new Map<Entity, [Entity, Entity]>()

export function setOrbColor(root: Entity, color: Color3, glow: number) {
  const parts = orbs.get(root)
  if (!parts) return
  paint(parts[0], 'charge-crystal', color, 1, glow)
  paint(parts[1], 'fractured-ring', color, 0.8, glow * 0.8)
}

export function removeOrb(root: Entity | undefined) {
  if (root === undefined) return
  orbs.delete(root)
  removeBeamFx(root)
}

/** Ground impact flash lying on the floor plus an upright burst; move it with Transform of the root. */
export function createImpactFlash(position: Vector3, size: number, color: Color3) {
  const root = engine.addEntity()
  Transform.create(root, { position })
  const ground = plane(root, Vector3.create(0, 0.03, 0), Vector3.create(size * 1.6, size * 1.6, 1), FLAT)
  paint(ground, 'combat-burst', color, 1, 1.4)
  const burst = plane(root, Vector3.create(0, size * 0.45, -0.1), Vector3.create(size, size, 1))
  paint(burst, 'combat-burst', color, 0.95, 1.6)
  pulse(burst, Vector3.create(size * 0.75, size * 0.75, 1), Vector3.create(size * 1.15, size * 1.15, 1), 80)
  return root
}

/** Charge warning at the mouth: a textured orb that swells while two rings contract onto it. */
export class BeamChargeRing {
  readonly lives = gs.lives
  private readonly root = engine.addEntity()
  private readonly orb: Entity
  private readonly rings: Entity[]

  constructor(origin: Vector3, private readonly radius: number, private readonly color: Color3) {
    Transform.create(this.root, { position: origin })
    this.orb = plane(this.root, Vector3.create(0, 0, -0.05), Vector3.One())
    this.rings = [
      plane(this.root, Vector3.Zero(), Vector3.One()),
      plane(this.root, Vector3.create(0, 0, 0.02), Vector3.One())
    ]
    Tween.setRotateContinuous(this.rings[0], Quaternion.fromEulerDegrees(0, 0, 1), 160)
    Tween.setRotateContinuous(this.rings[1], Quaternion.fromEulerDegrees(0, 0, -1), 100)
    this.update(0)
  }

  update(progress: number) {
    const ring = 2 * this.radius * (1 - 0.85 * progress)
    const orb = this.radius * (0.25 + 0.75 * progress)
    Transform.getMutable(this.rings[0]).scale = Vector3.create(ring, ring, 1)
    Transform.getMutable(this.rings[1]).scale = Vector3.create(ring * 0.7, ring * 0.7, 1)
    Transform.getMutable(this.orb).scale = Vector3.create(orb, orb, 1)
    const glow = 1 + 1.6 * progress
    paint(this.rings[0], 'fractured-ring', this.color, 0.5 + 0.5 * progress, glow)
    paint(this.rings[1], 'fractured-ring', this.color, 0.35 + 0.5 * progress, glow)
    paint(this.orb, 'charge-crystal', this.color, 0.6 + 0.4 * progress, glow)
  }

  remove() {
    engine.removeEntityWithChildren(this.root)
  }
}
