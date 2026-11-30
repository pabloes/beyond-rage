'use strict'
// Beyond Rage stats & leaderboard service (AR-211). Node 20, no dependencies.
const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')

const PORT = Number(process.env.PORT) || 80
const DATA_DIR = path.resolve(process.env.DATA_DIR || '/data')
const EVENTS_FILE = path.join(DATA_DIR, 'events.jsonl')
const PLAYERS_FILE = path.join(DATA_DIR, 'players.json')
const MAX_BODY = 8 * 1024
const RATE_LIMIT = Number(process.env.RATE_LIMIT) || 60 // events per IP per minute
const MAX_EVENTS_BYTES = Number(process.env.MAX_EVENTS_MB || 500) * 1024 * 1024 // stop appending past this

const TYPES = new Set(['enter', 'progress', 'score', 'video_end', 'final_screen'])
const SCORE_PARTS = ['coins', 'kills', 'combo', 'accuracy', 'time', 'lives']

fs.mkdirSync(DATA_DIR, { recursive: true })
/** @type {Record<string, any>} */
let players = {}
try {
  players = JSON.parse(fs.readFileSync(PLAYERS_FILE, 'utf8'))
} catch (e) {
  if (e.code !== 'ENOENT') throw e
}
let eventsBytes = 0
try {
  eventsBytes = fs.statSync(EVENTS_FILE).size
} catch {}

// players.json: debounced atomic write (tmp + rename) so bursts don't rewrite the file per event.
let saveTimer = null
function scheduleSave() {
  if (saveTimer) return
  saveTimer = setTimeout(saveNow, 500)
}
function saveNow() {
  clearTimeout(saveTimer)
  saveTimer = null
  const tmp = `${PLAYERS_FILE}.${process.pid}.tmp`
  fs.writeFileSync(tmp, JSON.stringify(players))
  fs.renameSync(tmp, PLAYERS_FILE)
}

// Per-IP fixed-window rate limit.
const hits = new Map()
function limited(ip) {
  const now = Date.now()
  const h = hits.get(ip)
  if (!h || now - h.start > 60_000) {
    hits.set(ip, { start: now, n: 1 })
    return false
  }
  return ++h.n > RATE_LIMIT
}
setInterval(() => {
  const now = Date.now()
  for (const [ip, h] of hits) if (now - h.start > 60_000) hits.delete(ip)
}, 60_000).unref()

const isStr = (v, max) => typeof v === 'string' && v.length > 0 && v.length <= max
const isNum = (v) => typeof v === 'number' && Number.isFinite(v)
const isInt = (v) => Number.isInteger(v) && v >= 0 && v <= 1e9

/** Returns an error message, or null if the event is valid. Normalizes `ev.data`. */
function validate(ev) {
  if (!ev || typeof ev !== 'object' || Array.isArray(ev)) return 'body must be a JSON object'
  if (!TYPES.has(ev.type)) return `type must be one of ${[...TYPES].join(', ')}`
  if (!isStr(ev.userId, 100) || !/^[\w:.@-]+$/.test(ev.userId)) return 'userId required (≤100 chars, [A-Za-z0-9_:.@-])'
  if (ev.name !== undefined && ev.name !== null && (typeof ev.name !== 'string' || ev.name.length > 64)) return 'name must be a string ≤64 chars'
  if (ev.runId !== undefined && ev.runId !== null && !isStr(ev.runId, 64)) return 'runId must be a string ≤64 chars'
  const d = ev.data === undefined || ev.data === null ? {} : ev.data
  if (typeof d !== 'object' || Array.isArray(d)) return 'data must be an object'
  ev.data = d
  switch (ev.type) {
    case 'progress':
      if (!isInt(d.step)) return 'progress: data.step (integer ≥0, order of the stage/phase) required'
      if (d.label !== undefined && !isStr(d.label, 64)) return 'progress: data.label must be a string ≤64 chars'
      break
    case 'score':
      if (!isInt(d.total)) return 'score: data.total (integer ≥0) required'
      if (typeof d.won !== 'boolean') return 'score: data.won (boolean) required'
      if (d.continues !== undefined && !isInt(d.continues)) return 'score: data.continues must be an integer ≥0'
      if (d.time !== undefined && !isNum(d.time)) return 'score: data.time must be a number'
      if (d.breakdown !== undefined) {
        if (typeof d.breakdown !== 'object' || Array.isArray(d.breakdown) || d.breakdown === null) return 'score: data.breakdown must be an object'
        for (const [k, v] of Object.entries(d.breakdown)) if (!SCORE_PARTS.includes(k) || !isNum(v)) return `score: invalid breakdown field ${k}`
      }
      break
    case 'video_end':
      if (typeof d.complete !== 'boolean') return 'video_end: data.complete (boolean) required'
      break
  }
  return null
}

function applyEvent(ev, ts) {
  const p = (players[ev.userId] ??= {
    userId: ev.userId,
    name: '',
    firstSeen: ts,
    lastSeen: ts,
    runs: 0,
    lastRunId: null,
    maxProgress: null,
    best: null,
    videoComplete: false,
    reachedFinal: false
  })
  p.lastSeen = ts
  if (ev.name) p.name = ev.name.trim()
  // A run counts once per new runId; events without runId count a run on score.
  if (ev.runId ? ev.runId !== p.lastRunId : ev.type === 'score') p.runs++
  if (ev.runId) p.lastRunId = ev.runId
  const d = ev.data
  if (ev.type === 'progress' && (!p.maxProgress || d.step > p.maxProgress.step)) p.maxProgress = { step: d.step, label: d.label ?? null, at: ts }
  if (ev.type === 'score' && (!p.best || d.total > p.best.total))
    p.best = { total: d.total, breakdown: d.breakdown ?? null, won: d.won, continues: d.continues ?? null, time: d.time ?? null, at: ts }
  if (ev.type === 'video_end' && d.complete) p.videoComplete = true
  if (ev.type === 'final_screen') p.reachedFinal = true
}

const shortId = (id) => (id.length > 12 ? `${id.slice(0, 6)}…${id.slice(-4)}` : id)

function leaderboard(limit) {
  return Object.values(players)
    .filter((p) => p.best)
    .sort((a, b) => b.best.total - a.best.total || a.best.at.localeCompare(b.best.at))
    .slice(0, limit)
    .map((p, i) => ({ rank: i + 1, name: p.name || shortId(p.userId), userId: shortId(p.userId), points: p.best.total, won: p.best.won, reachedFinal: p.reachedFinal, videoComplete: p.videoComplete, date: p.best.at }))
}

function totals() {
  const all = Object.values(players)
  return {
    players: all.length,
    runs: all.reduce((s, p) => s + p.runs, 0),
    reachedFinal: all.filter((p) => p.reachedFinal).length,
    videoComplete: all.filter((p) => p.videoComplete).length
  }
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`)

function page() {
  const t = totals()
  const rows = leaderboard(100)
    .map((r) => `<tr><td>${r.rank}</td><td>${esc(r.name)}</td><td class="id">${esc(r.userId)}</td><td>${r.points}</td><td>${r.won ? '✔' : ''}</td><td>${r.reachedFinal ? '✔' : ''}</td><td>${r.videoComplete ? '✔' : ''}</td><td>${r.date.slice(0, 10)}</td></tr>`)
    .join('')
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Beyond Rage · Leaderboard</title><style>
body{background:#05050a;color:#e8f9ff;font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem}
h1{color:#59e6ff;text-shadow:0 0 8px #59e6ff;letter-spacing:.1em}
.tot{display:flex;gap:1rem;flex-wrap:wrap;margin-bottom:1.5rem}.tot div{border:1px solid #ff4dff;box-shadow:0 0 6px #ff4dff;padding:.5rem 1rem}
.tot b{display:block;font-size:1.6rem;color:#ff4dff}table{width:100%;border-collapse:collapse}
th,td{padding:.4rem;border-bottom:1px solid #222;text-align:left}th{color:#59e6ff}.id{color:#888;font-family:monospace}
</style></head><body><h1>BEYOND RAGE</h1>
<div class="tot"><div><b>${t.players}</b>players</div><div><b>${t.runs}</b>runs</div><div><b>${t.reachedFinal}</b>reached the end</div><div><b>${t.videoComplete}</b>watched the full video</div></div>
<table><thead><tr><th>#</th><th>Name</th><th>ID</th><th>Points</th><th>Win</th><th>Reached the end</th><th>Watched the full video</th><th>Date</th></tr></thead><tbody>${rows || '<tr><td colspan="8">No scores yet</td></tr>'}</tbody></table>
</body></html>`
}

function send(res, status, body, type = 'application/json; charset=utf-8') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store' })
  res.end(typeof body === 'string' ? body : JSON.stringify(body))
}

const server = http.createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*')
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type')
  res.setHeader('Access-Control-Max-Age', '86400')
  if (req.method === 'OPTIONS') return res.writeHead(204).end()

  const url = new URL(req.url, 'http://x')
  if (req.method === 'GET' && url.pathname === '/health') return send(res, 200, { ok: true })
  if (req.method === 'GET' && url.pathname === '/') return send(res, 200, page(), 'text/html; charset=utf-8')
  if (req.method === 'GET' && url.pathname === '/leaderboard') {
    const n = Number.parseInt(url.searchParams.get('limit') ?? '20', 10)
    const limit = Math.min(100, Math.max(1, Number.isNaN(n) ? 20 : n))
    return send(res, 200, { leaderboard: leaderboard(limit), totals: totals() })
  }
  if (req.method !== 'POST' || url.pathname !== '/event') return send(res, 404, { error: 'not found' })

  // CapRover sits behind nginx: the client IP is the first X-Forwarded-For entry.
  const ip = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || req.socket.remoteAddress
  if (limited(ip)) return send(res, 429, { error: 'too many requests' })

  let size = 0
  const chunks = []
  req.on('data', (c) => {
    size += c.length
    if (size > MAX_BODY) {
      if (!res.headersSent) send(res, 413, { error: 'body too large (max 8 KB)' })
      req.destroy()
    } else chunks.push(c)
  })
  req.on('end', () => {
    if (size > MAX_BODY) return
    let ev
    try {
      ev = JSON.parse(Buffer.concat(chunks).toString('utf8'))
    } catch {
      return send(res, 400, { error: 'invalid JSON' })
    }
    const err = validate(ev)
    if (err) return send(res, 400, { error: err })
    const ts = new Date().toISOString()
    const line = JSON.stringify({ ts, ip, type: ev.type, userId: ev.userId, name: ev.name ?? null, runId: ev.runId ?? null, data: ev.data }) + '\n'
    if (eventsBytes < MAX_EVENTS_BYTES) {
      fs.appendFileSync(EVENTS_FILE, line)
      eventsBytes += Buffer.byteLength(line)
    }
    applyEvent(ev, ts)
    scheduleSave()
    send(res, 200, { ok: true })
  })
})

function shutdown() {
  if (saveTimer) saveNow()
  process.exit(0)
}
process.on('SIGTERM', shutdown)
process.on('SIGINT', shutdown)

server.listen(PORT, () => console.log(`stats listening on :${PORT}, data in ${DATA_DIR}`))
