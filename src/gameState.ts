export type Phase = 'intro' | 'controls' | 'playing' | 'cutscene' | 'langChoice' | 'ending' | 'dead' | 'victory'
export type Stage = 'castle' | 'rift' | 'interior'
/** Quién dice el subtítulo; '' = rótulo sin cuadro ni retrato. */
export type Speaker = 'hero' | 'princess' | 'wolx' | 'child' | ''

export const gs = {
  phase: 'playing' as Phase,
  stage: 'castle' as Stage,
  floorY: 0,
  objective: '',
  hp: 5,
  maxHp: 5,
  lives: 3,             // nunca baja de 0: a 0 se abre el insert coin (fase 'dead')
  coins: 0,
  powerLevel: 0,
  lifeLostT: 0,         // aviso "LIFE LOST" en el HUD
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
  bossActive: false,
  bossHp: 0,
  bossMaxHp: 1,
  subtitle: '',         // texto grande en pantalla (rótulos, diálogos)
  subtitleT: 0,
  subtitleSpeaker: '' as Speaker,
  lyric: '',            // verso activo del vídeo del final
  enragedBannerT: 0,    // rótulo gráfico «WOLX IS ENRAGED» (fase 2)
  camFocusX: null as number | null  // si no es null, la cámara encuadra este punto
}

type Listener = () => void
const resetListeners: Listener[] = []
export function onReset(fn: Listener) { resetListeners.push(fn) }
export function fireReset() { for (const fn of resetListeners) fn() }
