import { engine } from '@dcl/sdk/ecs'
import { setupEnvironment } from './environment'
import { setupSideCamera } from './camera'
import { setupAvatarOverride, playerSystem } from './player'
import { buildHero, heroSystem } from './hero'
import { combatSystem } from './combat'
import { enemySystem, enemyClockSystem } from './enemies'
import { projectileSystem } from './projectiles'
import { waveSystem } from './waves'
import { setupHud } from './hud'

export function main() {
  setupEnvironment()
  setupSideCamera()
  setupAvatarOverride()
  buildHero()
  setupHud()

  engine.addSystem(enemyClockSystem)
  engine.addSystem(heroSystem)
  engine.addSystem(playerSystem)
  engine.addSystem(combatSystem)
  engine.addSystem(enemySystem)
  engine.addSystem(projectileSystem)
  engine.addSystem(waveSystem)
}
