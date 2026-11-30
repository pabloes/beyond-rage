import { engine, Entity, Transform, MeshRenderer, Material, MaterialTransparencyMode } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { LANE_Z } from './config'

/**
 * Rift portal to The Other Side (castle, after Wolx's defeat) and the flash that swallows Wolx.
 * Purely cosmetic: boss.ts owns the crossing trigger and when Wolx is hidden.
 * Textures from tools/gen_rift_portal.py. Emissive stays ≤ 1.5 or the colours burn to white.
 * The side camera looks toward +z (smaller z = nearer): portal layers stay behind the lane
 * (z ≥ LANE_Z + 0.4) spaced in z so they sort cleanly; the swallow flash sits in front of Wolx.
 */
const FX = 'assets/images/fx/'
const TEX = {
  core: FX + 'rift_core.png', rimA: FX + 'rift_rim_a.png', rimB: FX + 'rift_rim_b.png',
  halo: FX + 'rift_halo.png', flash: FX + 'rift_flash.png', ground: FX + 'rift_ground.png', spark: FX + 'rift_spark.png'
}
const MAX_GLOW = 1.5
const FLAT = Quaternion.fromEulerDegrees(90, 0, 0)
const W = 2.4
const H = 4.4
const CY = H / 2
const Z = {
  spark: LANE_Z + 0.42, flash: LANE_Z + 0.46, rim: LANE_Z + 0.5, core: LANE_Z + 0.55,
  halo: LANE_Z + 0.62, ground: LANE_Z + 0.6
}
const TINT = {
  core: Color3.create(0.85, 0.7, 1), rim: Color3.create(1, 0.55, 0.95), halo: Color3.create(1, 0.3, 0.75),
  flash: Color3.create(1, 0.75, 0.95), ground: Color3.create(1, 0.4, 0.85), spark: Color3.create(1, 0.6, 0.9)
}
const OPEN = { line: 0.25, total: 0.9, flash: 0.55, haloFrom: 0.3 }
const SWALLOW = { grow: 0.3, hideAt: 0.4, shrinkFrom: 0.6, shrinkDur: 0.8 }
const SPARKS = 10

const clamp01 = (v: number) => Math.max(0, Math.min(1, v))
const easeOutCubic = (v: number) => 1 - Math.pow(1 - v, 3)
const easeInCubic = (v: number) => v * v * v
const easeOutBack = (v: number) => 1 + 2.70158 * Math.pow(v - 1, 3) + 1.70158 * Math.pow(v - 1, 2)
const rand = (a: number, b: number) => a + Math.random() * (b - a)

type Part = { e: Entity; tex: string; tint: Color3; glow: number; k: number; g: number }

function part(parent: Entity, tex: string, pos: Vector3, tint: Color3, glow: number, rotation = Quaternion.Identity()): Part {
  const e = engine.addEntity()
  Transform.create(e, { parent, position: pos, scale: Vector3.Zero(), rotation })
  MeshRenderer.setPlane(e)
  const p = { e, tex, tint, glow, k: -1, g: -1 }
  paint(p, 0)
  return p
}

/** Reassigns the material only when alpha/glow move past a threshold or the texture changes. */
function paint(p: Part, alpha: number, glow = p.glow, tex = p.tex) {
  const k = clamp01(alpha)
  const g = Math.min(MAX_GLOW, glow)
  if (p.k >= 0 && tex === p.tex && Math.abs(k - p.k) < 0.02 && Math.abs(g - p.g) < 0.03 && (k > 0 || p.k === 0)) return
  p.k = k
  p.g = g
  p.tex = tex
  const texture = Material.Texture.Common({ src: tex })
  Material.setPbrMaterial(p.e, {
    texture,
    emissiveTexture: texture,
    albedoColor: Color4.create(1, 1, 1, k),
    emissiveColor: p.tint,
    emissiveIntensity: g * k,
    transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
    castShadows: false
  })
}

function size(p: Part, x: number, y: number) {
  Transform.getMutable(p.e).scale = Vector3.create(x, y, 1)
}

// ── portal ──
type Spark = { p: Part; x: number; y: number; vx: number; vy: number; s: number; life: number; age: number }
type Portal = {
  root: Entity; x: number; age: number
  ground: Part; halo: Part; core: Part; rim: Part; flash: Part | null; sparks: Spark[]
  flickerT: number; rimB: boolean; rimGlow: number
}
let portal: Portal | null = null

/** Opens the rift at x (bottom on the floor, ≈ W × H once open) with its ~0.9 s tear-open animation. */
export function openRiftPortal(x: number) {
  closeRiftPortal()
  const root = engine.addEntity()
  Transform.create(root, { position: Vector3.create(x, 0, 0) })
  const at = (y: number, z: number) => Vector3.create(0, y, z)
  portal = {
    root, x, age: 0,
    ground: part(root, TEX.ground, at(0.03, Z.ground), TINT.ground, 1, FLAT),
    halo: part(root, TEX.halo, at(CY, Z.halo), TINT.halo, 1.1),
    core: part(root, TEX.core, at(CY, Z.core), TINT.core, 1.1),
    rim: part(root, TEX.rimA, at(CY, Z.rim), TINT.rim, 1.3),
    flash: part(root, TEX.flash, at(CY, Z.flash), TINT.flash, MAX_GLOW),
    // Staggered start so embers don't all spawn together.
    sparks: Array.from({ length: SPARKS }, () => ({
      p: part(root, TEX.spark, at(0, Z.spark), TINT.spark, 1.3), x: 0, y: 0, vx: 0, vy: 0, s: 0, life: 1, age: -rand(0.3, 1.4)
    })),
    flickerT: 0, rimB: false, rimGlow: 1.3
  }
}

/** x of the open portal, or null when there is none. */
export function riftPortalX(): number | null {
  return portal ? portal.x : null
}

export function closeRiftPortal() {
  if (!portal) return
  for (const p of [portal.ground, portal.halo, portal.core, portal.rim, portal.flash]) if (p) engine.removeEntity(p.e)
  for (const s of portal.sparks) engine.removeEntity(s.p.e)
  engine.removeEntity(portal.root)
  portal = null
}

/** 0..1 envelope while Wolx is being swallowed; makes the portal flare. */
function swallowBoost() {
  if (!swallow) return 0
  const t = swallow.age
  if (t < SWALLOW.grow) return t / SWALLOW.grow
  if (t < SWALLOW.shrinkFrom) return 1
  return 1 - clamp01((t - SWALLOW.shrinkFrom) / SWALLOW.shrinkDur)
}

function updatePortal(P: Portal, dt: number) {
  P.age += dt
  const t = P.age
  const boost = swallowBoost()

  // Tear: a thin line rips open vertically, then widens with overshoot; afterwards it breathes.
  const hk = easeOutCubic(clamp01(t / OPEN.line))
  const wk = t < OPEN.line ? 0 : easeOutBack(clamp01((t - OPEN.line) / (OPEN.total - OPEN.line)))
  const breathe = Math.sin(t * 2.1)
  const w = (0.03 + 0.97 * wk) * W * (1 + 0.03 * breathe + 0.08 * boost)
  const h = (0.05 + 0.95 * hk) * H * (1 + 0.012 * breathe + 0.04 * boost)
  size(P.core, w, h)
  size(P.rim, w, h)
  paint(P.core, hk, 1.1 + 0.3 * boost)

  // Rim alternates a/b with irregular timing and brightness.
  P.flickerT -= dt
  if (P.flickerT <= 0) {
    P.rimB = !P.rimB
    P.rimGlow = rand(1, 1.4)
    P.flickerT = Math.random() < 0.2 ? rand(0.2, 0.4) : rand(0.04, 0.14)
  }
  paint(P.rim, hk, P.rimGlow + 0.3 * boost, P.rimB ? TEX.rimB : TEX.rimA)

  // Halo comes in behind, then pulses slowly.
  const hin = easeOutCubic(clamp01((t - OPEN.haloFrom) / (OPEN.total - OPEN.haloFrom)))
  const pulse = Math.sin(t * 1.4)
  const hs = (0.7 + 0.3 * hin) * (1 + 0.06 * pulse + 0.2 * boost)
  size(P.halo, W * 1.7 * hs, H * 1.3 * hs)
  paint(P.halo, hin * (0.6 + 0.15 * pulse + 0.25 * boost))

  size(P.ground, W * 1.4 * Math.max(0.05, wk), 1.6)
  paint(P.ground, clamp01(wk) * (0.7 + 0.12 * Math.sin(t * 1.4 + 0.5) + 0.2 * boost))

  if (P.flash) {
    const u = t / OPEN.flash
    if (u >= 1) {
      engine.removeEntity(P.flash.e)
      P.flash = null
    } else {
      const s = 0.5 + 3 * easeOutCubic(u)
      size(P.flash, s, s)
      paint(P.flash, u < 0.12 ? u / 0.12 : 1 - (u - 0.12) / 0.88)
    }
  }

  // Embers rise from the edges of the tear and fade.
  for (const s of P.sparks) {
    s.age += dt * (1 + 0.8 * boost)
    if (s.age >= s.life) respawnSpark(s, w)
    if (s.age < 0 || t < OPEN.haloFrom) {
      paint(s.p, 0)
      continue
    }
    const u = s.age / s.life
    const tr = Transform.getMutable(s.p.e)
    tr.position = Vector3.create(s.x + s.vx * s.age, s.y + s.vy * s.age, Z.spark)
    const sc = s.s * (1 - 0.5 * u)
    tr.scale = Vector3.create(sc, sc, 1)
    paint(s.p, Math.sin(Math.PI * u) * 0.9)
  }
}

function respawnSpark(s: Spark, w: number) {
  const side = Math.random() < 0.5 ? -1 : 1
  s.x = side * rand(0.3, 0.5) * w
  s.y = rand(0.3, H * 0.8)
  s.vx = side * rand(0.05, 0.35)
  s.vy = rand(0.6, 1.3)
  s.s = rand(0.12, 0.24)
  s.life = rand(0.8, 1.4)
  s.age = 0
}

// ── Wolx swallowed by the rift ──
type Swallow = { root: Entity; x: number; age: number; halos: Part[]; flash: Part; onHidden?: () => void }
let swallow: Swallow | null = null
const SWALLOW_Y = 1.45
const SWALLOW_Z = LANE_Z - 0.5
// Soft halos stacked to hide Wolx (≈ 0.9 alpha on the torso). No tear texture here: a second
// outline sits misaligned over the portal's.
const SWALLOW_HALOS = 4

/**
 * Flash + halo that covers Wolx standing at x, calls onHidden at SWALLOW.hideAt (covered then),
 * then shrinks into the tear and fades.
 */
export function swallowAt(x: number, onHidden: () => void) {
  cancelSwallow()
  const root = engine.addEntity()
  Transform.create(root, { position: Vector3.create(x, SWALLOW_Y, SWALLOW_Z), scale: Vector3.Zero() })
  const halos = Array.from({ length: SWALLOW_HALOS }, (_, i) =>
    part(root, TEX.halo, Vector3.create(0, 0, 0.01 + 0.02 * i), TINT.halo, 1.3))
  const flash = part(root, TEX.flash, Vector3.create(0, 0, -0.05), TINT.flash, MAX_GLOW)
  for (const halo of halos) size(halo, 5, 5.2)
  size(flash, 4, 4.4)
  swallow = { root, x, age: 0, halos, flash, onHidden }
}

export function isSwallowing() {
  return swallow !== null
}

/** Drops the swallow effect without calling onHidden (reset / checkpoint). */
export function cancelSwallow() {
  if (!swallow) return
  for (const p of [...swallow.halos, swallow.flash]) engine.removeEntity(p.e)
  engine.removeEntity(swallow.root)
  swallow = null
}

function updateSwallow(S: Swallow, dt: number) {
  S.age += dt
  const t = S.age
  if (S.onHidden && t >= SWALLOW.hideAt) {
    const hidden = S.onHidden
    S.onHidden = undefined
    hidden()
  }
  if (t >= SWALLOW.shrinkFrom + SWALLOW.shrinkDur) {
    cancelSwallow()
    return
  }
  const u = clamp01((t - SWALLOW.shrinkFrom) / SWALLOW.shrinkDur)
  const k = 1 - easeInCubic(u)
  const tr = Transform.getMutable(S.root)
  const s = easeOutBack(clamp01(t / SWALLOW.grow)) * k
  tr.scale = Vector3.create(s, s, 1)
  // Pulled toward the tear while it shrinks.
  const e = easeInCubic(u)
  const tx = portal ? portal.x : S.x
  tr.position = Vector3.create(S.x + (tx - S.x) * e, SWALLOW_Y + (CY - SWALLOW_Y) * e, SWALLOW_Z + (Z.flash - SWALLOW_Z) * e)
  for (const halo of S.halos) paint(halo, k)
  paint(S.flash, (t < 0.1 ? t / 0.1 : 1 - 0.4 * clamp01((t - 0.1) / 0.5)) * k)
}

engine.addSystem((dt: number) => {
  if (swallow) updateSwallow(swallow, dt)
  if (portal) updatePortal(portal, dt)
})
