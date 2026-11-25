import { engine } from '@dcl/sdk/ecs'
import { setupEnvironment } from './environment'
import { setupSideCamera, activateGameCamera, snapCameraToPlayer } from './camera'
import { setupAvatarOverride, playerSystem } from './player'
import { buildHero, heroSystem } from './hero'
import { combatSystem } from './combat'
import { enemySystem, enemyClockSystem } from './enemies'
import { projectileSystem } from './projectiles'
import { waveSystem } from './waves'
import { setupHud } from './hud'
import { setupIntro } from './intro'
import { INTRO } from './config'
import { gs } from './gameState'

export function main() {
  setupEnvironment()
  setupSideCamera()
  setupAvatarOverride()
  buildHero()
  setupHud()

  // cinemática de apertura: toma la cámara y la devuelve al acabar
  if (INTRO.enabled) {
    gs.phase = 'intro'
    setupIntro(() => {
      activateGameCamera()
      snapCameraToPlayer()
    })
  }

  engine.addSystem(enemyClockSystem)
  engine.addSystem(heroSystem)
  engine.addSystem(playerSystem)
  engine.addSystem(combatSystem)
  engine.addSystem(enemySystem)
  engine.addSystem(projectileSystem)
  engine.addSystem(waveSystem)
}
