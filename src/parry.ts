import { Animator, engine, Entity, Transform } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { isMobile } from '@dcl/sdk/platform'
import ReactEcs, { ReactEcsRenderer, UiEntity } from '@dcl/sdk/react-ecs'
import { dressBeam, removeBeamFx } from './beamFx'
import { cancelAttack } from './combat'
import { LANE_Z, PARRY } from './config'
import { gs, onReset } from './gameState'
import { heroParryEmote } from './hero'
import { NeonText } from './neonText'
import { spawnPop } from './projectiles'
import { sfx } from './sfx'

/**
 * Parry del rayo de Wolx (AR-188): un pulso suelto justo antes del primer contacto del haz lo refleja.
 * Los relojes de este módulo van en tiempo real; la cámara lenta solo escala los sistemas envueltos en
 * `slowed`. El héroe queda fuera: sus tweens corren en el Explorer y se desincronizarían de hero.x.
 */
const CYAN = Color3.create(0.35, 0.9, 1)

let sinceParryPress = Infinity
let sinceAnyPress = Infinity
let slowT = 0
let slowedClips: { entity: Entity; clip: string; speed: number; slow: number }[] = []
const reflections: { entity: Entity; t: number }[] = []
let cueT = 0
let cueClock = 0

/** Mantiene visible la tecla E mientras un rayo carga o aún no ha tocado al héroe: llamar cada frame. */
export function parryCue() {
  cueT = 0.12
}

/** Pulsación de ataque. Solo vale para el parry si no hubo otra en `lockout`: machacar el botón no sirve. */
export function parryPress() {
  sinceParryPress = sinceAnyPress >= PARRY.lockout ? 0 : Infinity
  sinceAnyPress = 0
}

/** Se llama en el primer contacto del rayo; true consume la pulsación. */
export function tryParry() {
  if (sinceParryPress > PARRY.window) return false
  sinceParryPress = Infinity
  return true
}

export function parryDamage() {
  return Math.ceil(gs.bossMaxHp * PARRY.damageShare)
}

export function slowed(system: (dt: number) => void) {
  return (dt: number) => system(slowT > 0 ? dt * PARRY.slowScale : dt)
}

/**
 * Haz cian devuelto desde el puño del héroe hasta la boca de Wolx, con cámara lenta. Llamar después de
 * poner la reacción de Wolx: se ralentizan los clips que estén sonando. `mouth` va en coordenadas de escena.
 */
export function reflectBeam(wolx: Entity, heroX: number, heroY: number, mouth: Vector3, thickness: number) {
  // El parry sustituye al golpe de la pulsación: gesto propio en el mismo frame que el haz.
  cancelAttack()
  heroParryEmote()
  const side = Math.sign(mouth.x - heroX) || 1
  const from = Vector3.create(heroX + side * 0.6, gs.floorY + heroY + 1.25, LANE_Z)
  const dx = mouth.x - from.x
  const dy = mouth.y - from.y
  const length = Math.hypot(dx, dy)
  const beam = engine.addEntity()
  Transform.create(beam, {
    position: Vector3.create(from.x + dx / 2, from.y + dy / 2, LANE_Z - 0.05),
    rotation: Quaternion.fromEulerDegrees(0, 0, (Math.atan2(dy, dx) * 180) / Math.PI),
    scale: Vector3.create(length, thickness, thickness)
  })
  dressBeam(beam, CYAN, 1, [length, thickness, thickness], 1.5)
  reflections.push({ entity: beam, t: PARRY.beamTime })
  spawnPop(from.x, from.y - gs.floorY, CYAN, 1.4)
  spawnPop(mouth.x, mouth.y - gs.floorY, CYAN, 2.2)
  sfx('cannon')
  sfx('boss_crit')
  startSlowMo(wolx)
}

function startSlowMo(wolx: Entity) {
  restoreClips()
  slowT = PARRY.slowTime
  for (const s of Animator.getMutable(wolx).states) {
    if (!s.playing || !s.speed) continue
    const slow = s.speed * PARRY.slowScale
    slowedClips.push({ entity: wolx, clip: s.clip, speed: s.speed, slow })
    s.speed = slow
  }
}

function restoreClips() {
  for (const saved of slowedClips) {
    const state = Animator.getMutableOrNull(saved.entity)?.states.find((s) => s.clip === saved.clip)
    // Otra velocidad = el clip se relanzó durante la cámara lenta y ya va a ritmo normal.
    if (!state || state.speed !== saved.slow) continue
    state.speed = saved.speed
    state.shouldReset = false // al cambiar la velocidad no debe volver a empezar
  }
  slowedClips = []
}

export function parrySystem(dt: number) {
  cueT -= dt
  cueClock += dt
  sinceParryPress += dt
  sinceAnyPress += dt
  if (slowT > 0 && (slowT -= dt) <= 0) restoreClips()
  for (let i = reflections.length - 1; i >= 0; i--) {
    reflections[i].t -= dt
    if (reflections[i].t > 0) continue
    removeBeamFx(reflections[i].entity)
    reflections.splice(i, 1)
  }
}

onReset(() => {
  sinceParryPress = sinceAnyPress = Infinity
  slowT = cueT = 0
  restoreClips()
  for (const r of reflections) removeBeamFx(r.entity)
  reflections.length = 0
})

const CAP = 96

/** Tecla E latiendo sobre el héroe (solo escritorio). JSX no cabe en .ts. */
function parryCueUi() {
  if (cueT <= 0 || gs.phase !== 'playing' || isMobile()) return null
  const k = 1 + 0.12 * Math.sin(cueClock * Math.PI * 8)
  const size = Math.round(CAP * k)
  return ReactEcs.createElement(UiEntity, {
    uiTransform: { width: '100%', height: '100%', positionType: 'absolute', justifyContent: 'center', alignItems: 'center' }
  }, ReactEcs.createElement(UiEntity, {
    uiTransform: { width: size, height: size, margin: { bottom: 340 }, justifyContent: 'center', alignItems: 'center' },
    uiBackground: {
      textureMode: 'nine-slices', textureSlices: { top: 0.3, bottom: 0.3, left: 0.3, right: 0.3 },
      texture: { src: 'assets/images/ui/howto/keycap.png' }, color: Color4.create(1, 1, 1, 1)
    }
  }, ReactEcs.createElement(NeonText, { value: 'E', size: Math.round(size * 0.5), color: 'cyan' })))
}

ReactEcsRenderer.addUiRenderer(engine.addEntity(), parryCueUi, { zIndex: 90 })
