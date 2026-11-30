import { engine, Transform, InputModifier, AvatarModifierArea, AvatarModifierType } from '@dcl/sdk/ecs'
import { Vector3 } from '@dcl/sdk/math'
import { movePlayerTo } from '~system/RestrictedActions'
import { gs, fireReset } from './gameState'
import { PLAYER, GOD_MODE } from './config'
import { heroPos, resetHero, heroHurtEmote, heroKnockdown, heroLocked } from './hero'
import { activateGameCamera, setWideCamera } from './camera'
import { sfx } from './sfx'

let hurtTimer = 0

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
  void movePlayerTo({ newRelativePosition: Vector3.create(2, 0, 29.5) })
  const hideArea = engine.addEntity()
  Transform.create(hideArea, { position: Vector3.create(2, 2.5, 29.5) })
  AvatarModifierArea.create(hideArea, {
    area: Vector3.create(6, 6, 5),
    modifiers: [AvatarModifierType.AMT_HIDE_AVATARS],
    excludeIds: []
  })
}

/** Timers de daño e invulnerabilidad. */
export function playerSystem(dt: number) {
  if (heroLocked()) hurtTimer = PLAYER.respawnInvuln // invulnerable en el derribo; la cuenta empieza al recuperar el control
  else if (hurtTimer > 0) hurtTimer -= dt
  if (gs.hurtFlash > 0) gs.hurtFlash -= dt
  if (gs.lifeLostT > 0) gs.lifeLostT -= dt
}

export function damagePlayer(amount: number) {
  if (gs.phase !== 'playing' || hurtTimer > 0) return
  hurtTimer = PLAYER.hurtCooldown
  gs.hurtFlash = 0.4 // el flash rojo se mantiene: así ves que te han dado
  if (GOD_MODE) {
    heroHurtEmote()
    sfx('hurt')
    return
  }
  gs.hp -= amount
  if (gs.hp <= 0) {
    // Sin game over: se pierde una vida (puede bajar de 0 sin límite) y reaparece con vida llena.
    gs.lives -= 1
    gs.hp = gs.maxHp
    gs.lifeLostT = 1.6
    hurtTimer = PLAYER.respawnInvuln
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
  fireReset()
  resetHero()
  setWideCamera(false)
  activateGameCamera()
}
