import { engine, Entity, Transform, MeshRenderer, Material, MaterialTransparencyMode, Billboard, BillboardMode } from '@dcl/sdk/ecs'
import { Color3, Color4, Vector3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { playerPos, damagePlayer } from './player'
import { LANE_Z, CORRIDOR_LEN } from './config'

export type Projectile = {
  entity: Entity
  vx: number
  vy: number
  gravity: number
  life: number
  damage: number
  radius: number
  owner: 'player' | 'enemy'
  kind: 'pulse' | 'cannon' | 'bomb'
  hitIds: Set<number>
}

export const projectiles: Projectile[] = []

/** Sprites de proyectil: render del Galactic Gauntlet (Blender) + estela, PNG 2:1, puño a la derecha (_R) o izquierda (_L). */
const SPRITES = {
  pulse:  { size: 2.0, glow: 1.3 },
  cannon: { size: 2.9, glow: 1.6 }
} as const

export function spawnProjectile(opts: {
  x: number; y: number
  vx: number; vy?: number; gravity?: number
  life: number; damage: number; radius: number
  owner: 'player' | 'enemy'
  kind: Projectile['kind']
  color: Color3
  scale: number
  sphere?: boolean
  sprite?: keyof typeof SPRITES
}) {
  const e = engine.addEntity()
  if (opts.sprite) {
    // plano con PNG que mira a la cámara; la cabeza del cometa va adelantada
    const sp = SPRITES[opts.sprite]
    const dir = opts.vx >= 0 ? 'R' : 'L'
    const src = `assets/images/fx/fist_${opts.sprite}_${dir}.png`
    Transform.create(e, {
      position: Vector3.create(opts.x, opts.y, LANE_Z),
      scale: Vector3.create(sp.size, sp.size / 2, 1)
    })
    MeshRenderer.setPlane(e)
    Billboard.create(e, { billboardMode: BillboardMode.BM_Y })
    const tex = Material.Texture.Common({ src })
    Material.setPbrMaterial(e, {
      texture: tex,
      emissiveTexture: tex,
      emissiveColor: Color3.White(),
      emissiveIntensity: sp.glow,
      albedoColor: Color4.White(),
      transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
      castShadows: false
    })
  } else {
    Transform.create(e, {
      position: Vector3.create(opts.x, opts.y, LANE_Z),
      scale: Vector3.create(opts.scale, opts.scale * 0.8, opts.scale * 0.8)
    })
    if (opts.sphere) MeshRenderer.setSphere(e)
    else MeshRenderer.setBox(e)
    Material.setPbrMaterial(e, {
      albedoColor: Color4.create(opts.color.r, opts.color.g, opts.color.b, 1),
      emissiveColor: opts.color,
      emissiveIntensity: 4
    })
  }
  projectiles.push({
    entity: e, vx: opts.vx, vy: opts.vy ?? 0, gravity: opts.gravity ?? 0,
    life: opts.life, damage: opts.damage, radius: opts.radius,
    owner: opts.owner, kind: opts.kind, hitIds: new Set<number>()
  })
  return e
}

/** Pequeño "pop" visual al morir algo o explotar una bomba. */
type Pop = { entity: Entity; t: number; grow: number }
const pops: Pop[] = []
export function spawnPop(x: number, y: number, color: Color3, size = 1) {
  const e = engine.addEntity()
  Transform.create(e, { position: Vector3.create(x, y, LANE_Z), scale: Vector3.create(0.2, 0.2, 0.2) })
  MeshRenderer.setSphere(e)
  Material.setPbrMaterial(e, {
    albedoColor: Color4.create(color.r, color.g, color.b, 0.7),
    emissiveColor: color,
    emissiveIntensity: 5
  })
  pops.push({ entity: e, t: 0.25, grow: 6 * size })
}

export function removeProjectile(p: Projectile) {
  const i = projectiles.indexOf(p)
  if (i >= 0) projectiles.splice(i, 1)
  engine.removeEntity(p.entity)
}

export function projectileSystem(dt: number) {
  // pops
  for (let i = pops.length - 1; i >= 0; i--) {
    const pop = pops[i]
    pop.t -= dt
    if (pop.t <= 0) { engine.removeEntity(pop.entity); pops.splice(i, 1); continue }
    const t = Transform.getMutable(pop.entity)
    const s = t.scale.x + pop.grow * dt
    t.scale.x = t.scale.y = t.scale.z = s
  }
  if (gs.phase === 'dead') return
  const pp = playerPos()
  for (let i = projectiles.length - 1; i >= 0; i--) {
    const p = projectiles[i]
    p.life -= dt
    const t = Transform.getMutable(p.entity)
    p.vy -= p.gravity * dt
    t.position.x += p.vx * dt
    t.position.y += p.vy * dt
    // bombas: explotan al tocar el suelo
    if (p.kind === 'bomb' && t.position.y <= 0.12) {
      explodeBomb(p, t.position.x)
      continue
    }
    if (p.life <= 0 || t.position.x < 0 || t.position.x > CORRIDOR_LEN) {
      removeProjectile(p)
      continue
    }
    // proyectil enemigo directo contra el jugador
    if (p.owner === 'enemy' && p.kind !== 'bomb' && pp) {
      const dx = t.position.x - pp.x
      const dy = t.position.y - (pp.y + 0.9)
      if (Math.abs(dx) < p.radius + 0.35 && Math.abs(dy) < p.radius + 0.85) {
        damagePlayer(p.damage)
        spawnPop(t.position.x, t.position.y, Color3.create(1, 0.3, 0.3))
        removeProjectile(p)
      }
    }
  }
}

import { ENEMY } from './config'
function explodeBomb(p: Projectile, x: number) {
  const pp = playerPos()
  spawnPop(x, 0.3, Color3.create(1, 0.2, 0.9), 1.4)
  if (pp) {
    const horizontal = Math.abs(pp.x - x)
    const abovBlast = pp.y > 0.9 // saltando por encima de la onda
    if (horizontal < ENEMY.spitter.blastRadius && !abovBlast) damagePlayer(p.damage)
  }
  removeProjectile(p)
}

onReset(() => {
  for (let i = projectiles.length - 1; i >= 0; i--) removeProjectile(projectiles[i])
  for (const pop of pops) engine.removeEntity(pop.entity)
  pops.length = 0
})
