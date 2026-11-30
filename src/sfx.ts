import { engine, Entity, Transform, AudioSource } from '@dcl/sdk/ecs'
import { Vector3 } from '@dcl/sdk/math'
import { LANE_Z, MUSIC_VOLUME } from './config'
import { gs, onReset } from './gameState'

/**
 * Efectos de sonido del juego (35 clips y 2 ambientes de assets/audio/fx,
 * generados con IA: tools/ref/audio/sfx_prompts.md).
 *
 * DECISIONES, por si extraña algo:
 *
 * - Todo suena en `global: true` (sin posición). El avatar real —que es el
 *   oyente— está congelado detrás del muro del fondo en (2, 0, 29.5) mientras
 *   el héroe AvatarShape corre por el pasillo; con audio espacial un enemigo
 *   en x=50 quedaría a 48 m del oyente y no se oiría nada.
 * - Cada AudioSource necesita Transform aunque sea global: el Explorer solo
 *   crea la fuente para entidades que lo llevan, y si falta no suena ni avisa.
 * - Un AudioSource reproduce un clip a la vez, así que los disparos van por un
 *   pool rotatorio: un cañonazo no se come el impacto que provoca.
 * - Se dispara con `AudioSource.playSound`, nunca tocando `playing` a mano:
 *   el CRDT descarta la escritura si el valor no cambia y el segundo disparo
 *   se quedaría mudo.
 */

const DIR = 'assets/audio/fx/'

/**
 * vol    · mezcla fina (compensa la sonoridad de clips igualados por RMS)
 * spread · variación aleatoria de tono, ±fracción (0 en lo melódico)
 * gap    · antirrebote: segundos mínimos entre dos disparos del mismo efecto
 */
const FX = {
  pulse:        { vol: 0.62, spread: 0.06, gap: 0.08 },
  cannon:       { vol: 1.00, spread: 0.05, gap: 0.10 },
  charge:       { vol: 0.95, spread: 0.00, gap: 0.10 },
  ready:        { vol: 0.60, spread: 0.00, gap: 0.20 },
  jump:         { vol: 0.76, spread: 0.06, gap: 0.08 },
  djump:        { vol: 1.00, spread: 0.06, gap: 0.08 },
  land:         { vol: 0.72, spread: 0.07, gap: 0.10 },
  hurt:         { vol: 0.92, spread: 0.05, gap: 0.25 },
  death:        { vol: 0.90, spread: 0.00, gap: 0.80 },
  hit:          { vol: 1.00, spread: 0.07, gap: 0.05 },
  die_viper:    { vol: 1.00, spread: 0.06, gap: 0.05 },
  die_spitter:  { vol: 0.82, spread: 0.06, gap: 0.05 },
  viper_charge: { vol: 0.86, spread: 0.04, gap: 0.15 },
  viper_beam:   { vol: 0.73, spread: 0.05, gap: 0.10 },
  spit:         { vol: 0.83, spread: 0.07, gap: 0.10 },
  boom:         { vol: 1.00, spread: 0.06, gap: 0.08 },
  door:         { vol: 0.90, spread: 0.00, gap: 1.00 },
  victory:      { vol: 1.00, spread: 0.00, gap: 1.00 },
  click:        { vol: 0.70, spread: 0.00, gap: 0.05 },
  alert:        { vol: 0.80, spread: 0.00, gap: 0.30 },
  // ── Wolx, el jefe ──
  boss_roar:      { vol: 0.70, spread: 0.00, gap: 1.00 },
  boss_rage:      { vol: 1.00, spread: 0.00, gap: 1.00 },
  boss_grunt:     { vol: 1.00, spread: 0.06, gap: 0.25 },
  boss_swing:     { vol: 1.00, spread: 0.08, gap: 0.12 },
  boss_dash:      { vol: 0.85, spread: 0.04, gap: 0.30 },
  boss_step:      { vol: 0.55, spread: 0.09, gap: 0.10 },
  boss_wall:      { vol: 0.76, spread: 0.05, gap: 0.50 },
  boss_leap:      { vol: 1.00, spread: 0.06, gap: 0.30 },
  boss_slam:      { vol: 1.00, spread: 0.04, gap: 0.40 },
  boss_beam_wind: { vol: 1.00, spread: 0.03, gap: 0.30 },
  boss_beam:      { vol: 1.00, spread: 0.03, gap: 0.30 },
  boss_hit:       { vol: 0.95, spread: 0.07, gap: 0.05 },
  boss_crit:      { vol: 1.00, spread: 0.06, gap: 0.08 },
  boss_defeat:    { vol: 0.82, spread: 0.00, gap: 1.00 },
  rift:           { vol: 1.00, spread: 0.00, gap: 1.00 }
}
export type SfxName = keyof typeof FX

/**
 * Ambiente y música en bucle. Van en .ogg y no en .mp3 porque el mp3 añade
 * silencio de códec en los extremos y la junta del bucle se oiría.
 */
const LOOPS = {
  corridor:  { file: DIR + 'amb_corridor.ogg', vol: 0.32 },
  throne:    { file: DIR + 'amb_throne.ogg', vol: 0.30 },
  castle:    { file: 'assets/audio/music/castle.ogg', vol: MUSIC_VOLUME },
  otherside: { file: 'assets/audio/music/otherside.ogg', vol: MUSIC_VOLUME },
  interior:  { file: 'assets/audio/music/interior.ogg', vol: MUSIC_VOLUME }
}
export type AmbName = 'corridor' | 'throne' | 'none'

/** Segundos de fundido al cambiar de cama (no hay API de fade: se rampa el volumen). */
const AMB_FADE = 0.8

type Bed = { key: keyof typeof LOOPS; e: Entity; vol: number; target: number; on: boolean }

const NAMES = Object.keys(FX) as SfxName[]
const POOL = 8               // voces simultáneas para los one-shot
const WARMUP_PER_FRAME = 1   // clips que se precargan por frame al arrancar

const pool: Entity[] = []
let chargeSrc: Entity | null = null
let chargePlaying = false
const beds: Bed[] = []
let amb: AmbName = 'none'
let next = 0
let clock = 0
let warmed = 0
const lastPlay: Record<string, number> = {}

export function setupSfx() {
  for (let i = 0; i < POOL; i++) pool.push(makeSource())
  chargeSrc = makeSource()
  for (const key of Object.keys(LOOPS) as (keyof typeof LOOPS)[]) {
    const e = makeSource()
    AudioSource.getMutable(e).loop = true
    AudioSource.getMutable(e).volume = 0
    beds.push({ key, e, vol: 0, target: 0, on: false })
  }
  engine.addSystem(sfxSystem)
}

function makeSource(): Entity {
  const e = engine.addEntity()
  Transform.create(e, { position: Vector3.create(32, 1, LANE_Z) })
  AudioSource.create(e, {
    audioClipUrl: DIR + NAMES[0] + '.mp3',
    playing: false,
    global: true,
    volume: 1
  })
  return e
}

/**
 * Reloj propio + precalentamiento: el Explorer carga el mp3 la primera vez que
 * se pide, así que los clips se tocan una vez a volumen 0 mientras aún está la
 * cinemática (o la pantalla de carga). Si no, el primer puñetazo sale mudo.
 */
function sfxSystem(dt: number) {
  clock += dt

  // la cama del pasillo entra cuando acaba la cinemática y empieza a jugarse
  if (amb === 'none' && gs.phase === 'playing') sfxAmbience('corridor')

  // fundido de las camas: solo se escribe el componente mientras cambia
  for (const bed of beds) {
    if (bed.vol === bed.target) continue
    const step = (LOOPS[bed.key].vol / AMB_FADE) * dt
    bed.vol = bed.vol < bed.target
      ? Math.min(bed.target, bed.vol + step)
      : Math.max(bed.target, bed.vol - step)
    AudioSource.getMutable(bed.e).volume = bed.vol
    if (bed.vol === 0 && bed.on) {
      bed.on = false
      AudioSource.stopSound(bed.e)
    }
  }
  if (warmed < NAMES.length) {
    for (let i = 0; i < WARMUP_PER_FRAME && warmed < NAMES.length; i++, warmed++) {
      const e = pool[warmed % POOL]
      AudioSource.getMutable(e).volume = 0
      AudioSource.playSound(e, DIR + NAMES[warmed] + '.mp3')
    }
  }
}

/** Dispara un efecto. `scale` ajusta el volumen de esa vez (0-1). */
export function sfx(name: SfxName, scale = 1) {
  if (gs.phase === 'intro' || pool.length === 0) return
  const spec = FX[name]
  const last = lastPlay[name]
  if (last !== undefined && clock - last < spec.gap) return
  lastPlay[name] = clock

  const e = pool[next]
  next = (next + 1) % POOL
  const a = AudioSource.getMutable(e)
  a.volume = spec.vol * scale
  a.pitch = spec.spread > 0 ? 1 + (Math.random() * 2 - 1) * spec.spread : 1
  AudioSource.playSound(e, DIR + name + '.mp3')
}

/** Cruza ambiente y música en 0,8 s. 'none' funde ambos a silencio. */
export function sfxAmbience(which: AmbName) {
  amb = which
  // La grieta comparte ambiente con el trono, pero cambia de tema.
  let music: keyof typeof LOOPS | undefined
  if (which !== 'none') {
    if (gs.stage === 'castle') music = 'castle'
    if (gs.stage === 'rift') music = 'otherside'
    if (gs.stage === 'interior') music = 'interior'
  }
  for (const bed of beds) {
    bed.target = bed.key === which || bed.key === music ? LOOPS[bed.key].vol : 0
    if (bed.target > 0 && !bed.on) {
      bed.on = true
      const a = AudioSource.getMutable(bed.e)
      a.volume = bed.vol
      a.pitch = 1
      a.loop = true
      AudioSource.playSound(bed.e, LOOPS[bed.key].file)
    }
  }
}

/** Zumbido de carga del guantelete: suena en su propia fuente para poder cortarlo. */
export function sfxCharge(on: boolean) {
  if (!chargeSrc || on === chargePlaying) return
  chargePlaying = on
  if (on) {
    const a = AudioSource.getMutable(chargeSrc)
    a.volume = FX.charge.vol
    a.pitch = 1
    AudioSource.playSound(chargeSrc, DIR + 'charge.mp3')
  } else {
    AudioSource.stopSound(chargeSrc)
  }
}

onReset(() => {
  sfxCharge(false)
  sfxAmbience('none')
  for (const bed of beds) {
    if ((bed.key === 'castle' || bed.key === 'otherside' || bed.key === 'interior') && bed.on) {
      bed.vol = 0
      bed.on = false
      AudioSource.getMutable(bed.e).volume = 0
      AudioSource.stopSound(bed.e)
    }
  }
  for (const k of NAMES) delete lastPlay[k]
})
