import { engine, Transform, Material } from '@dcl/sdk/ecs'
import { Color3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { playerPos } from './player'
import { spawnEnemy, enemies } from './enemies'

/** Zonas del pasillo: cada una se activa al cruzar su X. */
type Zone = { triggerX: number; spawned: boolean; spawn: () => void }

const zones: Zone[] = [
  {
    triggerX: 0, spawned: false,
    spawn: () => { spawnEnemy('bat', 14); spawnEnemy('bat', 18) }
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

export function waveSystem(dt: number) {
  if (gs.phase !== 'playing') return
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
      z.spawn()
    }
  }

  // puerta: se abre cuando todas las zonas están limpias
  if (!gs.doorOpen && zones.every(z => z.spawned) && enemies.length === 0) {
    gs.doorOpen = true
    openDoor()
  }
  // victoria al llegar a la puerta abierta
  if (gs.doorOpen && pp.x > 60.5) {
    gs.phase = 'victory'
  }
}

function openDoor() {
  const door = engine.getEntityOrNullByName('Boss Door')
  if (!door) return
  Material.setPbrMaterial(door, {
    emissiveColor: Color3.create(0.4, 1, 1),
    emissiveIntensity: 8
  })
  // la puerta se hunde en el suelo
  const t = Transform.getMutable(door)
  t.position.y = -1.6
}

onReset(() => {
  runTime = 0
  for (const z of zones) z.spawned = false
  const door = engine.getEntityOrNullByName('Boss Door')
  if (door) {
    const t = Transform.getMutable(door)
    t.position.y = 2
    Material.setPbrMaterial(door, {
      emissiveColor: Color3.create(1, 0.25, 0.85),
      emissiveIntensity: 3
    })
  }
})
