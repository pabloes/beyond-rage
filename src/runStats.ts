import { COMBO, SCORE } from './config'
import { gs, onReset, Phase } from './gameState'

/** Combo y estadísticas de la partida (AR-187); continues, monedas y kills acumulados para la puntuación (AR-210). */
export const runStats = {
  time: 0, // segundos en fase 'playing': no cuentan cinemáticas, diálogos ni controles
  combo: 0,
  maxCombo: 0,
  shotsFired: 0,
  shotsLanded: 0,
  continues: 0,
  coins: 0, // gs.coins y gs.kills vuelven a 0 al reiniciar o cambiar de escenario: aquí se acumulan
  kills: 0
}

let seenCoins = 0
let seenKills = 0
let lastPhase: Phase = gs.phase
let keepOnReset = false

export function coinMultiplier() {
  return Math.min(COMBO.maxMultiplier, 1 + Math.floor(runStats.combo / COMBO.hitsPerStep))
}

export function registerShot() {
  runStats.shotsFired++
}

/**
 * Impacto de un disparo en un objetivo. `shot` son los objetivos ya tocados por ese disparo (lo comparten los
 * tres pulsos del triple), así que cuenta una sola vez para la precisión. Sin daño no suma combo.
 */
export function registerHit(shot: Set<number>, target: number, damaged = true) {
  if (shot.size === 0) runStats.shotsLanded++
  shot.add(target)
  if (damaged) runStats.maxCombo = Math.max(runStats.maxCombo, ++runStats.combo)
}

export function breakCombo() {
  runStats.combo = 0
}

export function accuracyPercent() {
  return runStats.shotsFired === 0 ? 0 : Math.round((100 * runStats.shotsLanded) / runStats.shotsFired)
}

export function formatTime(seconds: number) {
  const total = Math.floor(seconds)
  const rest = total % 60
  return `${Math.floor(total / 60)}:${rest < 10 ? '0' : ''}${rest}`
}

/** El siguiente reset viene de continuar desde checkpoint: conserva las estadísticas. */
export function keepStatsOnNextReset() {
  keepOnReset = true
}

export type ScoreInput = {
  coins: number
  kills: number
  maxCombo: number
  accuracy: number
  time: number
  lives: number
  continues: number
  won: boolean
}

export type Score = { total: number; coins: number; kills: number; combo: number; accuracy: number; time: number; lives: number }

/** Puntuación total y desglose (AR-210). `lives` incluye el extra «sin continuar». */
export function computeScore(r: ScoreInput): Score {
  const parts = {
    coins: r.coins * SCORE.perCoin,
    kills: r.kills * SCORE.perKill,
    combo: r.maxCombo * SCORE.perComboHit,
    accuracy: r.accuracy * SCORE.perAccuracyPoint,
    time: r.won ? Math.max(0, Math.floor(SCORE.parTime - r.time)) * SCORE.perSecondUnder : 0,
    lives: r.won && r.continues === 0 ? r.lives * SCORE.perLife + SCORE.noContinue : 0
  }
  return { total: parts.coins + parts.kills + parts.combo + parts.accuracy + parts.time + parts.lives, ...parts }
}

export function currentScore() {
  return computeScore({
    coins: runStats.coins,
    kills: runStats.kills,
    maxCombo: runStats.maxCombo,
    accuracy: accuracyPercent(),
    time: runStats.time,
    lives: gs.lives,
    continues: runStats.continues,
    won: gs.phase === 'victory'
  })
}

export function runStatsSystem(dt: number) {
  if (gs.phase === 'playing') runStats.time += dt
  // insert coin (continueRun) y retryCheckpoint salen de 'dead' a 'playing'
  if (lastPhase === 'dead' && gs.phase === 'playing') runStats.continues++
  lastPhase = gs.phase
  if (gs.coins > seenCoins) runStats.coins += gs.coins - seenCoins
  if (gs.kills > seenKills) runStats.kills += gs.kills - seenKills
  seenCoins = gs.coins
  seenKills = gs.kills
}

onReset(() => {
  seenCoins = seenKills = 0
  if (keepOnReset) {
    keepOnReset = false
    runStats.combo = 0
    return
  }
  Object.assign(runStats, { time: 0, combo: 0, maxCombo: 0, shotsFired: 0, shotsLanded: 0, continues: 0, coins: 0, kills: 0 })
})
