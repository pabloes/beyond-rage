import { engine, Entity, Transform, MeshRenderer, Material, Billboard, BillboardMode } from '@dcl/sdk/ecs'
import { Color3, Quaternion, Vector3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { playerPos, damagePlayer } from './player'
import { COMBAT, LANE_Z, CORRIDOR_LEN } from './config'
import { sfx } from './sfx'
import { pastSideCameraEdge } from './camera'
import { SporeBomb, spawnSporeBurst, clearSporeFx } from './sporeFx'
import { setFxMaterial } from './fxSprite'

export type Projectile = {
  entity: Entity
  vx: number
  vy: number
  gravity: number
  life: number | null
  damage: number
  radius: number
  owner: 'player' | 'enemy'
  kind: 'pulse' | 'cannon' | 'bomb'
  hitIds: Set<number>
  fx?: SporeBomb
  /** Reserva a la que vuelve el plano; las bombas no tienen y se destruyen. */
  pool?: Entity[]
}

export const projectiles: Projectile[] = []

/** Sprites de proyectil: render del Galactic Gauntlet (Blender) + estela, PNG 2:1, puño a la derecha (_R) o izquierda (_L). */
const SPRITES = {
  pulse:  { size: 2.0, glow: 1.3, pool: 14 }, // el triple pulso gasta tres por disparo
  cannon: { size: 2.9, glow: 1.6, pool: 4 }
} as const
const POP = { texture: 'combat-burst', glow: 1.4, duration: 0.25, pool: 10 }

// Un plano recién creado se ve blanco hasta que el Explorer aplica su textura: los planos se
// crean al arrancar con el material puesto, esperan a escala 0 (la textura sigue en uso) y se reutilizan.
const spritePools: Record<string, Entity[]> = {}
const popPool: Entity[] = []

function createPlane(texture: string, glow: number) {
  const e = engine.addEntity()
  Transform.create(e, { position: Vector3.create(1, 1, LANE_Z), scale: Vector3.Zero() })
  MeshRenderer.setPlane(e)
  Billboard.create(e, { billboardMode: BillboardMode.BM_Y })
  setFxMaterial(e, texture, Color3.White(), 1, glow)
  return e
}

function releasePlane(e: Entity, pool: Entity[]) {
  Transform.getMutable(e).scale = Vector3.Zero()
  pool.push(e)
}

export function setupProjectiles() {
  for (const kind of ['pulse', 'cannon'] as const) {
    const { glow, pool } = SPRITES[kind]
    for (const dir of ['R', 'L']) {
      const texture = `fist_${kind}_${dir}`
      spritePools[texture] = Array.from({ length: pool }, () => createPlane(texture, glow))
    }
  }
  for (let i = 0; i < POP.pool; i++) popPool.push(createPlane(POP.texture, POP.glow))
}

export function spawnProjectile(opts: {
  x: number; y: number
  vx: number; vy?: number; gravity?: number
  damage: number; radius: number
  kind: Projectile['kind']
} & ({ owner: 'player'; hitIds?: Set<number> } | { owner: 'enemy'; life: number })) {
  const position = Vector3.create(opts.x, gs.floorY + opts.y, LANE_Z)
  const scale = opts.owner === 'player' ? COMBAT.powerScales[gs.powerLevel] : 1
  let e: Entity
  let fx: SporeBomb | undefined
  let pool: Entity[] | undefined
  if (opts.kind === 'bomb') {
    e = engine.addEntity()
    Transform.create(e, { position })
    fx = new SporeBomb(e)
  } else {
    // plano con PNG que mira a la cámara; la cabeza del cometa va adelantada
    const sp = SPRITES[opts.kind]
    const texture = `fist_${opts.kind}_${opts.vx >= 0 ? 'R' : 'L'}`
    pool = spritePools[texture]
    e = pool.pop() ?? createPlane(texture, sp.glow)
    const size = sp.size * scale
    // Billboard anularía la inclinación: un disparo en diagonal va sin él (la cámara lateral lo ve de frente).
    const tilt = opts.vy ? Math.atan(opts.vy / opts.vx) * 180 / Math.PI : 0
    if (tilt) Billboard.deleteFrom(e)
    else Billboard.createOrReplace(e, { billboardMode: BillboardMode.BM_Y })
    Transform.createOrReplace(e, {
      position, rotation: Quaternion.fromEulerDegrees(0, 0, tilt), scale: Vector3.create(size, size / 2, 1)
    })
  }
  projectiles.push({
    entity: e, vx: opts.vx, vy: opts.vy ?? 0, gravity: opts.gravity ?? 0,
    life: opts.owner === 'enemy' ? opts.life : null, damage: opts.damage, radius: opts.radius * scale,
    owner: opts.owner, kind: opts.kind, hitIds: (opts.owner === 'player' && opts.hitIds) || new Set<number>(), fx, pool
  })
  return e
}

/** Destello de fragmentos al golpear o destruir un enemigo. */
type Pop = { entity: Entity; t: number; grow: number }
const pops: Pop[] = []
export function spawnPop(x: number, y: number, color: Color3, size = 1) {
  const e = popPool.pop() ?? createPlane(POP.texture, POP.glow)
  Transform.createOrReplace(e, { position: Vector3.create(x, gs.floorY + y, LANE_Z - 0.12), scale: Vector3.create(0.4, 0.4, 1) })
  setFxMaterial(e, POP.texture, color, 1, POP.glow)
  pops.push({ entity: e, t: POP.duration, grow: 8 * size })
}

export function removeProjectile(p: Projectile) {
  const i = projectiles.indexOf(p)
  if (i < 0) return // su plano puede estar ya en otro disparo
  projectiles.splice(i, 1)
  p.fx?.remove()
  if (p.pool) releasePlane(p.entity, p.pool)
  else engine.removeEntity(p.entity)
}

export function projectileSystem(dt: number) {
  // pops
  for (let i = pops.length - 1; i >= 0; i--) {
    const pop = pops[i]
    pop.t -= dt
    if (pop.t <= 0) { releasePlane(pop.entity, popPool); pops.splice(i, 1); continue }
    const t = Transform.getMutable(pop.entity)
    const s = t.scale.x + pop.grow * dt
    t.scale.x = t.scale.y = s
    const mat = Material.getMutable(pop.entity).material
    if (mat?.$case === 'pbr' && mat.pbr.albedoColor) {
      const alpha = pop.t / POP.duration
      mat.pbr.albedoColor.a = alpha
      mat.pbr.emissiveIntensity = POP.glow * alpha
    }
  }
  if (gs.phase === 'dead') return
  const pp = playerPos()
  for (let i = projectiles.length - 1; i >= 0; i--) {
    const p = projectiles[i]
    if (p.life !== null) p.life -= dt
    const t = Transform.getMutable(p.entity)
    p.vy -= p.gravity * dt
    t.position.x += p.vx * dt
    t.position.y += p.vy * dt
    p.fx?.update(p.vx, p.vy, dt)
    // bombas: explotan al tocar el suelo
    if (p.kind === 'bomb' && t.position.y <= gs.floorY + 0.12) {
      explodeBomb(p, t.position.x)
      continue
    }
    if (t.position.x < 0 || t.position.x > CORRIDOR_LEN ||
      (p.life !== null && p.life <= 0) ||
      (p.owner === 'player' && p.vy < 0 && t.position.y <= gs.floorY + 0.15) ||
      (p.owner === 'player' && pastSideCameraEdge(t.position.x, p.vx, t.scale.x / 2))) {
      removeProjectile(p)
      continue
    }
    // proyectil enemigo directo contra el jugador
    if (p.owner === 'enemy' && p.kind !== 'bomb' && pp) {
      const dx = t.position.x - pp.x
      const dy = t.position.y - gs.floorY - (pp.y + 0.9)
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
  sfx('boom')
  spawnSporeBurst(x, gs.floorY)
  if (pp) {
    const horizontal = Math.abs(pp.x - x)
    const abovBlast = pp.y > 0.9 // saltando por encima de la onda
    if (horizontal < ENEMY.spitter.blastRadius && !abovBlast) damagePlayer(p.damage)
  }
  removeProjectile(p)
}

export function clearProjectiles() {
  for (let i = projectiles.length - 1; i >= 0; i--) removeProjectile(projectiles[i])
  for (const pop of pops) releasePlane(pop.entity, popPool)
  pops.length = 0
  clearSporeFx()
}

onReset(clearProjectiles)
