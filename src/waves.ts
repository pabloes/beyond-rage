import { gs, onReset } from './gameState'
import { playerPos } from './player'
import { setHeroBounds, placeHero } from './hero'
import { MIN_X, BOSS, SKIP_TO_BOSS } from './config'
import { spawnEnemy, enemies } from './enemies'
import { sfx } from './sfx'
import { initializeZoneGate, setZoneGateOpen } from './zoneGate'

/** Zonas del pasillo: cada una se activa al cruzar su X. */
type Zone = { triggerX: number; spawned: boolean; spawn: () => void }

const zones: Zone[] = [
  {
    triggerX: 0, spawned: false,
    spawn: () => { spawnEnemy('bat', 14) }
  },
  {
    triggerX: 20, spawned: false,
    spawn: () => { spawnEnemy('viper', 30); spawnEnemy('bat', 26) }
  },
  {
    triggerX: 36, spawned: false,
    spawn: () => { spawnEnemy('spitter', 46); spawnEnemy('viper', 52); spawnEnemy('bat', 43) }
  }
]

let runTime = 0

let skipped = false

export function waveSystem(dt: number) {
  initializeZoneGate()
  if (gs.phase !== 'playing' || gs.stage !== 'castle') return
  // atajo de pruebas: pasillo superado, héroe en la puerta de la sala
  if (SKIP_TO_BOSS && !skipped) {
    skipped = true
    for (const z of zones) z.spawned = true
    gs.zone = zones.length
    gs.doorOpen = true
    openDoor()
    placeHero(63)
  }
  runTime += dt
  // tras un reload/reset la posición del avatar tarda unos frames en asentarse
  if (runTime < 1.5) return
  const pp = playerPos()
  if (!pp) return

  for (let i = 0; i < zones.length; i++) {
    const z = zones[i]
    if (!z.spawned && pp.x >= z.triggerX) {
      z.spawned = true
      gs.zone = i + 1
      sfx('alert')
      z.spawn()
    }
  }

  // puerta: se abre cuando todas las zonas están limpias
  if (!gs.doorOpen && zones.every(z => z.spawned) && enemies.length === 0) {
    gs.doorOpen = true
    sfx('door')
    openDoor()
  }
}

function openDoor() {
  setHeroBounds(MIN_X, BOSS.arenaMax)
  setZoneGateOpen(true)
}

/** Cierra la puerta tras el héroe al empezar el combate con Wolx. */
export function closeDoor() {
  if (setZoneGateOpen(false)) sfx('door')
}

onReset(() => {
  runTime = 0
  skipped = false
  for (const z of zones) z.spawned = false
  setZoneGateOpen(false, true)
})
