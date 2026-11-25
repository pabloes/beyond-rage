import { inputSystem, InputAction } from '@dcl/sdk/ecs'
import { Color3 } from '@dcl/sdk/math'
import { gs } from './gameState'
import { COMBAT } from './config'
import { playerPos } from './player'
import { heroAttackEmote } from './hero'
import { spawnProjectile } from './projectiles'

let cooldown = 0
let pending: { charged: boolean; t: number } | null = null

/** Pulso al soltar click/E; manteniendo ≥ chargeMin sale el cañonazo. */
export function combatSystem(dt: number) {
  if (gs.phase !== 'playing') { gs.charging = false; gs.charge = 0; return }
  if (cooldown > 0) cooldown -= dt

  const held = inputSystem.isPressed(InputAction.IA_POINTER) || inputSystem.isPressed(InputAction.IA_PRIMARY)
  if (held) {
    gs.charging = true
    gs.charge = Math.min(COMBAT.chargeMax, gs.charge + dt)
  } else if (gs.charging) {
    // soltado → animación ya, proyectil cuando el puño esté delante
    const charged = gs.charge >= COMBAT.chargeMin
    gs.charging = false
    gs.charge = 0
    if (cooldown <= 0) {
      heroAttackEmote(charged)
      pending = { charged, t: charged ? COMBAT.cannonDelay : COMBAT.pulseDelay }
      cooldown = COMBAT.pulseCooldown
    }
  }

  // disparo retardado al punto del golpe
  if (pending) {
    pending.t -= dt
    if (pending.t <= 0) {
      fire(pending.charged)
      pending = null
    }
  }
}

function fire(charged: boolean) {
  const pp = playerPos()
  if (!pp) return
  const spec = charged ? COMBAT.cannon : COMBAT.pulse
  const y = (gs.crouching ? 0.75 : 1.25) + (pp.y > 0.3 ? pp.y : 0)
  spawnProjectile({
    x: pp.x + gs.facing * 0.8,
    y,
    vx: spec.speed * gs.facing,
    life: spec.life,
    damage: spec.damage,
    radius: spec.radius,
    owner: 'player',
    kind: charged ? 'cannon' : 'pulse',
    color: charged ? Color3.create(1, 0.35, 1) : Color3.create(0.35, 0.9, 1),
    scale: charged ? 0.55 : 0.4,
    sphere: charged
  })
}
