import { Animator, ColliderLayer, engine, Entity, GltfContainer, Transform, MeshRenderer, Material } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { COMBAT, ENEMY, LANE_Z, MAX_X, MIN_X } from './config'
import { playerPos, damagePlayer } from './player'
import { registerHit } from './runStats'
import { projectiles, removeProjectile, spawnProjectile, spawnPop } from './projectiles'
import { sfx } from './sfx'
import { setFxMaterial } from './fxSprite'
import { spawnPickup } from './pickups'

export type EnemyKind = 'bat' | 'viper' | 'spitter'

type EnemyState = {
  root: Entity
  kind: EnemyKind
  hp: number
  maxHp: number
  /** Barra de vida: fondo sin padre (no hereda hitFlash ni giro) y relleno hijo del fondo. */
  barBg: Entity
  barFill: Entity
  x: number
  y: number
  homeX: number
  homeY: number
  /** Murciélago: X de la trayectoria de picado a diveSpeed, que marca el descenso; el modelo avanza más lento en X. */
  aimX: number
  state: string
  t: number
  dir: number
  hitFlash: number
  /** Murciélago: segundos hasta poder volver a morder. */
  biteCd: number
  beam?: Entity
  signal?: Entity
  model: Entity
  anim: string
}

export const enemies: EnemyState[] = []

const NEON_PURPLE = Color3.create(0.85, 0.3, 1)
const NEON_GREEN = Color3.create(0.3, 1, 0.45)
const NEON_MAGENTA = Color3.create(1, 0.25, 0.85)
const BAR_W = 0.9
const BAR_H = 0.16
const BAR_INNER = 0.86
const BAR_Z = LANE_Z - 0.9 // por delante del modelo, hacia la cámara

const VIPER_LIME = Color3.create(0xa6 / 255, 1, 0)
// Centro del morro de viper.glb en los fotogramas de attack, con X invertida y escala ×2.2.
const VIPER_MOUTH = [
  { time: 0, position: Vector3.create(-1.087, 1.018, 0.48) },
  { time: 0.3, position: Vector3.create(-1.065, 1.377, 0.48) },
  { time: 0.85, position: Vector3.create(-0.938, 1.685, 0.48) },
  { time: 0.93, position: Vector3.create(-0.928, 0.6, 0.48) },
  { time: 1.05, position: Vector3.create(-0.968, 0.65, 0.48) },
  { time: 1.25, position: Vector3.create(-1.087, 1.018, 0.48) }
]

/** Un murciélago genera una bandada de ENEMY.bat.flockSize repartida en X y con picados desfasados. */
export function spawnEnemy(kind: EnemyKind, x: number) {
  if (kind !== 'bat') return spawnOne(kind, x, 0, 1 + Math.random())
  const { flockSize, flockSpread, flockLift, hoverY, attackStagger } = ENEMY.bat
  for (let i = 0; i < flockSize; i++) {
    const offset = (i - (flockSize - 1) / 2) * flockSpread
    const bx = Math.min(MAX_X - 0.5, Math.max(MIN_X + 0.5, x + offset))
    spawnOne('bat', bx, hoverY + (i % 3) * flockLift, 1 + i * attackStagger + Math.random() * 0.4)
  }
}

function spawnOne(kind: EnemyKind, x: number, homeY: number, delay: number) {
  const root = engine.addEntity()
  const model = engine.addEntity()
  const barBg = engine.addEntity()
  const barFill = engine.addEntity()
  const loopClip = kind === 'bat' ? 'fly' : 'idle'
  const spec: EnemyState = {
    root, kind, hp: ENEMY[kind].hp, maxHp: ENEMY[kind].hp, barBg, barFill, x, y: homeY, homeX: x, homeY, aimX: x,
    state: 'idle', t: delay, dir: -1, hitFlash: 0, biteCd: 0, model, anim: loopClip
  }
  // Oculta (escala 0) hasta el primer golpe que no mata.
  Transform.create(barBg, { position: Vector3.create(x, gs.floorY + homeY + ENEMY[kind].barY, BAR_Z), scale: Vector3.Zero() })
  MeshRenderer.setPlane(barBg)
  setFxMaterial(barBg, 'meter-frame', Color3.White(), 1, 0.55)
  Transform.create(barFill, { parent: barBg, position: Vector3.create(0, 0, -0.01) })
  MeshRenderer.setPlane(barFill)
  Material.setBasicMaterial(barFill, { diffuseColor: Color4.create(1, 0.2, 0.25, 1), castShadows: false })
  Transform.create(root, { position: Vector3.create(x, gs.floorY + spec.y, LANE_Z) })
  // El murciélago de Tripo mide 1 m y tiene el pivote en los pies: va en un hijo escalado y centrado.
  // Los clips de esqueleto los genera tools/animate_enemies.py: bat fly/dive, viper y spitter idle/attack.
  // La flor (Spitter) de Tripo mide 1 m con pivote en los pies: ×2.7 para igualar el provisional (cabeza a ~2 m).
  // La Viper de Tripo mide 0,76 m de alto con pivote en los pies: ×2.2 para igualar el provisional (~1,7 m).
  if (kind === 'viper') {
    Transform.create(model, { parent: root, scale: Vector3.create(2.2, 2.2, 2.2) })
  } else if (kind === 'spitter') {
    Transform.create(model, { parent: root, scale: Vector3.create(2.7, 2.7, 2.7) })
  } else if (kind === 'bat') {
    // En Explorer sale de espaldas: se gira 180° en Y para que mire a cámara.
    // El clip fly ya hace subir y bajar el cuerpo con cada aleteo: sin tween, a la altura media del antiguo vaivén.
    Transform.create(model, {
      parent: root, position: Vector3.create(0, -0.5, 0), rotation: Quaternion.fromEulerDegrees(0, 180, 0), scale: Vector3.create(2, 2, 2)
    })
  }
  GltfContainer.create(model, {
    src: `assets/Models/campaign/${kind}.glb`,
    visibleMeshesCollisionMask: ColliderLayer.CL_NONE,
    invisibleMeshesCollisionMask: ColliderLayer.CL_NONE
  })
  const clips = kind === 'bat' ? ['fly', 'dive'] : ['idle', 'attack']
  Animator.create(model, {
    states: clips.map((clip) => ({ clip, playing: clip === loopClip, loop: clip !== 'attack', shouldReset: false }))
  })
  if (kind !== 'bat') {
    const signal = engine.addEntity()
    spec.signal = signal
    const color = kind === 'viper' ? VIPER_LIME : NEON_MAGENTA
    Transform.create(signal, {
      parent: root, position: kind === 'viper' ? VIPER_MOUTH[0].position : Vector3.create(0, 2, 0),
      scale: Vector3.Zero()
    })
    MeshRenderer.setPlane(signal)
    setFxMaterial(signal, 'charge-crystal', color, 1, 1.4)
  }
  enemies.push(spec)
  gs.totalSpawned++
}

function killEnemy(e: EnemyState) {
  const color = e.kind === 'bat' ? NEON_PURPLE : e.kind === 'viper' ? NEON_GREEN : NEON_MAGENTA
  if (e.kind !== 'bat') sfx(e.kind === 'viper' ? 'die_viper' : 'die_spitter')
  spawnPop(e.x, e.y + 1, color, 1.2)
  spawnPickup(e.x, e.y + (e.kind === 'bat' ? 0 : 1), e.homeX)
  removeEnemyEntities(e)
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
  else {
    sfx('hit')
    // El relleno se acorta desde la derecha: ancho = ratio, desplazado para quedar anclado a la izquierda.
    const ratio = e.hp / e.maxHp
    Transform.getMutable(e.barBg).scale = Vector3.create(BAR_W, BAR_H, 1)
    const fill = Transform.getMutable(e.barFill)
    fill.scale = Vector3.create(BAR_INNER * ratio, 0.42, 1)
    fill.position = Vector3.create(-BAR_INNER * (1 - ratio) / 2, 0, -0.01)
  }
}

function removeEnemyEntities(e: EnemyState) {
  if (e.beam) engine.removeEntity(e.beam)
  engine.removeEntityWithChildren(e.root)
  engine.removeEntityWithChildren(e.barBg)
}

export function enemySystem(dt: number) {
  if (gs.phase !== 'playing') return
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
    t.position.y = gs.floorY + e.y
    const scale = 1 + Math.max(0, e.hitFlash) * 0.6
    t.scale = Vector3.create(scale, scale, scale)
    // La cabeza del GLB queda en -X local en Explorer (glTFast invierte X): sin girar mira a la izquierda.
    if (e.kind === 'viper') t.rotation = Quaternion.fromEulerDegrees(0, e.dir < 0 ? 0 : 180, 0)
    const bar = Transform.getMutable(e.barBg).position
    bar.x = e.x
    bar.y = gs.floorY + e.y + ENEMY[e.kind].barY

    // colisión con proyectiles del jugador
    for (let j = projectiles.length - 1; j >= 0; j--) {
      const p = projectiles[j]
      if (p.owner !== 'player' || p.hitIds.has(e.root as number)) continue
      const pt = Transform.get(p.entity).position
      const cy = e.kind === 'bat' ? e.y : e.y + 1
      const verticalRadius = e.kind === 'bat' && e.state === 'idle' && p.kind !== 'bomb'
        ? Math.min(p.radius, COMBAT[p.kind].radius)
        : p.radius
      if (Math.abs(pt.x - e.x) < p.radius + 0.5 && Math.abs(pt.y - gs.floorY - cy) < verticalRadius + 0.9) {
        const knockDir = p.vx > 0 ? 1 : -1
        registerHit(p.hitIds, e.root as number)
        if (p.kind === 'pulse') removeProjectile(p) // el cañonazo atraviesa
        hitEnemy(e, p.damage, knockDir)
        spawnPop(pt.x, pt.y - gs.floorY, Color3.create(1, 1, 1), 0.6)
        break
      }
    }
  }
}

function updateBat(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.bat
  if (e.state === 'idle') {
    e.y = e.homeY + Math.sin(engineTime * 2.5 + e.homeX) * 0.3
    e.x += Math.sin(engineTime * spec.idleFreqX + e.homeX * 2) * dt * spec.idleSpeedX
    if (pp && Math.abs(pp.x - e.x) < spec.aggroRange && e.t <= 0) {
      e.state = 'dive'
      e.aimX = e.x
      playAnim(e, 'dive')
    }
  } else if (e.state === 'dive') {
    if (!pp) return
    const ty = pp.y + (gs.crouching ? 0.5 : 0.9)
    const dx = pp.x - e.aimX
    const dy = ty - e.y
    const d = Math.sqrt(dx * dx + dy * dy)
    // El margen de un paso evita que tiemble alrededor del objetivo con pocos fps.
    if (d <= Math.max(0.1, spec.diveSpeed * dt) || e.y < 0.3) { enterLow(e); return }
    const aimStep = (dx / d) * spec.diveSpeed * dt
    e.aimX += aimStep
    e.y += (dy / d) * spec.diveSpeed * dt
    const gap = pp.x - e.x
    e.x += Math.sign(gap) * Math.min(Math.abs(gap), Math.abs(aimStep) * spec.diveSpeedX / spec.diveSpeed)
  } else if (e.state === 'low') {
    // Se queda abajo lowTime aunque el jugador se aleje; e.t lo descuenta enemySystem.
    if (e.t <= 0) { e.state = 'recover'; return }
    if (pp) {
      const dx = pp.x - e.x
      e.x += Math.sign(dx) * Math.min(Math.abs(dx), spec.lowSpeedX * dt)
      const ty = pp.y + (gs.crouching ? 0.5 : 0.9) + Math.sin(engineTime * 4 + e.homeX) * 0.15
      const dy = ty - e.y
      e.y += Math.sign(dy) * Math.min(Math.abs(dy), spec.lowSpeed * dt)
    }
  } else { // recover
    e.y += 3.5 * dt
    if (e.y >= e.homeY) { e.y = e.homeY; e.state = 'idle'; e.t = 1.2 + Math.random() * 1.5 }
  }
  // picadura por contacto: como mucho una cada biteCooldown; morder en picado lo deja abajo
  if (e.biteCd > 0) e.biteCd -= dt
  if (pp && e.biteCd <= 0) {
    const dx = pp.x - e.x
    const dy = (pp.y + 0.9) - e.y
    if (Math.abs(dx) < spec.touchRadius && Math.abs(dy) < 1.0) {
      damagePlayer(spec.touchDamage)
      e.biteCd = spec.biteCooldown
      if (e.state === 'dive') enterLow(e)
    }
  }
}

function enterLow(e: EnemyState) {
  e.state = 'low'
  e.t = ENEMY.bat.lowTime
  playAnim(e, 'fly')
}

function updateViper(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.viper
  if (e.state === 'idle') {
    // Repta hacia el jugador entre disparos; nunca en telegraph/fire (rayo y señal usan e.x/e.dir fijos).
    const gap = pp ? Math.abs(pp.x - e.x) : 0
    if (pp && gap < spec.aggroRange && gap > spec.minDist) {
      e.dir = pp.x < e.x ? -1 : 1
      e.x = Math.min(MAX_X - 0.5, Math.max(MIN_X + 0.5, e.x + e.dir * spec.walkSpeed * dt))
    }
    if (e.t <= 0 && pp && Math.abs(pp.x - e.x) < spec.range) {
      e.state = 'telegraph'
      playAnim(e, 'attack')
      sfx('viper_charge')
      e.t = spec.telegraphTime
      e.dir = pp.x < e.x ? -1 : 1
    }
  } else if (e.state === 'telegraph') {
    // brilla cada vez más fuerte antes de disparar
    if (e.signal !== undefined) Transform.getMutable(e.signal).position = viperMouthAt(spec.telegraphTime - e.t)
    setSignal(e, 0.12 + Math.min(1, (spec.telegraphTime - e.t) / spec.telegraphTime) * 0.45)
    if (e.t <= 0) {
      e.state = 'fire'
      sfx('viper_beam')
      e.t = spec.beamTime
      e.beam = makeBeam(spec.beamLen)
      positionViperBeam(e, e.beam, spec.telegraphTime, spec.beamLen)
      setSignal(e, 0)
    }
  } else if (e.state === 'fire') {
    const mouthX = positionViperBeam(e, e.beam!, spec.telegraphTime + spec.beamTime - e.t, spec.beamLen)
    if (pp && !gs.crouching) {
      const beamStart = e.dir > 0 ? mouthX : mouthX - spec.beamLen
      const beamEnd = e.dir > 0 ? mouthX + spec.beamLen : mouthX
      if (pp.x > beamStart - 0.3 && pp.x < beamEnd + 0.3 && pp.y < 1.1) {
        damagePlayer(spec.damage)
      }
    }
    if (e.t <= 0) {
      if (e.beam) { engine.removeEntity(e.beam); e.beam = undefined }
      e.state = 'idle'
      e.t = spec.idleTime
      playAnim(e, 'idle')
    }
  }
}

function viperMouthAt(time: number): Vector3 {
  for (let i = 1; i < VIPER_MOUTH.length; i++) {
    const next = VIPER_MOUTH[i]
    if (time <= next.time) {
      const prev = VIPER_MOUTH[i - 1]
      return Vector3.lerp(prev.position, next.position, (time - prev.time) / (next.time - prev.time))
    }
  }
  return VIPER_MOUTH[VIPER_MOUTH.length - 1].position
}

function positionViperBeam(e: EnemyState, beam: Entity, time: number, length: number): number {
  const mouth = viperMouthAt(time)
  const scale = 1 + Math.max(0, e.hitFlash) * 0.6
  const mouthX = e.x - e.dir * mouth.x * scale
  Transform.getMutable(beam).position = Vector3.create(
    mouthX + e.dir * length / 2,
    gs.floorY + e.y + mouth.y * scale,
    LANE_Z - e.dir * mouth.z * scale
  )
  return mouthX
}

function makeBeam(length: number): Entity {
  const beam = engine.addEntity()
  Transform.create(beam, { scale: Vector3.create(length, 0.6, 1) })
  MeshRenderer.setPlane(beam)
  setFxMaterial(beam, 'fractured-beam', VIPER_LIME, 1, 1.8)
  return beam
}

function updateSpitter(e: EnemyState, dt: number, pp: Vector3 | null) {
  const spec = ENEMY.spitter
  if (e.state === 'idle') {
    if (e.t <= 0 && pp && Math.abs(pp.x - e.x) < spec.range) {
      e.state = 'telegraph'
      e.t = 0.55
      playAnim(e, 'attack')
      sfx('alert', 0.5)
    }
  } else if (e.state === 'telegraph') {
    setSignal(e, 0.18 + 0.6 * (1 - Math.max(0, e.t) / 0.55))
    if (e.t <= 0 && pp) {
      // lanzar bomba en parábola hacia la posición actual del jugador
      const T = spec.flightTime
      const g = 9.8
      const vx = (pp.x - e.x) / T
      const vy = (0.5 * g * T * T - spec.bombY0) / T
      spawnProjectile({
        x: e.x, y: spec.bombY0, vx, vy, gravity: g,
        life: 4, damage: spec.damage, radius: 0.3,
        owner: 'enemy', kind: 'bomb'
      })
      sfx('spit')
      e.state = 'cool'
      e.t = spec.idleTime
      setSignal(e, 0)
    }
  } else {
    // el clip attack acaba ~0,45 s después de escupir; luego vuelve el balanceo
    if (e.t < spec.idleTime - 0.45) playAnim(e, 'idle')
    if (e.t <= 0) {
      e.state = 'idle'
      e.t = 0.1
    }
  }
}

function playAnim(e: EnemyState, clip: string) {
  if (e.anim === clip) return
  e.anim = clip
  Animator.playSingleAnimation(e.model, clip, true)
}

function setSignal(e: EnemyState, scale: number) {
  if (e.signal !== undefined) Transform.getMutable(e.signal).scale = Vector3.create(scale, scale, 1)
}

let engineTime = 0
export function enemyClockSystem(dt: number) { engineTime += dt }

onReset(() => {
  for (let i = enemies.length - 1; i >= 0; i--) {
    removeEnemyEntities(enemies[i])
    enemies.splice(i, 1)
  }
})
