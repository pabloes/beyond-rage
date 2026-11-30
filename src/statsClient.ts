import { engine, executeTask } from '@dcl/sdk/ecs'
import { getPlayer } from '@dcl/sdk/players'
import { STATS_URL } from './config'
import { accuracyPercent, currentScore, runStats } from './runStats'

/** Envío de stats y leaderboard (AR-212) contra el servicio de AR-211. Con STATS_URL vacía no hace nada. */
export type StatsEvent = 'enter' | 'progress' | 'score' | 'video_end' | 'final_screen'
export type LeaderboardRow = { rank: number; name: string; userId: string; points: number }

type Pending = { type: StatsEvent; runId: string; data: Record<string, unknown> }

const queue: Pending[] = []
let flushing = false
let lastPost: Promise<void> = Promise.resolve()
let runId = ''
let runProgress = -1
let runFinished = false

/** Lo lee leaderboardUi: rows null = oculto. localId va abreviado como el userId del servidor. */
export const leaderboard = { rows: null as LeaderboardRow[] | null, localId: '' }

const shortId = (id: string) => (id.length > 12 ? `${id.slice(0, 6)}…${id.slice(-4)}` : id)

/** Encola el evento: sale en cuanto getPlayer() tiene userId (no lo tiene en los primeros frames). */
export function sendEvent(type: StatsEvent, data: Record<string, unknown> = {}) {
  if (!STATS_URL) return
  queue.push({ type, runId, data })
  if (!flushing) {
    flushing = true
    engine.addSystem(flushSystem)
  }
}

function flushSystem() {
  const player = getPlayer()
  if (!player?.userId) return
  engine.removeSystem(flushSystem)
  flushing = false
  leaderboard.localId = shortId(player.userId)
  for (const ev of queue.splice(0)) post(ev, player.userId, player.name ?? '')
}

function post(ev: Pending, userId: string, name: string) {
  const body = JSON.stringify({ type: ev.type, userId, name: name.slice(0, 64), runId: ev.runId || undefined, data: ev.data })
  const request = (async () => {
    try {
      const res = await fetch(`${STATS_URL}/event`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body })
      if (!res.ok) console.log(`stats: ${ev.type} -> ${res.status}`)
    } catch (e) {
      console.log(`stats: ${ev.type} failed`, e)
    }
  })()
  lastPost = lastPost.then(() => request)
  executeTask(() => request)
}

/** Partida nueva (no continue): nuevo runId y se olvida el leaderboard anterior. */
export function startRun() {
  runId = `${Date.now().toString(36)}-${Math.floor(Math.random() * 1e9).toString(36)}`
  runProgress = -1
  runFinished = false
  leaderboard.rows = null
}

/** Escenario o fase alcanzada; solo sale si avanza respecto a lo ya enviado en esta partida. */
export function reportProgress(step: number, label: string) {
  if (step <= runProgress) return
  runProgress = step
  sendEvent('progress', { step, label })
}

/** Pantalla final tras la victoria: score una vez por partida y, cuando el servidor lo ha recibido, el leaderboard. */
export function reportFinal() {
  sendEvent('final_screen')
  if (runFinished || !STATS_URL) return
  runFinished = true
  const { total, ...breakdown } = currentScore()
  sendEvent('score', { total, breakdown, won: true, continues: runStats.continues, time: Math.round(runStats.time) })
  const requestedFor = runId
  engine.addSystem(function waitScore() {
    if (flushing) return
    engine.removeSystem(waitScore)
    executeTask(async () => {
      await lastPost
      if (requestedFor === runId) await loadLeaderboard()
    })
  })
}

async function loadLeaderboard() {
  try {
    const res = await fetch(`${STATS_URL}/leaderboard?limit=10`)
    if (!res.ok) throw new Error(`status ${res.status}`)
    const rows: unknown = (await res.json())?.leaderboard
    leaderboard.rows = Array.isArray(rows) && rows.length > 0 ? (rows as LeaderboardRow[]) : null
  } catch (e) {
    leaderboard.rows = null
    console.log('stats: leaderboard failed', e)
  }
}
