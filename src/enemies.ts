import { engine, Entity, Transform, MeshRenderer, Material } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { ENEMY, LANE_Z } from './config'
import { playerPos, damagePlayer } from './player'
import { projectiles, removeProjectile, spawnProjectile, spawnPop } from './projectiles'

export type EnemyKind = 'bat' | 'viper' | 'spitter'

type EnemyState = {
  root: Entity
  parts: Entity[]
  kind: EnemyKind
  hp: number
  x: number
  y: number
  homeX: number
  state: string
  t: number
  dir: number
  hitFlash: number
  beam?: Entity
  wingL?: Entity
  wingR?: Entity
}

export const enemies: EnemyState[] = []

const NEON_PURPLE = Color3.create(0.85, 0.3, 1)
const NEON_GREEN = Color3.create(0.3, 1, 0.45)
const NEON_MAGENTA = Color3.create(1, 0.25, 0.85)
const DARK = Color4.create(0.07, 0.06, 0.1, 1)

function part(parent: Entity, pos: Vector3, scale: Vector3, emissive: Color3, intensity = 2, rotDeg?: Vector3): Entity {
  const e = engine.addEntity()
  Transform.create(e, {
    parent,
    position: pos,
    scale,
    rotation: rotDeg ? Quaternion.fromEulerDegrees(rotDeg.x, rotDeg.y, rotDeg.z) : Quaternion.Identity()
  })
  MeshRenderer.setBox(e)
  Material.setPbrMaterial(e, {
    albedoColor: DARK,
    emissiveColor: emissive,
    emissiveIntensity: intensity,
    metallic: 0.3,
    roughness: 0.6
  })
  return e
}

export function spawnEnemy(kind: EnemyKind, x: number) {
  const root = engine.addEntity()
  const spec: EnemyState = {
    root, parts: [], kind, hp: ENEMY[kind].hp, x, y: 0, homeX: x,
    state: 'idle', t: 1 + Math.random(), dir: -1, hitFlash: 0
  }
  if (kind === 'bat') {
    spec.y = ENEMY.bat.hoverY
    // cuerpo + alas de neón púrpura
    spec.parts.push(part(root, Vector3.create(0, 0, 0), Vector3.create(0.45, 0.35, 0.3), NEON_PURPLE, 1.2))
    spec.wingL = part(root, Vector3.create(-0.45, 0.1, 0), Vector3.create(0.55, 0.06, 0.3), NEON_PURPLE, 1.6)
    spec.wingR = part(root, Vector3.create(0.45, 0.1, 0), Vector3.create(0.55, 0.06, 0.3), NEON_PURPLE, 1.6)
    spec.parts.push(spec.wingL, spec.wingR)
  } else if (kind === 'viper') {
    // serpiente negra con rayas verdes: base, cuerpo, cabeza a la altura del rayo
    spec.parts.push(part(root, Vector3.create(0, 0.25, 0), Vector3.create(0.75, 0.5, 0.75), NEON_GREEN, 1.2))
    spec.parts.push(part(root, Vector3.create(0, 0.85, 0), Vector3.create(0.5, 0.8, 0.5), NEON_GREEN, 1.5))
    spec.parts.push(part(root, Vector3.create(0, ENEMY.viper.beamY, 0), Vector3.create(0.5, 0.38, 0.7), NEON_GREEN, 2))
  } else {
    // flor spitter: tronco + pétalos puntiagudos magenta
    spec.parts.push(part(root, Vector3.create(0, 0.8, 0), Vector3.create(0.35, 1.6, 0.35), NEON_MAGENTA, 1.2))
    spec.parts.push(part(root, Vector3.create(0, 1.9, 0), Vector3.create(1.1, 0.14, 0.25), NEON_MAGENTA, 1.8, Vector3.create(0, 0, 25)))
    spec.parts.push(part(root, Vector3.create(0, 1.9, 0), Vector3.create(1.1, 0.14, 0.25), NEON_MAGENTA, 1.8, Vector3.create(0, 0, -25)))
    spec.parts.push(part(root, Vector3.create(0, 2.0, 0), Vector3.create(0.14, 0.9, 0.25), NEON_MAGENTA, 1.8))
  }
  Transform.create(root, { position: Vector3.create(x, spec.y, LANE_Z) })
  enemies.push(spec)
  gs.totalSpawned++
  return spec
}

function killEnemy(e: EnemyState) {
  const color = e.kind === 'bat' ? NEON_PURPLE : e.kind === 'viper' ? NEON_GREEN : NEON_MAGENTA
  spawnPop(e.x, e.y + 1, color, 1.2)
  if (e.beam) engine.removeEntity(e.beam)
  engine.removeEntityWithChildren(e.root)
  const i = enemies.indexOf(e)
  if (i >= 0) enemies.splice(i, 1)
  gs.kills++
  gs.totalDead++
}

function hitEnemy(e: EnemyState, damage: number, knockDir: number) {
  e.hp -= damage
  e.hitFlash = 0.15
  if (e.kind === 'bat') e.x += knockDir * 0.5
  if (e.hp <= 0) killEnemy(e)
}

export function enemySystem(dt: number) {
  if (gs.phase === 'dead') return
  const pp = playerPos()
  for (let i = enemies.length - 1; i >= 0; i--) {
    const e = enemies[i]
    e.t -= dt
    if (e.hitFlash > 0) e.hitFlash -= dt

    if (e.kind === 'bat') updateBat(e, dt, pp)
    else if (e.kind === 'viper') updateViper(e, dt, pp)
    else updateSpitter(e, dt, pp)

    // aplicar transform
    const t = Transform.getMutable(e.root)
    t.position.x = e.x
    t.position.y = e.y

    // colisión con proyectiles del jugador
    for (let j = projectiles.length - 1; j >= 0; j--) {
      const p = projectiles[j]
      if (p.owner !== 'player' || p.hitIds.has(e.root as number)) continue
      const pt = Transform.get(p.entity).position
      const cy = e.kind === 'bat' ? e.y : e.y + 1
      if (Math.abs(pt.x - e.x) < p.radius + 0.5 && Math.abs(pt.y - cy) < p.radius + 0.9) {
        const knockDir = p.vx > 0 ? 1 : -1
        p.hitIds.add(e.root as number)
        if (p.kind === 'pulse') removeProjectile(p) // el cañonazo atraviesa
        hitEnemy(e, p.damage, knockDir)
        spawnPop(pt.x, pt.y, Color3.create(1, 1, 1), 0.6)
        break
      }
    }
  }
}

function updateBat(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.bat
  // aleteo
  const flap = Math.sin(engineTime * 14) * 28
  if (e.wingL) Transform.getMutable(e.wingL).rotation = Quaternion.fromEulerDegrees(0, 0, flap)
  if (e.wingR) Transform.getMutable(e.wingR).rotation = Quaternion.fromEulerDegrees(0, 0, -flap)

  if (e.state === 'idle') {
    e.y = spec.hoverY + Math.sin(engineTime * 2.5 + e.homeX) * 0.3
    e.x += Math.sin(engineTime * 0.8 + e.homeX * 2) * dt * 1.2
    if (pp && Math.abs(pp.x - e.x) < spec.aggroRange && e.t <= 0) {
      e.state = 'dive'
    }
  } else if (e.state === 'dive') {
    if (!pp) return
    const tx = pp.x
    const ty = pp.y + (gs.crouching ? 0.5 : 0.9)
    const dx = tx - e.x
    const dy = ty - e.y
    const d = Math.sqrt(dx * dx + dy * dy)
    if (d < 0.1 || e.y < 0.3) { e.state = 'recover'; e.t = 0.4; return }
    e.x += (dx / d) * spec.diveSpeed * dt
    e.y += (dy / d) * spec.diveSpeed * dt
  } else { // recover
    e.y += 3.5 * dt
    if (e.y >= spec.hoverY) { e.y = spec.hoverY; e.state = 'idle'; e.t = 1.2 + Math.random() }
  }
  // picadura por contacto
  if (pp) {
    const dx = pp.x - e.x
    const dy = (pp.y + 0.9) - e.y
    if (Math.abs(dx) < spec.touchRadius && Math.abs(dy) < 1.0) {
      damagePlayer(spec.touchDamage)
      e.state = 'recover'
      e.t = 0.6
    }
  }
}

function updateViper(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.viper
  const head = e.parts[2]
  if (e.state === 'idle') {
    setFlash(head, 2 + Math.sin(engineTime * 3))
    if (e.t <= 0 && pp && Math.abs(pp.x - e.x) < spec.range) {
      e.state = 'telegraph'
      e.t = spec.telegraphTime
      e.dir = pp.x < e.x ? -1 : 1
    }
  } else if (e.state === 'telegraph') {
    // brilla cada vez más fuerte antes de disparar
    setFlash(head, 3 + (spec.telegraphTime - e.t) * 9)
    if (e.t <= 0) {
      e.state = 'fire'
      e.t = spec.beamTime
      e.beam = makeBeam(e, spec)
    }
  } else if (e.state === 'fire') {
    if (pp && !gs.crouching) {
      const beamStart = e.dir > 0 ? e.x : e.x - spec.beamLen
      const beamEnd = e.dir > 0 ? e.x + spec.beamLen : e.x
      if (pp.x > beamStart - 0.3 && pp.x < beamEnd + 0.3 && pp.y < 1.1) {
        damagePlayer(spec.damage)
      }
    }
    if (e.t <= 0) {
      if (e.beam) { engine.removeEntity(e.beam); e.beam = undefined }
      e.state = 'idle'
      e.t = spec.idleTime
      setFlash(head, 4)
    }
  }
}

function makeBeam(e: EnemyState, spec: typeof ENEMY.viper): Entity {
  const beam = engine.addEntity()
  Transform.create(beam, {
    position: Vector3.create(e.x + e.dir * spec.beamLen / 2, spec.beamY, LANE_Z),
    scale: Vector3.create(spec.beamLen, 0.18, 0.18)
  })
  MeshRenderer.setBox(beam)
  Material.setPbrMaterial(beam, {
    albedoColor: Color4.create(0.4, 1, 0.5, 0.9),
    emissiveColor: NEON_GREEN,
    emissiveIntensity: 6
  })
  return beam
}

function updateSpitter(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.spitter
  if (e.state === 'idle') {
    if (e.t <= 0 && pp && Math.abs(pp.x - e.x) < spec.range) {
      // lanzar bomba en parábola hacia la posición actual del jugador
      const T = spec.flightTime
      const g = 9.8
      const vx = (pp.x - e.x) / T
      const vy = (0.5 * g * T * T - spec.bombY0) / T
      spawnProjectile({
        x: e.x, y: spec.bombY0, vx, vy, gravity: g,
        life: 4, damage: spec.damage, radius: 0.3,
        owner: 'enemy', kind: 'bomb',
        color: NEON_MAGENTA, scale: 0.3, sphere: true
      })
      e.state = 'cool'
      e.t = spec.idleTime
    }
  } else if (e.t <= 0) {
    e.state = 'idle'
    e.t = 0.1
  }
  // pétalos giran lentamente
  const headSpin = e.parts[3]
  if (headSpin) Transform.getMutable(headSpin).rotation = Quaternion.fromEulerDegrees(0, 0, engineTime * 40 % 360)
}

function setFlash(entity: Entity, intensity: number) {
  const m = Material.getMutable(entity)
  if (m.material?.$case === 'pbr') m.material.pbr.emissiveIntensity = intensity
}

let engineTime = 0
export function enemyClockSystem(dt: number) { engineTime += dt }

onReset(() => {
  for (let i = enemies.length - 1; i >= 0; i--) {
    const e = enemies[i]
    if (e.beam) engine.removeEntity(e.beam)
    engine.removeEntityWithChildren(e.root)
    enemies.splice(i, 1)
  }
})
