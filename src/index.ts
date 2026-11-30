import { engine } from '@dcl/sdk/ecs'
import { setupEnvironment } from './environment'
import { setupSideCamera, activateGameCamera, snapCameraToPlayer } from './camera'
import { resetRun, setupAvatarOverride, playerSystem } from './player'
import { buildHero, heroSystem } from './hero'
import { combatSystem } from './combat'
import { enemySystem, enemyClockSystem } from './enemies'
import { projectileSystem, setupProjectiles } from './projectiles'
import { pickupSystem, setupPickups } from './pickups'
import { waveSystem } from './waves'
import { setupHud } from './hud'
import { setupBoss, bossSystem } from './boss'
import { playIntroMap } from './introMap'
import { playTitleCard } from './titleCard'
import { waitForModels } from './loadingGate'
import { setupSfx } from './sfx'
import { INTRO, SKIP_TO_BOSS } from './config'
import { gs } from './gameState'
import { campaignSystem, enterRift } from './campaign'

function opening() {
  if (!INTRO.enabled || SKIP_TO_BOSS) {
    gs.phase = 'playing'
    return
  }
  gs.phase = 'intro'
  playTitleCard(() =>
    playIntroMap(() => {
      activateGameCamera()
      snapCameraToPlayer()
      gs.phase = 'playing'
    })
  )
}

function playAgain() {
  resetRun()
  opening()
}

export function main() {
  setupSfx()
  setupEnvironment()
  setupSideCamera()
  setupAvatarOverride()
  buildHero()
  setupProjectiles()
  setupPickups()
  setupHud(playAgain)
  setupBoss(enterRift)
  waitForModels(opening)

  engine.addSystem(enemyClockSystem)
  engine.addSystem(heroSystem)
  engine.addSystem(playerSystem)
  engine.addSystem(combatSystem)
  engine.addSystem(enemySystem)
  engine.addSystem(projectileSystem)
  engine.addSystem(waveSystem)
  engine.addSystem(bossSystem)
  engine.addSystem(campaignSystem)
  engine.addSystem(pickupSystem, 99_999) // después de los cambios de zona de las oleadas y la campaña
}
