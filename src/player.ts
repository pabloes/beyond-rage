import { engine, Transform, InputModifier, AvatarModifierArea, AvatarModifierType } from '@dcl/sdk/ecs'
import { Vector3 } from '@dcl/sdk/math'
import { movePlayerTo } from '~system/RestrictedActions'
import { gs, fireReset } from './gameState'
import { PLAYER, GOD_MODE } from './config'
import { heroPos, resetHero, heroHurtEmote, heroKnockdown, heroLocked, absorbHit, heroKnockElapsed, heroStayDown, heroGetUp } from './hero'
import { continueFx } from './continueFx'
import { activateGameCamera, setWideCamera } from './camera'
import { sfx } from './sfx'
import { breakCombo } from './runStats'

let hurtTimer = 0
let outOfLives = false // última vida perdida: el insert coin se abre cuando el héroe ya está tumbado

/** Momento del clip knockdown en que el héroe está tumbado (tools/gen_knockdown_emote.py, 1,0 s). */
const DOWN_AT = 0.95
/** Sin control mientras se levanta con la columna de luz. */
const GETUP_T = 0.8

// El spawn por defecto de scene.json tiene que caer dentro de esta área.
const PARK_POS = Vector3.create(2, 0, 29.5)
const HIDE_CENTER = Vector3.create(2, 2.5, 29.5)
const HIDE_SIZE = Vector3.create(6, 6, 5)
const PARK_RETRY = 0.5
const PARK_TIMEOUT = 5

/** Posición del héroe (el AvatarShape, no el avatar real). */
export function playerPos(): Vector3 | null {
  return heroPos()
}

/**
 * El avatar real queda congelado, aparcado detrás del muro del fondo y
 * oculto por un área pequeña solo sobre ese rincón; el héroe AvatarShape
 * queda fuera del área y visible.
 */
export function setupAvatarOverride() {
  InputModifier.createOrReplace(engine.PlayerEntity, {
    mode: InputModifier.Mode.Standard({ disableAll: true })
  })
  parkAvatar()
  const hideArea = engine.addEntity()
  Transform.create(hideArea, { position: HIDE_CENTER })
  AvatarModifierArea.create(hideArea, {
    area: HIDE_SIZE,
    modifiers: [AvatarModifierType.AMT_HIDE_AVATARS],
    excludeIds: []
  })
  retryParkAvatar()
}

function parkAvatar() {
  void movePlayerTo({ newRelativePosition: PARK_POS })
}

/** Al recargar, el Explorer puede perder el movePlayerTo hecho en main(): se repite hasta que el avatar está dentro del área. */
function retryParkAvatar() {
  let elapsed = 0
  let sinceMove = 0
  const system = (dt: number) => {
    elapsed += dt
    sinceMove += dt
    const pos = Transform.getOrNull(engine.PlayerEntity)?.position
    const parked =
      pos !== undefined &&
      Math.abs(pos.x - HIDE_CENTER.x) <= HIDE_SIZE.x / 2 &&
      Math.abs(pos.z - HIDE_CENTER.z) <= HIDE_SIZE.z / 2
    if (!parked && sinceMove >= PARK_RETRY) {
      sinceMove = 0
      parkAvatar()
    }
    if (parked || elapsed >= PARK_TIMEOUT) engine.removeSystem(system)
  }
  engine.addSystem(system)
}

/** Timers de daño e invulnerabilidad. */
export function playerSystem(dt: number) {
  if (heroLocked()) hurtTimer = PLAYER.respawnInvuln // invulnerable en el derribo; la cuenta empieza al recuperar el control
  else if (hurtTimer > 0) hurtTimer -= dt
  if (gs.hurtFlash > 0) gs.hurtFlash -= dt
  if (gs.lifeLostT > 0) gs.lifeLostT -= dt
  if (outOfLives && gs.phase === 'playing' && heroKnockElapsed() >= DOWN_AT) {
    outOfLives = false
    gs.phase = 'dead' // congela héroe, combate, enemigos, oleadas, proyectiles, jefe y campaña
    heroStayDown()
  }
}

/** INSERT COIN (AR-205): vidas y vida llenas; se levanta en el mismo sitio con la columna de luz. */
export function continueRun() {
  if (gs.phase !== 'dead') return
  gs.lives = PLAYER.lives
  gs.hp = gs.maxHp
  gs.lifeLostT = 0
  gs.phase = 'playing'
  heroGetUp(GETUP_T) // heroLocked(): playerSystem mantiene la invulnerabilidad y empieza a contar al recuperar el control
  hurtTimer = PLAYER.respawnInvuln
  continueFx(heroPos(), gs.floorY)
  sfx('ready')
}

export function damagePlayer(amount: number) {
  if (gs.phase !== 'playing' || hurtTimer > 0) return
  hurtTimer = PLAYER.hurtCooldown
  if (absorbHit()) return
  breakCombo()
  gs.hurtFlash = 0.4 // el flash rojo se mantiene: así ves que te han dado
  if (GOD_MODE) {
    heroHurtEmote()
    sfx('hurt')
    return
  }
  gs.hp -= amount
  if (gs.hp <= 0) {
    // Se pierde una vida y reaparece con vida llena; la última abre el insert coin tras el derribo.
    gs.lives = Math.max(0, gs.lives - 1)
    gs.hp = gs.lives > 0 ? gs.maxHp : 0
    gs.lifeLostT = 1.6
    hurtTimer = PLAYER.respawnInvuln
    outOfLives = gs.lives === 0
    heroKnockdown()
    sfx('death')
  } else {
    heroHurtEmote()
    sfx('hurt')
  }
}

/** Reinicia la run: vida, enemigos, posición. */
export function resetRun() {
  gs.stage = 'castle'
  gs.floorY = 0
  gs.hp = gs.maxHp
  gs.lives = PLAYER.lives
  gs.coins = 0
  gs.powerLevel = 0
  gs.lifeLostT = 0
  gs.phase = 'playing'
  gs.kills = 0
  gs.totalSpawned = 0
  gs.totalDead = 0
  gs.zone = 1
  gs.doorOpen = false
  gs.charge = 0
  gs.charging = false
  gs.hurtFlash = 0
  gs.objective = ''
  hurtTimer = 0
  outOfLives = false
  fireReset()
  resetHero()
  setWideCamera(false)
  activateGameCamera()
}
