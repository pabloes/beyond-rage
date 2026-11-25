import { engine, SkyboxTime } from '@dcl/sdk/ecs'
import { setupSideCamera } from './camera'
import { setupAvatarOverride, playerSystem } from './player'
import { buildHero, heroSystem } from './hero'
import { combatSystem } from './combat'
import { enemySystem, enemyClockSystem } from './enemies'
import { projectileSystem } from './projectiles'
import { waveSystem } from './waves'
import { setupHud } from './hud'

export function main() {
  // atardecer permanente: castillo oscuro con neones
  SkyboxTime.createOrReplace(engine.RootEntity, { fixedTime: 69000 }) // ~19:10 crepúsculo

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
