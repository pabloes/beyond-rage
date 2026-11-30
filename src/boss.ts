import {
  engine, Entity, Transform, GltfContainer, Animator, MeshRenderer, Material,
  Tween, EasingFunction, VirtualCamera, MainCamera, ColliderLayer, MaterialTransparencyMode
} from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { gs, onReset } from './gameState'
import { BEAM_TICK, BOSS, LANE_Z, PARRY, PLAYER } from './config'
import { parryCue, parryDamage, reflectBeam, tryParry } from './parry'
import { hero, haltHero, setHeroBounds } from './hero'
import { damagePlayer } from './player'
import { registerHit } from './runStats'
import { projectiles, removeProjectile, spawnPop } from './projectiles'
import { activateGameCamera } from './camera'
import { closeDoor } from './waves'
import { sfx, sfxAmbience } from './sfx'
import { clearImpacts, spawnImpact, WaveCrest } from './shockwaveFx'
import { BeamChargeRing, dressBeam, removeBeamFx } from './beamFx'
import { cancelSwallow, closeRiftPortal, isSwallowing, openRiftPortal, riftPortalX, swallowAt } from './riftFx'

export { BeamChargeRing }

/**
 * WOLX — jefe de la sala del trono.
 *
 * Intro: al entrar en la sala el héroe se congela, la cámara corta a un plano
 * de Wolx y este hace angry_03; al acabar empieza la pelea.
 *
 * Ataques (patrón con pesos según distancia y fase):
 *  - combo     : puñetazos de cerca (box_01/02/03), ventana de golpe a mitad de clip.
 *  - embestida : rugido corto y carrera de pared a pared. Solo se esquiva con
 *                DOBLE salto. Si choca contra la pared queda aturdido y recibe
 *                daño doble.
 *  - salto     : salta sobre la posición del héroe; al caer lanza dos ondas por
 *                el suelo que hay que saltar.
 *  - rayo      : horizontal, se esquiva agachándose.
 * Fase 2 al 50 %: rugido, más rápido y combos encadenados.
 * Derrota: encaja un golpe en la cabeza y otro en el estómago sin caer al suelo,
 * funde a la caminata, se abre una grieta y Wolx escapa por ella.
 */

export const WOLX_CLIP = {
  idle: 'idle.001', walk: 'walk.001', run: 'run.001',
  angry1: 'angry_01.001', angry2: 'angry_02.001', angry3: 'angry_03.001',
  box1: 'box_01.001', box2: 'box_02.001', box3: 'box_03.001',
  hitBody: 'hit_to_body_01.001', hitHead: 'hit_to_head.001', hitStomach: 'hit_to_stomach.001',
  fall: 'fall.001', leap: 'basketball_shot.001'
} as const
const CLIP = WOLX_CLIP
const CLIP_LEN: Record<string, number> = {
  [CLIP.angry1]: 3.54, [CLIP.angry3]: 3.62,
  [CLIP.box1]: 2.25, [CLIP.box2]: 2.83, [CLIP.box3]: 2.58,
  [CLIP.hitBody]: 1.33, [CLIP.hitHead]: 1.88, [CLIP.hitStomach]: 1.58, [CLIP.fall]: 3.04
}
const LOOPING = new Set<string>([CLIP.idle, CLIP.walk, CLIP.run])
// angry_02 es un ciclo de pasos sin root motion: animado con Wolx quieto se le ve andar en el sitio.
// Los rugidos parados usan angry_01 / angry_03, ajustando la velocidad a estas duraciones.
const CHARGE_WIND_TIME = 1.1
const SHORT_RAGE_TIME = 2.2
// La velocidad de cabeza debe diferir de la del tambaleo (1.6): si la derrota llega en pleno
// tambaleo, un Animator idéntico no se reenvía y el clip no vuelve a empezar.
const DEFEAT_HEAD_SPEED = 1.1
const DEFEAT_STOMACH_SPEED = 0.75
const DEFEAT_STOMACH_TIME = CLIP_LEN[CLIP.hitStomach] / DEFEAT_STOMACH_SPEED
const DEFEAT_TIME = CLIP_LEN[CLIP.hitHead] / DEFEAT_HEAD_SPEED + DEFEAT_STOMACH_TIME
const DEFEAT_BLEND = 0.35   // s finales: fundido de la guardia (manos arriba) a la caminata
/** hit_to_head ajustado a lo que Wolx tarda en recuperarse de un parry. */
export const PARRY_REEL_SPEED = CLIP_LEN[CLIP.hitHead] / PARRY.stagger

type State =
  | 'dormant' | 'intro' | 'idle' | 'walk' | 'combo'
  | 'chargeWind' | 'charge' | 'stunned'
  | 'leapWind' | 'leap' | 'beamWind' | 'beam'
  | 'stagger' | 'rage' | 'phase2' | 'defeat' | 'escape' | 'riftOpen' | 'gone'
/** Enfado/fase 2/derrota que llegan en pleno salto o embestida: se aplican al tocar suelo/pared. */
type Pending = '' | 'rage' | 'phase2' | 'defeat'

const b = {
  e: 0 as Entity,
  spawnX: 88,
  x: 88,
  y: 0,
  face: -1,            // -1 mira a -X (hacia la entrada)
  state: 'dormant' as State,
  t: 0,                // tiempo restante del estado
  dur: 0,              // duración total del estado (para ventanas de golpe)
  phase: 1,
  rageStop: 0,
  rageClip: CLIP.angry1 as string,
  rageBeamDone: false,
  hitDone: false,      // el golpe de este ataque ya conectó
  chain: 0,            // combos encadenados que quedan
  dir: 0,              // dirección de embestida
  leapFrom: 0, leapTo: 0,
  leapH: BOSS.leapHeight,
  poise: 0,
  clip: '',
  yaw: BOSS.yawPlusX + 180, // yaw mostrado; gira hacia yawFor(face) a TURN_DEG_S
  pending: '' as Pending
}

const FACE_DEADZONE = 0.7   // m que el héroe debe pasar por detrás para que Wolx se dé la vuelta
const TURN_DEG_S = 600      // 180° en 0,3 s
const LEAP_MAX = 9          // m de salto como máximo (antes podía cruzar toda la sala)
const LEAP_SPEED = 8        // m/s horizontales; el tiempo de salto escala con la distancia
const clampX = (x: number) => Math.max(BOSS.arenaMin, Math.min(BOSS.arenaMax, x))
const yawFor = (face: number) => (face > 0 ? BOSS.yawPlusX : BOSS.yawPlusX + 180)
const turned = () => Math.abs(b.yaw - yawFor(b.face)) < 1

// ── efectos ──
let bossCam: Entity
let beamE: Entity | null = null
let beamCharge: BeamChargeRing | undefined
let wolxHidden = false
const ESCAPE_WALK = 2.2     // m/s hasta quedar sobre la grieta
/** Ground waves from a Wolx landing; dodged by jumping. floorY is the stage floor height. */
export class ShockWaves {
  private readonly list: { fx: WaveCrest; x: number; vx: number; life: number; hit: boolean }[] = []
  constructor(private readonly floorY = 0) {}

  spawn(x: number, vx: number) {
    this.list.push({ fx: new WaveCrest(x, this.floorY, Math.sign(vx)), x, vx, life: 1.3, hit: false })
  }

  /** Landing ring/cracks at x; size scales with Wolx (1 = duel size). */
  impact(x: number, size = 1) {
    spawnImpact(x, this.floorY, size)
  }

  update(dt: number, min: number, max: number) {
    for (let i = this.list.length - 1; i >= 0; i--) {
      const w = this.list[i]
      w.life -= dt
      w.x += w.vx * dt
      w.fx.update(w.x, dt, w.life)
      if (!w.hit && gs.phase === 'playing' && Math.abs(hero.x - w.x) < 0.6 && hero.y < 0.6) {
        w.hit = true
        damagePlayer(BOSS.damage)
      }
      if (w.life <= 0 || w.x < min - 1 || w.x > max + 1) {
        w.fx.remove()
        this.list.splice(i, 1)
      }
    }
  }

  clear() {
    for (const w of this.list) w.fx.remove()
    this.list.length = 0
    clearImpacts()
  }
}
const waves = new ShockWaves()
let stepT = 0               // cuenta atrás hasta la siguiente pisada
let crossRift: () => void

export function setupBoss(onRift: () => void) {
  crossRift = onRift
  const spawn = engine.getEntityOrNullByName('Wolx Spawn')
  if (spawn) b.spawnX = Transform.get(spawn).position.x
  b.e = createWolx(Vector3.create(b.spawnX, 0, LANE_Z), BOSS.scale)
  b.clip = CLIP.idle

  // plano cercano para la intro
  bossCam = engine.addEntity()
  Transform.create(bossCam, { position: Vector3.create(b.spawnX - 3.5, 2.6, LANE_Z - 6.5) })
  VirtualCamera.create(bossCam, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0.9) },
    fov: 45
  })
  resetBoss()
}

export function createWolx(position: Vector3, scale: number) {
  const entity = engine.addEntity()
  Transform.create(entity, { position, scale: Vector3.create(scale, scale, scale), rotation: faceRot(-1) })
  GltfContainer.create(entity, {
    src: 'assets/Models/wolx.glb',
    visibleMeshesCollisionMask: ColliderLayer.CL_NONE,
    invisibleMeshesCollisionMask: ColliderLayer.CL_NONE
  })
  Animator.create(entity, {
    states: Object.values(CLIP).map((clip) => ({
      clip, playing: clip === CLIP.idle, loop: LOOPING.has(clip), speed: 1, weight: 1, shouldReset: true
    }))
  })
  return entity
}

export function faceRot(face: number) {
  return Quaternion.fromEulerDegrees(0, face > 0 ? BOSS.yawPlusX : BOSS.yawPlusX + 180, 0)
}

function play(clip: string, speed = 1) {
  b.clip = clip
  playWolx(b.e, clip, speed)
}

export function playWolx(entity: Entity, clip: string, speed = 1) {
  const a = Animator.getMutable(entity)
  for (const s of a.states) {
    if (s.clip === clip) {
      s.playing = true
      s.speed = speed
      s.shouldReset = true
      s.loop = LOOPING.has(clip)
      s.weight = 1
    } else s.playing = false
  }
}

/** Weight cross-fade into a looping clip; k goes 0..1 and must reach 1. */
function crossfade(from: string, to: string, k: number, speed: number) {
  // Reset only on the first step, otherwise `to` rewinds on every update.
  const starting = b.clip !== to
  b.clip = to
  for (const s of Animator.getMutable(b.e).states) {
    if (s.clip === from) {
      // Looping keeps `from` alive if the scene tick lags; hit clips start and end in the same pose.
      s.playing = s.loop = k < 1
      s.shouldReset = k >= 1
      s.weight = k < 1 ? 1 - k : 1
    } else if (s.clip === to) {
      s.playing = s.loop = true
      s.shouldReset = starting
      s.speed = speed
      s.weight = k
    }
  }
}

function enter(state: State, dur: number) {
  b.state = state
  b.t = dur
  b.dur = dur
  b.hitDone = false
  stepT = 0
}

const spd = () => (b.phase === 2 ? BOSS.phase2Speed : 1)

/** Cambia el lado lógico; la rotación visible la suaviza bossSystem. deadzone=0 al decidir un ataque. */
function faceHero(deadzone = FACE_DEADZONE) {
  if ((hero.x - b.x) * b.face < -deadzone) b.face = -b.face
}

function snapFace(face: number) {
  b.face = face
  b.yaw = yawFor(face)
  Transform.getMutable(b.e).rotation = faceRot(face)
}

// ── selección de ataque ──
function chooseAttack() {
  faceHero(0)
  const d = Math.abs(hero.x - b.x)
  const r = Math.random()
  if (d < BOSS.meleeRange) return startCombo()
  if (d > 3.5 && r < (b.phase === 2 ? 0.3 : 0.2) && startBeam()) return
  if (d > 7) return r < 0.55 ? startCharge() : startLeap()
  if (r < 0.45) return startWalk()
  if (r < 0.75) return startLeap()
  return startCharge()
}

// Sin clip aquí: walk solo se reproduce en los ticks en que Wolx avanza (ver bossSystem).
function startWalk() {
  enter('walk', 1.8)
}

function startCombo() {
  faceHero(0)
  const clip = [CLIP.box1, CLIP.box2, CLIP.box3][Math.floor(Math.random() * 3)]
  const s = 1.25 * spd()
  sfx('boss_swing')
  play(clip, s)
  enter('combo', CLIP_LEN[clip] / s)
  if (b.chain === 0 && b.phase === 2 && Math.random() < 0.5) b.chain = 1
}

function startCharge() {
  faceHero(0)
  b.dir = b.face
  sfx('boss_grunt')
  play(CLIP.angry3, 2) // el pisotón cae justo antes de arrancar la carrera
  enter('chargeWind', CHARGE_WIND_TIME)
}

function startLeap() {
  faceHero(0)
  sfx('boss_leap')
  play(CLIP.leap, 1.6)
  enter('leapWind', 0.55)
}

function startBeam(force = false) {
  const origin = beamOrigin()
  if (!force && Math.abs(hero.x - origin.x) > BOSS.beamLen) return false
  sfx('boss_beam_wind')
  play(CLIP.angry1, 1.4)
  enter('beamWind', 0.95)
  beamCharge = new BeamChargeRing(origin, BOSS.scale * 0.55, Color3.create(1, 0.15, 0.3))
  return true
}

function beamOrigin() {
  const x = Math.max(BOSS.arenaMin, Math.min(BOSS.arenaMax, b.x + b.face * 0.45))
  return Vector3.create(x, BOSS.beamY, LANE_Z)
}

function backToIdle(wait?: number) {
  play(CLIP.idle)
  enter('idle', wait ?? BOSS.idleTime / spd())
}

// ── daño recibido ──
function hurtBoss(amount: number, at: Vector3) {
  if (b.pending === 'defeat') return
  if (b.state === 'beamWind' || b.state === 'beam' || b.state === 'rage' || b.state === 'phase2' ||
      b.state === 'defeat' || b.state === 'escape' || b.state === 'gone') return
  const mult = b.state === 'stunned' ? 2 : 1
  gs.bossHp = Math.max(0, gs.bossHp - amount * mult)
  sfx(mult > 1 ? 'boss_crit' : 'boss_hit')
  spawnPop(at.x, at.y, mult > 1 ? Color3.create(1, 0.9, 0.3) : Color3.create(1, 1, 1), mult > 1 ? 1 : 0.6)
  if (gs.bossHp <= 0) return interrupt('defeat')
  const previousRageStop = b.rageStop
  while (b.rageStop < BOSS.rageStops.length && gs.bossHp <= gs.bossMaxHp * BOSS.rageStops[b.rageStop]) {
    b.rageStop++
  }
  if (b.phase === 1 && gs.bossHp <= gs.bossMaxHp * 0.5) return interrupt('phase2')
  if (b.rageStop > previousRageStop) return interrupt('rage')
  // aguante: solo se tambalea cada cierto número de golpes y si no está atacando
  b.poise += amount
  if (b.poise >= BOSS.poise * b.phase && (b.state === 'idle' || b.state === 'walk')) {
    b.poise = 0
    const clip = Math.random() < 0.5 ? CLIP.hitBody : CLIP.hitHead
    sfx('boss_grunt')
    play(clip, 1.6)
    enter('stagger', CLIP_LEN[clip] / 1.6)
  }
}

const PENDING_RANK: Record<Pending, number> = { '': 0, rage: 1, phase2: 2, defeat: 3 }

/** En el aire o embistiendo no se corta el movimiento: se guarda y lo aplica resolvePending. */
function interrupt(kind: Exclude<Pending, ''>) {
  if (b.state === 'leap' || b.state === 'charge') {
    if (PENDING_RANK[kind] > PENDING_RANK[b.pending]) b.pending = kind
    if (kind === 'defeat') b.hitDone = true // a 0 de vida ya no hace daño
    return
  }
  applyInterrupt(kind)
}

/** Sin la guarda de 'leap'/'charge': resolvePending se llama aún en ese estado al tocar suelo/pared. */
function applyInterrupt(kind: Exclude<Pending, ''>) {
  b.pending = ''
  if (kind === 'defeat') startDefeat()
  else if (kind === 'phase2') startPhase2()
  else startRage()
}

function resolvePending() {
  const kind = b.pending
  if (kind === '') return false
  applyInterrupt(kind)
  return true
}

function startRage() {
  b.chain = 0
  clearFx()
  faceHero(0)
  sfx('boss_rage')
  const clip = b.rageClip
  b.rageClip = clip === CLIP.angry1 ? CLIP.angry3 : CLIP.angry1
  const time = clip === CLIP.angry1 ? CLIP_LEN[clip] : SHORT_RAGE_TIME
  play(clip, CLIP_LEN[clip] / time)
  enter('rage', time)
}

function startPhase2() {
  b.phase = 2
  b.poise = 0
  b.chain = 0
  clearFx()
  faceHero(0)
  sfx('boss_rage')
  play(CLIP.angry3, 1.2)
  enter('phase2', CLIP_LEN[CLIP.angry3] / 1.2)
  gs.enragedBannerT = 2.2
}

function startDefeat() {
  clearFx()
  gs.phase = 'cutscene'
  haltHero()
  sfx('boss_defeat')
  play(CLIP.hitHead, DEFEAT_HEAD_SPEED)
  enter('defeat', DEFEAT_TIME)
}

// ── intro ──
function startIntro() {
  gs.phase = 'cutscene'
  haltHero()
  setHeroBounds(BOSS.arenaMin, BOSS.arenaMax)
  closeDoor()
  snapFace(-1)
  const camT = Transform.getMutable(bossCam)
  camT.position = Vector3.create(b.x - 3.2, 2.5, LANE_Z - 6.2)
  camT.rotation = Quaternion.fromLookAt(camT.position, Vector3.create(b.x, 2.0, LANE_Z))
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: bossCam })
  sfxAmbience('throne')
  sfx('boss_roar')
  play(CLIP.angry3)
  enter('intro', CLIP_LEN[CLIP.angry3] + 0.3)
}

function endIntro() {
  activateGameCamera()
  gs.phase = 'playing'
  gs.bossActive = true
  backToIdle(0.6)
}

// ── efectos: onda, rayo, grieta ──
function makeBeam() {
  const origin = beamOrigin()
  const wall = b.face > 0 ? BOSS.arenaMax : BOSS.arenaMin
  beamE = createBeam(origin, b.face, wall)
  beamDamage.reset()
}

function parryBeam() {
  if (beamE) { removeBeamFx(beamE); beamE = null }
  const mouth = beamOrigin()
  b.chain = 0
  play(CLIP.hitHead, PARRY_REEL_SPEED)
  enter('stagger', PARRY.stagger)
  // Puede encadenar enfado, fase 2 o derrota: la cámara lenta va después, sobre el clip que quede.
  hurtBoss(parryDamage(), mouth)
  b.poise = 0
  reflectBeam(b.e, hero.x, hero.y, mouth, BOSS.beamHeight * 0.6)
}

/**
 * Wolx beam contact damage: one hit on contact, then one every BEAM_TICK while the contact lasts.
 * Only the first contact of a beam can be parried.
 */
export class BeamDamage {
  private wait = 0
  private connected = false

  /** Call when a new beam fires. */
  reset() {
    this.wait = 0
    this.connected = false
  }

  /** True when the contact was parried: no damage, and the caller must reflect the beam. */
  update(dt: number, touching: boolean, damage: number) {
    if (!this.connected) parryCue()
    if (!touching) {
      this.wait = 0
      return false
    }
    if (!this.connected) {
      this.connected = true
      if (tryParry()) return true
    }
    if (this.wait <= 0) {
      this.wait = Math.max(0, this.wait + BEAM_TICK)
      // The usual post-hit invulnerability would swallow the next ticks, so a beam hit grants none.
      // Invulnerability already running (another hit) and the one after losing a life still apply.
      const cooldown = PLAYER.hurtCooldown
      PLAYER.hurtCooldown = 0
      damagePlayer(damage)
      PLAYER.hurtCooldown = cooldown
    }
    this.wait -= dt
    return false
  }
}
const beamDamage = new BeamDamage()

/** Horizontal beam from origin toward the wall, at most BOSS.beamLen long. */
export function createBeam(origin: Vector3, face: number, wall: number) {
  const length = Math.min(BOSS.beamLen, Math.abs(wall - origin.x))
  const e = engine.addEntity()
  Transform.create(e, {
    position: Vector3.create(origin.x + face * length / 2, origin.y, LANE_Z),
    scale: Vector3.create(length, BOSS.beamHeight, BOSS.beamThickness)
  })
  dressBeam(e, Color3.create(1, 0.15, 0.3), face, [length, BOSS.beamHeight, BOSS.beamThickness], 1.5)
  return e
}

/** Crouching passes under the beam; jumping over its top also dodges it. */
export function beamHitsHero(beam: Entity, floorY = 0) {
  const t = Transform.get(beam)
  const y = t.position.y - floorY
  const top = hero.y + (gs.crouching ? 0.9 : 1.7)
  const halfHeight = t.scale.y / 2
  return t.scale.x > 0 && Math.abs(hero.x - t.position.x) <= t.scale.x / 2 &&
    hero.y < y + halfHeight && top > y - halfHeight
}

/** Leap toward the hero, landing on the side Wolx came from, capped at LEAP_MAX and kept inside [min, max]. */
export function planLeap(fromX: number, heroX: number, min: number, max: number) {
  const side = fromX >= heroX ? 1 : -1
  const to = Math.max(min + 0.5, Math.min(max - 0.5, heroX + side * 1.6))
  const leapTo = fromX + Math.max(-LEAP_MAX, Math.min(LEAP_MAX, to - fromX))
  const time = Math.max(0.7 * BOSS.leapTime, Math.min(1.25 * BOSS.leapTime, Math.abs(leapTo - fromX) / LEAP_SPEED))
  return { to: leapTo, time, height: BOSS.leapHeight * Math.min(1, time / BOSS.leapTime) }
}

function clearFx() {
  if (beamE) { removeBeamFx(beamE); beamE = null }
  beamCharge?.remove()
  beamCharge = undefined
  waves.clear()
  cancelSwallow()
}

function hideWolx() {
  if (wolxHidden) return
  wolxHidden = true
  Transform.getMutable(b.e).scale = Vector3.Zero()
}

function openRift() {
  sfx('rift')
  openRiftPortal(Math.min(BOSS.arenaMax - 1, b.x + 2.4))
}

// ── sistema ──
export function bossSystem(dt: number) {
  if (!b.e) return
  if (beamCharge && (gs.stage !== 'castle' || gs.phase === 'dead' || gs.lives < beamCharge.lives)) {
    beamCharge.remove()
    beamCharge = undefined
  }
  if (gs.stage !== 'castle' || gs.phase === 'dead') return

  // ondas expansivas
  waves.update(dt, BOSS.arenaMin, BOSS.arenaMax)

  // proyectiles del jugador → Wolx
  if (gs.bossActive && gs.phase === 'playing') {
    for (let j = projectiles.length - 1; j >= 0; j--) {
      const p = projectiles[j]
      if (p.owner !== 'player' || p.hitIds.has(b.e as number)) continue
      const pt = Transform.get(p.entity).position
      if (Math.abs(pt.x - b.x) < 0.8 + p.radius && pt.y > b.y + 0.1 && pt.y < b.y + BOSS.height) {
        if (p.kind === 'pulse') removeProjectile(p)
        const hp = gs.bossHp
        hurtBoss(p.damage, pt)
        registerHit(p.hitIds, b.e as number, gs.bossHp < hp)
        if (gs.phase !== 'playing') break
      }
    }
  }

  // foco de cámara: punto medio para ver a los dos
  gs.camFocusX = gs.bossActive && gs.phase === 'playing' ? (hero.x + b.x) / 2 : null

  b.t -= dt
  switch (b.state) {
    case 'dormant':
      if (gs.phase === 'playing' && hero.x > BOSS.triggerX && hero.grounded) startIntro()
      break

    case 'intro':
      if (b.t <= 0) endIntro()
      break

    case 'idle':
      if (gs.phase !== 'playing') break
      faceHero()
      if (b.t <= 0) chooseAttack()
      break

    case 'walk': {
      faceHero()
      const d = hero.x - b.x
      if (Math.abs(d) < BOSS.meleeRange) { startCombo(); break }
      if (b.t <= 0) { backToIdle(0.2); break }
      // solo avanza hacia donde mira y con el giro terminado (sin pasos hacia atrás)
      if (!turned() || d * b.face <= 0) {
        if (b.clip !== CLIP.idle) play(CLIP.idle)
        break
      }
      const nx = clampX(b.x + b.face * BOSS.walkSpeed * spd() * dt)
      if (nx === b.x) { backToIdle(0.2); break } // contra la pared
      if (b.clip !== CLIP.walk) play(CLIP.walk, 1.1 * spd())
      b.x = nx
      stepT -= dt
      if (stepT <= 0) { sfx('boss_step'); stepT = 0.46 / spd() }
      break
    }

    case 'combo': {
      const k = 1 - b.t / b.dur
      if (!b.hitDone && k > 0.3 && k < 0.62) {
        const reachX = b.x + b.face * 1.3
        if (Math.abs(hero.x - reachX) < 1.2 && hero.y < 2.0) {
          b.hitDone = true
          damagePlayer(BOSS.damage)
        }
      }
      if (b.t <= 0) {
        if (b.chain > 0) { b.chain--; startCombo() } else backToIdle()
      }
      break
    }

    case 'chargeWind':
      if (b.t <= 0) {
        sfx('boss_dash')
        play(CLIP.run, 1.3)
        enter('charge', 6)
      }
      break

    case 'charge': {
      b.x += b.dir * BOSS.chargeSpeed * spd() * dt
      stepT -= dt
      if (stepT <= 0) { sfx('boss_step', 0.8); stepT = 0.2 }
      // contacto: hay que pasarle por encima con doble salto
      if (!b.hitDone && Math.abs(hero.x - b.x) < 0.9 && hero.y < BOSS.chargeHitTop) {
        b.hitDone = true
        damagePlayer(BOSS.damage)
      }
      const wall = b.dir > 0 ? BOSS.arenaMax : BOSS.arenaMin
      if ((b.dir > 0 && b.x >= wall) || (b.dir < 0 && b.x <= wall) || b.t <= 0) {
        b.x = clampX(b.x)
        sfx('boss_wall')
        spawnPop(b.x + b.dir * 0.8, 1.4, Color3.create(1, 0.7, 0.3), 1.6)
        if (resolvePending()) break
        play(CLIP.fall, 1.4)
        enter('stunned', BOSS.stunTime)
      }
      break
    }

    case 'stunned':
      if (b.t <= 0) backToIdle(0.4)
      break

    case 'leapWind':
      if (b.t <= 0) {
        b.leapFrom = b.x
        const leap = planLeap(b.x, hero.x, BOSS.arenaMin, BOSS.arenaMax)
        b.leapTo = leap.to
        b.leapH = leap.height
        enter('leap', leap.time)
      }
      break

    case 'leap': {
      const k = Math.min(1, 1 - b.t / b.dur)
      b.x = b.leapFrom + (b.leapTo - b.leapFrom) * k
      b.y = 4 * b.leapH * k * (1 - k)
      if (b.t <= 0) {
        b.y = 0
        sfx('boss_slam')
        spawnPop(b.x, 0.3, Color3.create(1, 0.3, 0.9), 2)
        waves.impact(b.x)
        if (resolvePending()) break
        if (Math.abs(hero.x - b.x) < 1.8 && hero.y < 1.5) damagePlayer(BOSS.damage)
        waves.spawn(b.x, BOSS.waveSpeed)
        waves.spawn(b.x, -BOSS.waveSpeed)
        play(CLIP.box3, 1.4)
        enter('stagger', 0.7)
      }
      break
    }

    case 'beamWind':
      if (b.t <= 0) {
        beamCharge?.remove()
        beamCharge = undefined
        sfx('boss_beam')
        makeBeam()
        enter('beam', BOSS.beamTime)
      } else {
        beamCharge?.update(1 - b.t / b.dur)
        parryCue()
      }
      break

    case 'beam': {
      if (beamDamage.update(dt, beamE !== null && beamHitsHero(beamE), BOSS.damage)) { parryBeam(); break }
      if (b.t <= 0) {
        if (beamE) { removeBeamFx(beamE); beamE = null }
        backToIdle()
      }
      break
    }

    case 'rage':
    case 'phase2':
      if (b.t <= 0) {
        if (b.rageBeamDone) {
          backToIdle(0.3)
        } else {
          b.rageBeamDone = true
          faceHero(0)
          startBeam(true)
        }
      }
      break

    case 'stagger':
      if (b.t <= 0) backToIdle(0.3)
      break

    case 'defeat':
      if (b.t > DEFEAT_BLEND) {
        if (b.clip === CLIP.hitHead && b.t <= DEFEAT_STOMACH_TIME) play(CLIP.hitStomach, DEFEAT_STOMACH_SPEED)
        break
      }
      crossfade(CLIP.hitStomach, CLIP.walk, Math.min(1, 1 - b.t / DEFEAT_BLEND), 0.9)
      if (b.t <= 0) {
        openRift()
        b.face = 1 // el giro lo suaviza el bloque de abajo
        enter('escape', 2.6)
      }
      break

    case 'escape': {
      // Camina hasta quedar sobre la grieta, se para y el destello lo absorbe (riftFx llama a hideWolx).
      if (!isSwallowing() && !wolxHidden) {
        const rx = riftPortalX() ?? b.x
        const step = ESCAPE_WALK * dt
        if (Math.abs(rx - b.x) <= step) {
          b.x = rx
          play(CLIP.idle)
          swallowAt(b.x, hideWolx)
        } else b.x += Math.sign(rx - b.x) * step
      }
      if (b.t <= 0) {
        hideWolx()
        b.state = 'riftOpen'
        gs.bossActive = false
        gs.phase = 'playing'
        gs.objective = 'Cross to the other side'
      }
      break
    }

    case 'riftOpen': {
      const rx = riftPortalX()
      if (rx !== null && Math.abs(hero.x - rx) < 0.85 && hero.y < 2.5) {
        closeRiftPortal()
        b.state = 'gone'
        crossRift()
      }
      break
    }
  }

  // aplicar posición
  if (b.state !== 'gone') {
    b.x = clampX(b.x)
    const t = Transform.getMutable(b.e)
    t.position.x = b.x
    t.position.y = b.y
    const target = yawFor(b.face)
    if (b.yaw !== target) {
      // gira entre yawPlusX y yawPlusX+180 sin envolver: pasa de frente a la cámara lateral
      const step = TURN_DEG_S * dt
      b.yaw = Math.abs(target - b.yaw) <= step ? target : b.yaw + Math.sign(target - b.yaw) * step
      t.rotation = Quaternion.fromEulerDegrees(0, b.yaw, 0)
    }
  }

  if (gs.subtitleT > 0) {
    gs.subtitleT -= dt
    if (gs.subtitleT <= 0) { gs.subtitle = ''; gs.subtitleSpeaker = '' }
  }
  if (gs.enragedBannerT > 0) gs.enragedBannerT -= dt
}

function resetBoss() {
  clearFx()
  closeRiftPortal()
  b.x = b.spawnX
  b.y = 0
  b.face = -1
  b.yaw = yawFor(-1)
  b.pending = ''
  b.phase = 1
  b.rageStop = 0
  b.rageClip = CLIP.angry1
  b.rageBeamDone = false
  b.poise = 0
  b.chain = 0
  b.state = 'dormant'
  wolxHidden = false
  gs.bossActive = false
  gs.bossMaxHp = BOSS.hp
  gs.bossHp = BOSS.hp
  gs.subtitle = ''
  gs.subtitleSpeaker = ''
  gs.subtitleT = 0
  gs.enragedBannerT = 0
  gs.camFocusX = null
  const t = Transform.getMutable(b.e)
  t.position = Vector3.create(b.x, 0, LANE_Z)
  t.scale = Vector3.create(BOSS.scale, BOSS.scale, BOSS.scale)
  t.rotation = faceRot(-1)
  play(CLIP.idle)
}

onReset(() => {
  if (b.e) resetBoss()
})
