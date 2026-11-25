export type Phase = 'intro' | 'playing' | 'dead' | 'victory'

export const gs = {
  phase: 'playing' as Phase,
  hp: 5,
  maxHp: 5,
  crouching: false,
  facing: 1,            // 1 = hacia la puerta (+X), -1 = hacia atrás
  charge: 0,            // segundos acumulados manteniendo el botón
  charging: false,
  kills: 0,
  zone: 1,
  totalSpawned: 0,
  totalDead: 0,
  doorOpen: false,
  hurtFlash: 0,         // para tintar la pantalla al recibir daño
}

type Listener = () => void
const resetListeners: Listener[] = []
export function onReset(fn: Listener) { resetListeners.push(fn) }
export function fireReset() { for (const fn of resetListeners) fn() }
