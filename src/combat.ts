import { inputSystem, InputAction, PointerEventType } from '@dcl/sdk/ecs'
import { gs } from './gameState'
import { COMBAT } from './config'
import { playerPos } from './player'
import { heroAttackEmote, heroLocked } from './hero'
import { spawnProjectile } from './projectiles'
import { sfx, sfxCharge } from './sfx'

let cooldown = 0
/** Disparos ya lanzados (emote en curso) esperando al frame del puño extendido. */
const pending: { charged: boolean; t: number; dir: number }[] = []
/** Buffer de 1 disparo: un click soltado durante el cooldown sale al acabar el cooldown. */
let buffered: { charged: boolean } | null = null

const ATTACK_KEYS = [InputAction.IA_POINTER, InputAction.IA_PRIMARY]

function anyTriggered(type: PointerEventType): boolean {
  for (const k of ATTACK_KEYS) if (inputSystem.isTriggered(k, type)) return true
  return false
}

function anyHeld(): boolean {
  for (const k of ATTACK_KEYS) if (inputSystem.isPressed(k)) return true
  return false
}

/**
 * Pulso al soltar click/E; manteniendo ≥ chargeMin sale el cañonazo.
 *
 * El input va por EVENTOS (PET_DOWN/PET_UP), no por muestreo de isPressed:
 * un click rápido puede empezar y acabar entre dos ticks de la escena y
 * el muestreo no lo vería nunca.
 */
export function combatSystem(dt: number) {
  if (gs.phase !== 'playing') {
    sfxCharge(false)
    gs.charging = false
    gs.charge = 0
    pending.length = 0
    buffered = null
    cooldown = 0
    return
  }
  if (cooldown > 0) cooldown -= dt

  // agachado o derribado no se dispara: se cancela carga, buffer y disparos sin lanzar.
  // Al levantarse hace falta un PET_DOWN nuevo (mantener pulsado no dispara).
  if (gs.crouching || heroLocked()) {
    if (gs.charging) sfxCharge(false)
    gs.charging = false
    gs.charge = 0
    pending.length = 0
    buffered = null
    return
  }

  const down = anyTriggered(PointerEventType.PET_DOWN)
  const up = anyTriggered(PointerEventType.PET_UP)

  if (down && !gs.charging) {
    gs.charging = true
    gs.charge = 0
    sfxCharge(true)
  }
  if (gs.charging) {
    // soltado: evento UP en este tick, o ya no hay tecla pulsada (UP perdido)
    if (up || !anyHeld()) {
      const charged = gs.charge >= COMBAT.chargeMin
      gs.charging = false
      gs.charge = 0
      sfxCharge(false)
      if (cooldown <= 0) attack(charged)
      else buffered = { charged } // no se pierde: sale al terminar el cooldown
    } else {
      const before = gs.charge
      gs.charge = Math.min(COMBAT.chargeMax, gs.charge + dt)
      // el cañonazo ya está disponible: aviso para soltar
      if (before < COMBAT.chargeMin && gs.charge >= COMBAT.chargeMin) sfx('ready')
    }
  }

  if (buffered && cooldown <= 0) {
    attack(buffered.charged)
    buffered = null
  }

  // disparos retardados al punto del golpe
  for (let i = pending.length - 1; i >= 0; i--) {
    pending[i].t -= dt
    if (pending[i].t <= 0) {
      fire(pending[i].charged, pending[i].dir)
      pending.splice(i, 1)
    }
  }
}

/** Animación ya; el proyectil sale cuando el puño está delante. */
function attack(charged: boolean) {
  heroAttackEmote(charged)
  pending.push({ charged, t: charged ? COMBAT.cannonDelay : COMBAT.pulseDelay, dir: gs.facing })
  cooldown = COMBAT.pulseCooldown
}

function fire(charged: boolean, dir: number) {
  const pp = playerPos()
  if (!pp) return
  sfx(charged ? 'cannon' : 'pulse')
  const spec = charged ? COMBAT.cannon : COMBAT.pulse
  const y = 1.25 + (pp.y > 0.3 ? pp.y : 0)
  spawnProjectile({
    x: pp.x + dir * 0.8,
    y,
    vx: spec.speed * dir,
    damage: spec.damage,
    radius: spec.radius,
    owner: 'player',
    kind: charged ? 'cannon' : 'pulse'
  })
}
