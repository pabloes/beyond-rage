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
import { setupMobileControls } from './mobileControls'
import { runStatsSystem } from './runStats'
import { parrySystem, slowed } from './parry'
import { reportProgress, sendEvent, startRun } from './statsClient'

function opening() {
  startRun()
  reportProgress(1, 'castle')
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
  sendEvent('enter')
  setupSfx()
  setupEnvironment()
  setupSideCamera()
  setupAvatarOverride()
  buildHero()
  setupProjectiles()
  setupPickups()
  setupHud(playAgain)
  setupMobileControls()
  setupBoss(enterRift)
  waitForModels(opening)

  engine.addSystem(enemyClockSystem)
  engine.addSystem(heroSystem)
  engine.addSystem(playerSystem)
  engine.addSystem(parrySystem)
  engine.addSystem(combatSystem)
  engine.addSystem(enemySystem)
  engine.addSystem(slowed(projectileSystem))
  engine.addSystem(waveSystem)
  engine.addSystem(slowed(bossSystem))
  engine.addSystem(slowed(campaignSystem))
  engine.addSystem(runStatsSystem)
  engine.addSystem(pickupSystem, 99_999) // después de los cambios de zona de las oleadas y la campaña
}
