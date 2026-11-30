import { AvatarShape, ColliderLayer, EasingFunction, engine, Entity, GltfContainer, MainCamera, MeshRenderer, Transform, Tween, TweenLoop, TweenSequence, VirtualCamera } from '@dcl/sdk/ecs'
import { Color3, Quaternion, Vector3 } from '@dcl/sdk/math'
import { createOrb, dressBeam, removeBeamFx, removeOrb, setOrbColor } from './beamFx'
import { BeamChargeRing, BeamDamage, createWolx, faceRot, planLeap, playWolx, ShockWaves, WOLX_CLIP } from './boss'
import { activateGameCamera, endPullOut, panPullOut, PULL_OUT_TIME, setWideCamera, shakeCamera, startPullOut } from './camera'
import { BOSS, DEV_START_STAGE, LANE_Z } from './config'
import { enemies, spawnEnemy } from './enemies'
import { applyStageEnvironment } from './environment'
import { gs, onReset, Speaker } from './gameState'
import { haltHero, hero, placeHero, setHeroBounds } from './hero'
import { lyricAt } from './endingLyrics'
import { playVideo } from './intro'
import { chosenLang, endSong, Lang, PRINCESS_LINES, setLang } from './lang'
import { damagePlayer, resetRun } from './player'
import { endPrincessCinematic, playPrincessCinematic } from './princessCinematic'
import { clearProjectiles, projectiles, removeProjectile, spawnPop } from './projectiles'
import { sfx, sfxAmbience } from './sfx'
import { setFxMaterial } from './fxSprite'

const FLOOR = 20
const WOLX_X = 61
const HEART_X = 78
const DUEL_SCALE = 4.1
const GIANT_SCALE = 13.6
const GIANT_MIN = 34
const GIANT_MAX = 74
// Hero distance from the giant's spawn x that keeps the avatar out of his body.
const GIANT_CLEARANCE = 6
const PRINCESS_Z = LANE_Z + 1.9
const GIANT_PRINCESS_X = 69
const HEART_PRINCESS_X = HEART_X - 1.9
const HEART_PRINCESS_Z = LANE_Z - 0.2
// Close-up during her heart line: the low centre keeps her face above the dialogue box (from 35 % down).
const CLOSE_UP = { height: 1.35, distance: 1.9, fov: 35, zoomTime: 2.4 }
// She arrives before the zoom ends.
const APPROACH_TIME = 1.4
const ENDING_FADE = 1.2
// Wolx over the first shot of both ending videos, while the princess walks up to the heart (≈5.5 s).
const HEART_OVERLAY = {
  src: 'assets/images/ending/wolx_heart.png', aspect: 971 / 1024,
  seconds: 5, fadeIn: 1.2, fadeOut: 1.2, height: [0.82, 1] as [number, number]
}
// Giant topple: Wolx turns to the camera and rolls about the lane axis, so he lies along X (head to -X).
const FALL_TIME = 2.4
const FALL_LIFT = 1.1
// wolx.glb mouth sits ~0.83 of its 1 m bind height; fallen at scale 13.6 that lies 11.3 m toward -X.
const MOUTH_X = WOLX_X - 11.3
const FALLEN_ROT = Quaternion.multiply(Quaternion.fromEulerDegrees(0, 0, 90), Quaternion.fromEulerDegrees(0, 180, 0))
const QUAKE_HEIGHT = 0.75
const QUAKE_DURATION = 0.2
const QUAKE_WARNING = 1.95
// Giant hops in place during the last part of the quake warning; landing is the shockwave.
const QUAKE_HOP_TIME = 0.9
const QUAKE_HOP_HEIGHT = 2.5
const LEAP_WIND = 0.55
const LEAP_RECOVER = 0.7
const DUEL_BEAM_WIND = 0.95
const GIANT_BEAM_DURATION = 2
const BEAM_WARNING_DURATION = 1.15
const GIANT_BEAM_SPEED = 3.8
const GIANT_BEAM_RADIUS = 0.85
const DUEL_BEAM_DURATION = 1.4
const DUEL_BEAM_SPEED = 3
const DUEL_BEAM_RADIUS = 0.6
// Duel only: the impact point stays at least this far ahead of the mouth, so the beam never turns vertical.
const DUEL_BEAM_LEAD = 1.2
// Added to half the beam thickness: how far from the beam axis the hero's vertical body line still gets hit.
const HERO_HALF_WIDTH = 0.2
// Head centre above hero.y: where the tracking beam aims.
const HEAD_HEIGHT = 1.55
const CROUCH_HEAD_HEIGHT = 0.75
// wolx.glb walk is in place (no root motion), so the code moves the entity. One cycle covers
// WALK_STRIDE model units, which sets the playback speed that keeps the feet from sliding.
const WALK_LEN = 2.333
const WALK_STRIDE = 1.482
const WALK_SPEED = 3.1
// Hysteresis: start chasing beyond WALK_START, stop inside WALK_STOP.
const WALK_START = 3.6
const WALK_STOP = 2.6
// Hero must be this far behind Wolx before he turns; turns go through the camera-facing yaw.
const TURN_DEADZONE = 0.6
const TURN_RATE = 540
const DUEL_MIN = 24
const DUEL_MAX = 73

const RED = Color3.create(0.94, 0.009, 0.045)
const AMBER = Color3.create(1, 0.57, 0.16)
const BEAM_PINK = Color3.create(1, 0.15, 0.3)
const WAVE_PINK = Color3.create(1, 0.3, 0.9)
/** Tracking mouth beam shared by the duel (scale 4.1) and the giant (13.6); sizes in metres. */
type TrackingBeam = {
  wind: number; duration: number; speed: number; radius: number; damage: number
  thickness: number; orb: number; impact: number; charge: Color3; fire: Color3; lead?: number
}
const DUEL_BEAM: TrackingBeam = {
  wind: DUEL_BEAM_WIND, duration: DUEL_BEAM_DURATION, speed: DUEL_BEAM_SPEED, radius: DUEL_BEAM_RADIUS,
  damage: BOSS.damage, thickness: 0.56, orb: 0.75, impact: 0.95, charge: BEAM_PINK, fire: BEAM_PINK, lead: DUEL_BEAM_LEAD
}
const GIANT_BEAM: TrackingBeam = {
  wind: BEAM_WARNING_DURATION, duration: GIANT_BEAM_DURATION, speed: GIANT_BEAM_SPEED, radius: GIANT_BEAM_RADIUS,
  damage: 1, thickness: 1.3, orb: 1.9, impact: 1.6, charge: AMBER, fire: RED
}
const scenery: Entity[] = []
let wolx: Entity | undefined
let princess: Entity | undefined
let beamGlow: Entity | undefined
let beamCharge: BeamChargeRing | undefined
const beamDamage = new BeamDamage()
let ray: Entity | undefined
let impact: Entity | undefined
const waves = new ShockWaves(FLOOR)
let heart: Entity | undefined
let mouthArrow: Entity | undefined
let gate: Entity | undefined
let checkpoint: 'rift' | 'giant' | 'interior' | undefined
let beat: 'approach' | 'duel' | 'growth' | 'giant' | 'fallen' | 'briefing' | 'inside' | 'heart' | 'dialogue' = 'approach'
let attack: 'rest' | 'warning' | 'strike' | 'recover' = 'rest'
let timer = 0
let phaseTime = 0
let leapFrom = 0
let leapTo = 0
let leapH = 0
let attackIndex = 0
let walking = false
let face = -1
let yaw = 0
/** Starting poses of the growth beat; heroTo is where the hero stands when the giant duel begins. */
let growth = { wolxX: 0, camOffset: 0, heroX: 0, heroY: 0, heroTo: 0 }
let hit = false
let targetX = 0
let targetY = 0
// Where the beam stops: the aim line (mouth → head) carried on to the floor; heights relative to FLOOR.
let endX = 0
let endY = 0
let wave = 0
let clock = 0
let dialogueLine = 0
let fallStart = Quaternion.Identity()
let landed = false

function at(x: number, y: number, z = LANE_Z) {
  return Vector3.create(x, FLOOR + y, z)
}

function model(name: string, x: number, y = 0, z = LANE_Z) {
  const e = engine.addEntity()
  scenery.push(e)
  Transform.create(e, { position: at(x, y, z) })
  GltfContainer.create(e, {
    src: `assets/Models/campaign/${name}.glb`,
    visibleMeshesCollisionMask: ColliderLayer.CL_NONE,
    invisibleMeshesCollisionMask: ColliderLayer.CL_NONE
  })
  return e
}

function spawnPrincess(x: number, z: number, yaw: number) {
  const entity = engine.addEntity()
  Transform.create(entity, { position: at(x, 0, z), rotation: Quaternion.fromEulerDegrees(0, yaw, 0) })
  AvatarShape.create(entity, {
    id: 'princess',
    name: '',
    bodyShape: 'urn:decentraland:off-chain:base-avatars:BaseFemale',
    emotes: [],
    wearables: [
      'urn:decentraland:matic:collections-v2:0x4c48769ee80fa263aacc05ea9f0f9cf52bf110fa:0',
      'urn:decentraland:off-chain:base-avatars:bun_shoes',
      'urn:decentraland:matic:collections-v2:0x451c3eee518bee14baf0df6bd06639959d5815a8:0',
      'urn:decentraland:off-chain:base-avatars:f_eyes_00',
      'urn:decentraland:off-chain:base-avatars:f_eyebrows_00',
      'urn:decentraland:off-chain:base-avatars:f_mouth_00',
      'urn:decentraland:matic:collections-v2:0x3a4707e9859cf93ac4017b371d3d8fbbf2cee591:2',
      'urn:decentraland:matic:collections-v2:0xcdfcffe8e83cce105b60c0b3077bf5422fae1bcd:14'
    ],
    skinColor: Color3.create(0.86, 0.66, 0.52),
    hairColor: Color3.create(0.12, 0.38, 0.90),
    eyeColor: Color3.create(0.28, 0.47, 0.40)
  })
  scenery.push(entity)
  return entity
}

function clearAttackFx() {
  beamCharge?.remove()
  beamCharge = undefined
  removeOrb(beamGlow)
  removeBeamFx(ray)
  removeBeamFx(impact)
  beamGlow = ray = impact = undefined
}

function clearScenery() {
  endPrincessCinematic()
  clearAttackFx()
  waves.clear()
  for (const e of scenery) engine.removeEntity(e)
  scenery.length = 0
  wolx = princess = heart = mouthArrow = gate = undefined
}

function say(line: string, duration: number, speaker: Speaker = '') {
  gs.subtitle = line
  gs.subtitleSpeaker = speaker
  gs.subtitleT = duration
}

function openStage(stage: 'rift' | 'interior', x: number, min: number, max: number, wide: boolean) {
  clearProjectiles()
  clearScenery()
  gs.stage = stage
  gs.floorY = FLOOR
  applyStageEnvironment(stage)
  gs.hp = gs.maxHp
  gs.hurtFlash = 0
  gs.bossActive = false
  gs.camFocusX = null
  gs.phase = 'playing'
  haltHero()
  setHeroBounds(min, max)
  placeHero(x, [])
  setWideCamera(wide)
  activateGameCamera()
  // GLB con coordenadas de escena absolutas (Z 15.5–29.5): sin desplazar a LANE_Z.
  model(stage === 'rift' ? 'dimension' : 'interior', 0, 0, 0)
}

export function enterRift(withCinematic = true) {
  checkpoint = 'rift'
  openStage('rift', 17, 14, 73, false)
  wolx = createWolx(at(WOLX_X, 0), DUEL_SCALE)
  scenery.push(wolx)
  princess = spawnPrincess(66, PRINCESS_Z, -90)
  beat = 'approach'
  gs.objective = ''
  say('THE OTHER SIDE', 2.4)
  sfxAmbience('throne')
  if (withCinematic) playPrincessCinematic(princess)
}

function startFight(giant: boolean) {
  if (wolx === undefined) return
  gs.phase = 'playing'
  gs.bossActive = true
  gs.bossMaxHp = gs.bossHp = giant ? 48 : 18
  gs.objective = ''
  beat = giant ? 'giant' : 'duel'
  attack = 'rest'
  attackIndex = 0
  walking = false
  face = -1
  yaw = faceYaw(face)
  Transform.getMutable(wolx).rotation = Quaternion.fromEulerDegrees(0, yaw, 0)
  timer = 1.7
  playWolx(wolx, WOLX_CLIP.idle)
}

function startGiant() {
  checkpoint = 'giant'
  sfx('boss_roar')
  sfxAmbience('throne')
  startFight(true)
}

/** Checkpoint retry: rebuilds the stage with the giant already grown. */
function retryGiant() {
  openStage('rift', 42, GIANT_MIN, GIANT_MAX, true)
  wolx = createWolx(at(WOLX_X, 0), GIANT_SCALE)
  scenery.push(wolx)
  princess = spawnPrincess(GIANT_PRINCESS_X, PRINCESS_Z, -90)
  gs.camFocusX = 54
  setWideCamera(true)
  startGiant()
}

function smooth(k: number) {
  const c = Math.max(0, Math.min(1, k))
  return c * c * (3 - 2 * c)
}

/** The defeated duel Wolx grows in place while the camera pulls out and the others make room. */
function startGrowth() {
  if (wolx === undefined) return
  walking = false
  const body = Transform.getMutable(wolx)
  body.position.y = FLOOR
  playWolx(wolx, WOLX_CLIP.angry3, 1.4)
  sfx('boss_rage')
  const side = hero.x > WOLX_X ? Math.max(hero.x, WOLX_X + GIANT_CLEARANCE) : Math.min(hero.x, WOLX_X - GIANT_CLEARANCE)
  growth = {
    wolxX: body.position.x,
    camOffset: body.position.x - startPullOut(),
    heroX: hero.x,
    heroY: hero.y,
    heroTo: Math.max(GIANT_MIN, Math.min(GIANT_MAX, side))
  }
  if (princess !== undefined) {
    Tween.createOrReplace(princess, {
      mode: Tween.Mode.Move({ start: Transform.get(princess).position, end: at(GIANT_PRINCESS_X, 0, PRINCESS_Z) }),
      duration: PULL_OUT_TIME * 1000,
      easingFunction: EasingFunction.EF_EASESINE
    })
  }
  beat = 'growth'
  timer = PULL_OUT_TIME
}

function grow(dt: number) {
  if (wolx === undefined) return
  const k = 1 - Math.max(0, timer) / PULL_OUT_TIME
  const ease = smooth(k)
  const size = DUEL_SCALE + (GIANT_SCALE - DUEL_SCALE) * ease
  const body = Transform.getMutable(wolx)
  body.scale = Vector3.create(size, size, size)
  const x = growth.wolxX + (WOLX_X - growth.wolxX) * ease
  body.position.x = x
  face = -1
  turnWolx(dt)
  // Centres Wolx early, then drifts to the giant duel framing (hero-Wolx midpoint) as the view widens.
  const endOffset = (WOLX_X - growth.heroTo) / 2
  panPullOut(x - growth.camOffset * (1 - smooth(k / 0.4)) - endOffset * ease)
  // haltHero() writes the Transform without a tween, so the avatar travels there instead of teleporting.
  if (growth.heroTo !== growth.heroX || growth.heroY > 0) {
    hero.x = growth.heroX + (growth.heroTo - growth.heroX) * ease
    hero.y = growth.heroY * (1 - smooth(k * 2))
    haltHero()
  }
  if (timer <= 0) finishGrowth()
}

/** Starts the giant duel on the same stage and actors, with no cut. */
function finishGrowth() {
  endPullOut()
  hero.vy = 0
  hero.grounded = true
  setHeroBounds(GIANT_MIN, GIANT_MAX)
  clearProjectiles()
  gs.hp = gs.maxHp
  gs.hurtFlash = 0
  gs.camFocusX = (hero.x + WOLX_X) / 2
  startGiant()
}

function faceYaw(f: number) {
  return BOSS.yawPlusX + (f > 0 ? 0 : 180)
}

function wolxX() {
  return wolx === undefined ? WOLX_X : Transform.get(wolx).position.x
}

function startWalk() {
  if (walking || wolx === undefined) return
  walking = true
  const stride = WALK_STRIDE * Transform.get(wolx).scale.x
  playWolx(wolx, WOLX_CLIP.walk, WALK_SPEED * WALK_LEN / stride)
}

function stopWalk() {
  if (!walking || wolx === undefined) return
  walking = false
  playWolx(wolx, WOLX_CLIP.idle)
}

function turnWolx(dt: number) {
  if (wolx === undefined) return
  const target = faceYaw(face)
  yaw += Math.max(-TURN_RATE * dt, Math.min(TURN_RATE * dt, target - yaw))
  Transform.getMutable(wolx).rotation = Quaternion.fromEulerDegrees(0, yaw, 0)
}

type AttackKind = 'leap' | 'beam' | 'giantBeam' | 'quake'

/** Duel alternates leap and beam; the giant alternates beam and an in-place hop (quake). */
function attackKind(giant: boolean): AttackKind {
  const even = attackIndex % 2 === 0
  return giant ? (even ? 'giantBeam' : 'quake') : (even ? 'leap' : 'beam')
}

function damageWolx(giant: boolean) {
  if (wolx === undefined) return
  const bodyX = wolxX()
  const kind = attackKind(giant)
  const beamActive = (kind === 'beam' || kind === 'giantBeam') && (attack === 'warning' || attack === 'strike')
  for (let i = projectiles.length - 1; i >= 0; i--) {
    const p = projectiles[i]
    if (p.owner !== 'player' || p.hitIds.has(wolx)) continue
    const pos = Transform.get(p.entity).position
    const y = pos.y - FLOOR
    // Giant: the whole body (~13 m tall) is hittable; legs (lower third) take double damage.
    if (Math.abs(pos.x - (giant ? WOLX_X - 0.6 : bodyX)) > p.radius + (giant ? 2.9 : 1.05)) continue
    if (y < 0.25 || y > (giant ? 12.5 : 3.9)) continue
    const legs = giant && y < 4.6
    p.hitIds.add(wolx)
    if (p.kind === 'pulse') removeProjectile(p)
    if (beamActive) continue
    gs.bossHp = Math.max(0, gs.bossHp - p.damage * (legs ? 2 : 1))
    spawnPop(pos.x, y, legs ? AMBER : RED, legs ? 0.9 : 0.65)
    sfx('boss_hit')
    if (gs.bossHp > 0) continue
    gs.bossActive = false
    gs.phase = 'cutscene'
    gs.objective = ''
    haltHero()
    clearAttackFx()
    waves.clear()
    clearProjectiles()
    if (giant) {
      say('', 0)
      playWolx(wolx, WOLX_CLIP.hitHead, 0.8)
      sfx('boss_defeat')
      beat = 'fallen'
      fallStart = Transform.get(wolx).rotation
      landed = false
      timer = FALL_TIME + 0.6
      gs.camFocusX = (WOLX_X + MOUTH_X) / 2
    } else {
      startGrowth()
    }
    break
  }
}

function fight(giant: boolean, dt: number) {
  if (wolx === undefined || gs.phase !== 'playing') return
  const body = Transform.getMutable(wolx)
  gs.camFocusX = (hero.x + wolxX()) / 2
  waves.update(dt, DUEL_MIN, DUEL_MAX)
  damageWolx(giant)
  if (gs.phase !== 'playing') return

  const kind = attackKind(giant)
  if (attack === 'rest') {
    const x = wolxX()
    const distance = hero.x - x
    if (distance * face < -TURN_DEADZONE) {
      stopWalk()
      face = -face
    }
    turnWolx(dt)
    if (timer <= 0) {
      stopWalk()
      startAttack(kind, body)
      return
    }
    if (!giant) {
      const turned = Math.abs(faceYaw(face) - yaw) < 1
      const blocked = face > 0 ? x >= DUEL_MAX - 1 : x <= DUEL_MIN + 1
      if (turned && !blocked && distance * face > (walking ? WALK_STOP : WALK_START)) {
        startWalk()
        // Only the edge ahead clamps the step: a leap can leave him past the other one.
        const next = x + face * WALK_SPEED * dt
        body.position.x = face > 0 ? Math.min(DUEL_MAX - 1, next) : Math.max(DUEL_MIN + 1, next)
      } else stopWalk()
    }
    return
  }
  if (attack === 'recover') {
    if (timer <= 0) endAttack(1.45)
    return
  }
  if (attack === 'warning') {
    if (timer > 0) {
      beamCharge?.update(1 - timer / phaseTime)
      if (kind === 'quake') hopWarning(body, dt)
      return
    }
    beamCharge?.remove()
    beamCharge = undefined
    attack = 'strike'
    hit = false
    strikeStart(kind, body)
  }
  if (attack !== 'strike') return
  switch (kind) {
    case 'leap': {
      const k = Math.min(1, 1 - timer / phaseTime)
      body.position.x = leapFrom + (leapTo - leapFrom) * k
      body.position.y = FLOOR + 4 * leapH * k * (1 - k)
      if (timer > 0) return
      land(body)
      return
    }
    case 'beam':
    case 'giantBeam':
      if (timer > 0 && ray !== undefined && beamGlow !== undefined) {
        const spec = kind === 'beam' ? DUEL_BEAM : GIANT_BEAM
        const maxStep = spec.speed * dt
        const mouth = Transform.get(beamGlow).position
        targetX = beamTarget(spec, mouth.x, approach(targetX, hero.x, maxStep))
        targetY = approach(targetY, headY(), maxStep)
        placeBeamEnd(mouth.x, mouth.y - FLOOR, kind === 'beam' ? DUEL_MIN : GIANT_MIN, kind === 'beam' ? DUEL_MAX : GIANT_MAX)
        const dx = endX - mouth.x
        const dy = FLOOR + endY - mouth.y
        const beam = Transform.getMutable(ray)
        beam.position = Vector3.create(mouth.x + dx / 2, mouth.y + dy / 2, LANE_Z)
        beam.rotation = Quaternion.fromEulerDegrees(0, 0, Math.atan2(dy, dx) * 180 / Math.PI)
        beam.scale.x = Math.hypot(dx, dy)
        // Lifted so the burst sits on the floor instead of half under it.
        if (impact !== undefined) Transform.getMutable(impact).position = at(endX, Math.max(endY, spec.impact * 0.45))
        const touching = Math.hypot(hero.x - endX, hero.y - endY) < spec.radius ||
          beamTouchesHero(spec, mouth.x, mouth.y - FLOOR)
        beamDamage.update(dt, touching, spec.damage)
      }
      break
    case 'quake':
      if (!hit && timer > 0 && hero.y < QUAKE_HEIGHT) {
        hit = true
        damagePlayer(1)
      }
      break
  }
  if (timer <= 0) endAttack(kind === 'quake' ? 2.3 : 1.45)
}

function startAttack(kind: AttackKind, body: ReturnType<typeof Transform.getMutable>) {
  if (wolx === undefined) return
  if (kind !== 'quake') {
    face = hero.x >= wolxX() ? 1 : -1
    yaw = faceYaw(face)
    body.rotation = faceRot(face)
  }
  attack = 'warning'
  if (kind === 'leap') {
    timer = LEAP_WIND
    sfx('boss_leap')
    playWolx(wolx, WOLX_CLIP.leap, 1.6)
  } else if (kind === 'beam' || kind === 'giantBeam') {
    const spec = kind === 'beam' ? DUEL_BEAM : GIANT_BEAM
    const mouthX = body.position.x + face * 0.175 * body.scale.x
    targetX = beamTarget(spec, mouthX, hero.x)
    targetY = headY()
    // Mouth offset in the first frame of angry2, held through charge and strike.
    beamGlow = createOrb(at(mouthX, 0.827 * body.scale.y), spec.orb, spec.charge)
    beamCharge = new BeamChargeRing(Transform.get(beamGlow).position, body.scale.y * 0.55, spec.charge)
    timer = spec.wind
    sfx('boss_beam_wind')
    // Speed 0 freezes angry2 on its first frame, where the mouth offset above holds.
    playWolx(wolx, WOLX_CLIP.angry2, 0)
  } else {
    timer = QUAKE_WARNING
    sfx('boss_beam_wind')
    // In-place angry1 so the giant does not lunge before the hop.
    playWolx(wolx, WOLX_CLIP.angry1, 1.6)
  }
  phaseTime = timer
}

/** Duel keeps the impact inside the arena and ahead of the mouth; the giant aims freely. */
function beamTarget(spec: TrackingBeam, mouthX: number, x: number) {
  if (spec.lead === undefined) return x
  const near = mouthX + face * spec.lead
  const lo = Math.max(DUEL_MIN, face > 0 ? near : DUEL_MIN)
  const hi = Math.min(DUEL_MAX, face > 0 ? DUEL_MAX : near)
  return Math.max(lo, Math.min(hi, x))
}

/**
 * Carries the mouth → head line on until it meets the floor, stopping at the arena edge when it is
 * nearly level (a jump can lift the head above the duel mouth), so the end never jumps.
 */
function placeBeamEnd(mouthX: number, mouthY: number, min: number, max: number) {
  const dx = targetX - mouthX
  const drop = mouthY - targetY
  let t = drop > 0 ? mouthY / drop : Infinity
  if (dx !== 0) t = Math.min(t, ((dx > 0 ? max : min) - mouthX) / dx)
  t = Number.isFinite(t) ? Math.max(1, t) : 1
  endX = mouthX + dx * t
  endY = mouthY - drop * t
}

function headY() {
  return hero.y + (gs.crouching ? CROUCH_HEAD_HEIGHT : HEAD_HEIGHT)
}

function approach(from: number, to: number, maxStep: number) {
  return from + Math.max(-maxStep, Math.min(maxStep, to - from))
}

/** Whether the mouth → tip segment touches the hero's body; lane plane, heights relative to FLOOR. */
function beamTouchesHero(spec: TrackingBeam, mouthX: number, mouthY: number) {
  const bottom = hero.y
  const top = bottom + (gs.crouching ? 0.9 : 1.7)
  const dx = endX - mouthX
  const dy = endY - mouthY
  const k = (hero.x - mouthX) / dx
  const crossY = mouthY + dy * k
  if (k >= 0 && k <= 1 && crossY >= bottom && crossY <= top) return true
  // Without a crossing, the shortest distance between both segments starts at one of their four ends.
  const toBody = (x: number, y: number) => Math.hypot(x - hero.x, y - Math.max(bottom, Math.min(top, y)))
  const toBeam = (y: number) => {
    const along = ((hero.x - mouthX) * dx + (y - mouthY) * dy) / (dx * dx + dy * dy)
    const s = Math.max(0, Math.min(1, along))
    return Math.hypot(mouthX + dx * s - hero.x, mouthY + dy * s - y)
  }
  return Math.min(toBody(mouthX, mouthY), toBody(endX, endY), toBeam(bottom), toBeam(top)) <
    spec.thickness / 2 + HERO_HALF_WIDTH
}

/** Impact burst without beamFx's floor splash, which would float where the beam stops at the arena edge. */
function createHeadFlash(position: Vector3, size: number, color: Color3) {
  const root = engine.addEntity()
  Transform.create(root, { position })
  const burst = engine.addEntity()
  Transform.create(burst, { parent: root, position: Vector3.create(0, 0, -0.1), scale: Vector3.create(size, size, 1) })
  MeshRenderer.setPlane(burst)
  setFxMaterial(burst, 'combat-burst', color, 0.95, 1.6)
  Tween.createOrReplace(burst, {
    mode: Tween.Mode.Scale({
      start: Vector3.create(size * 0.75, size * 0.75, 1), end: Vector3.create(size * 1.15, size * 1.15, 1)
    }),
    duration: 80,
    easingFunction: EasingFunction.EF_EASESINE
  })
  TweenSequence.createOrReplace(burst, { sequence: [], loop: TweenLoop.TL_YOYO })
  return root
}

/** Quake warning: the giant hops in place and lands exactly when the warning ends. */
function hopWarning(body: ReturnType<typeof Transform.getMutable>, dt: number) {
  if (wolx === undefined) return
  const crossed = (mark: number) => timer <= mark && timer + dt > mark
  if (crossed(QUAKE_HOP_TIME)) {
    sfx('boss_leap')
    playWolx(wolx, WOLX_CLIP.leap, 1.6)
  }
  const k = 1 - Math.min(timer, QUAKE_HOP_TIME) / QUAKE_HOP_TIME
  body.position.y = FLOOR + 4 * QUAKE_HOP_HEIGHT * k * (1 - k)
}

function strikeStart(kind: AttackKind, body: ReturnType<typeof Transform.getMutable>) {
  if (wolx === undefined) return
  if (kind === 'leap') {
    const leap = planLeap(body.position.x, hero.x, DUEL_MIN, DUEL_MAX)
    leapFrom = body.position.x
    leapTo = leap.to
    leapH = leap.height
    timer = leap.time
  } else if ((kind === 'beam' || kind === 'giantBeam') && beamGlow !== undefined) {
    const spec = kind === 'beam' ? DUEL_BEAM : GIANT_BEAM
    // Root keeps the old box transform (updated each frame toward the target); visuals are children.
    ray = engine.addEntity()
    Transform.create(ray, { position: at(targetX, targetY), scale: Vector3.create(1, spec.thickness, spec.thickness) })
    dressBeam(ray, spec.fire, 1)
    setOrbColor(beamGlow, spec.fire, 2.6)
    beamDamage.reset()
    impact = createHeadFlash(at(targetX, targetY), spec.impact, spec.fire)
    timer = spec.duration
    sfx('boss_beam')
  } else if (kind === 'quake') {
    body.position.y = FLOOR
    timer = QUAKE_DURATION
    playWolx(wolx, WOLX_CLIP.box3, 1.65)
    sfx('boss_slam')
    shakeCamera()
    spawnPop(WOLX_X - 3, 0.3, WAVE_PINK, 3)
    spawnPop(WOLX_X + 2, 0.3, WAVE_PINK, 3)
    waves.impact(body.position.x, body.scale.x / BOSS.scale)
  }
  phaseTime = timer
}

/** Duel leap landing: close-range hit plus two ground waves, then a short recovery. */
function land(body: ReturnType<typeof Transform.getMutable>) {
  if (wolx === undefined) return
  const x = body.position.x
  body.position.y = FLOOR
  sfx('boss_slam')
  spawnPop(x, 0.3, WAVE_PINK, 2)
  waves.impact(x, body.scale.x / BOSS.scale)
  if (Math.abs(hero.x - x) < 1.8 * body.scale.x / BOSS.scale && hero.y < 1.5) damagePlayer(BOSS.damage)
  waves.spawn(x, BOSS.waveSpeed)
  waves.spawn(x, -BOSS.waveSpeed)
  playWolx(wolx, WOLX_CLIP.box3, 1.4)
  attack = 'recover'
  timer = LEAP_RECOVER
}

function endAttack(rest: number) {
  if (wolx === undefined) return
  clearAttackFx()
  playWolx(wolx, WOLX_CLIP.idle)
  walking = false
  attack = 'rest'
  attackIndex++
  timer = rest
}

function enterInterior() {
  checkpoint = 'interior'
  openStage('interior', 16, 14, 35, false)
  princess = spawnPrincess(18, LANE_Z + 1.2, 90)
  beat = 'inside'
  wave = 0
  gs.kills = gs.totalSpawned = 0
  gs.objective = 'Follow the light deeper inside'
  sfxAmbience('corridor')
}

function openMouth() {
  if (wolx === undefined) return
  sfx('rift')
  // Keep the hero left of the mouth and off the body: entry needs a deliberate walk right (D).
  setHeroBounds(34, MOUTH_X + 0.5)
  placeHero(Math.min(hero.x, MOUTH_X - 4), [])
  gs.phase = 'playing'
  gs.camFocusX = null
  gs.objective = 'Enter through Wolx’s mouth'
  // El indicador de entrada flota sobre la boca.
  mouthArrow = engine.addEntity()
  scenery.push(mouthArrow)
  Transform.create(mouthArrow, { position: at(MOUTH_X, 3, LANE_Z - 0.4), scale: Vector3.create(0.95, 1.1, 1) })
  MeshRenderer.setPlane(mouthArrow)
  setFxMaterial(mouthArrow, 'mouth-marker', Color3.White(), 1, 0.85)
}

function closeInteriorGate(x: number) {
  gate = model('gate', x)
  gs.objective = 'Clear the passage'
  sfx('alert')
}

function interior() {
  if (wave === 0 && hero.x > 20) {
    spawnEnemy('bat', 27)
    spawnEnemy('viper', 32)
    closeInteriorGate(36)
    wave++
  } else if (wave === 1 && enemies.length === 0) {
    openInteriorGate(58)
  } else if (wave === 2 && hero.x > 42) {
    spawnEnemy('spitter', 54)
    spawnEnemy('bat', 48)
    spawnEnemy('viper', 57)
    closeInteriorGate(59)
    wave++
  } else if (wave === 3 && enemies.length === 0) {
    openInteriorGate(77)
    gs.objective = 'Strike the heart'
    heart = model('heart', HEART_X, 2)
    beat = 'heart'
  }
}

function openInteriorGate(max: number) {
  if (gate !== undefined) Transform.getMutable(gate).scale = Vector3.Zero()
  gate = undefined
  clearProjectiles()
  sfx('door')
  setHeroBounds(14, max)
  gs.objective = 'Follow the light deeper inside'
  wave++
}

const BRIEF_LINE_TIME = 3.5

function lang(): Lang {
  return chosenLang() ?? 'en'
}

function guardHeart() {
  if (heart === undefined) return
  const floating = 2 + 0.15 * Math.sin(clock * 2.2)
  const heartTransform = Transform.getMutable(heart)
  heartTransform.position.y = FLOOR + floating
  heartTransform.rotation = Quaternion.fromEulerDegrees(0, 10 * Math.sin(clock * 1.2), 0)
  for (const p of projectiles) {
    if (p.owner !== 'player') continue
    const pos = Transform.get(p.entity).position
    if (Math.abs(pos.x - HEART_X) > 0.95 + p.radius || Math.abs(pos.y - FLOOR - floating) > 0.9 + p.radius) continue
    clearProjectiles()
    haltHero()
    gs.phase = 'cutscene'
    gs.camFocusX = (hero.x + HEART_X) / 2
    gs.objective = ''
    beat = 'dialogue'
    timer = 3.6
    say(PRINCESS_LINES[lang()].heart, timer, 'princess')
    sfxAmbience('none')
    approachHeart()
    zoomToPrincess()
    break
  }
}

/** The princess runs next to the heart and stops in 3/4 view, between the hero and the camera. */
function approachHeart() {
  if (princess === undefined) return
  const transform = Transform.getMutable(princess)
  const yaw = hero.x < HEART_PRINCESS_X ? -145 : 145
  transform.rotation = Quaternion.fromEulerDegrees(0, yaw, 0)
  Tween.createOrReplace(princess, {
    mode: Tween.Mode.Move({ start: { ...transform.position }, end: at(HEART_PRINCESS_X, 0, HEART_PRINCESS_Z) }),
    duration: APPROACH_TIME * 1000,
    easingFunction: EasingFunction.EF_EASESINE
  })
}

function closeUpEye() {
  return at(HEART_PRINCESS_X, CLOSE_UP.height, HEART_PRINCESS_Z - CLOSE_UP.distance)
}

/** Blends from the game camera to the close-up, which stays active under the ending's fade-in. */
function zoomToPrincess() {
  const camera = engine.addEntity()
  scenery.push(camera)
  Transform.create(camera, { position: closeUpEye() })
  VirtualCamera.create(camera, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(CLOSE_UP.zoomTime) },
    fov: CLOSE_UP.fov
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camera })
}

/** Selector shown when the giant lands: sets the dialogue/video language and resumes the cutscene. */
export function chooseLang(choice: Lang) {
  if (gs.phase !== 'langChoice') return
  setLang(choice)
  gs.phase = 'cutscene'
  dialogueLine = 0
  timer = BRIEF_LINE_TIME
  say(PRINCESS_LINES[choice].fallen[0], timer, 'princess')
}

function watchEnding() {
  gs.phase = 'ending'
  const songLang = lang()
  const clip = endSong(songLang)
  const fadeIn = { seconds: ENDING_FADE, eye: closeUpEye(), fov: CLOSE_UP.fov }
  const video = { src: clip.video, duration: clip.duration, volume: 1, skippable: false, fadeIn, overlay: HEART_OVERLAY }
  const onTime = (t: number) => { gs.lyric = lyricAt(songLang, t) }
  playVideo({ ...video, onTime }, () => {
    gs.lyric = ''
    activateGameCamera()
    gs.phase = 'victory'
  })
}

export function retryCheckpoint() {
  const restart = checkpoint
  resetRun()
  if (restart === 'rift') enterRift(false)
  if (restart === 'giant') retryGiant()
  if (restart === 'interior') enterInterior()
}

let devStartPending = DEV_START_STAGE !== undefined

export function campaignSystem(dt: number) {
  if (devStartPending && gs.phase === 'playing') {
    devStartPending = false
    if (DEV_START_STAGE === 'rift') enterRift(false)
    else enterInterior()
  }
  if (beamCharge && (gs.stage !== 'rift' || gs.phase === 'dead' || gs.lives < beamCharge.lives)) {
    beamCharge.remove()
    beamCharge = undefined
  }
  if (gs.stage === 'castle' || gs.phase === 'dead' || gs.phase === 'ending' ||
      gs.phase === 'langChoice' || gs.phase === 'victory') return
  clock += dt
  timer -= dt
  if (gs.subtitleT > 0 && (gs.subtitleT -= dt) <= 0) { gs.subtitle = ''; gs.subtitleSpeaker = '' }
  if (gs.stage === 'interior' && princess !== undefined && beat !== 'dialogue') {
    const p = Transform.getMutable(princess).position
    p.x += (Math.max(15, hero.x - 2.2) - p.x) * Math.min(1, dt * 3.5)
  }
  switch (beat) {
    case 'approach':
      if (hero.x >= 43) {
        setHeroBounds(DUEL_MIN, DUEL_MAX)
        sfx('boss_roar')
        startFight(false)
      }
      break
    case 'duel':
      fight(false, dt)
      break
    case 'growth':
      grow(dt)
      break
    case 'giant':
      fight(true, dt)
      break
    case 'fallen':
      if (mouthArrow !== undefined) Transform.getMutable(mouthArrow).position.y = FLOOR + 3 + Math.sin(clock * 5) * 0.3
      if (gs.phase === 'cutscene' && wolx !== undefined) {
        const k = Math.min(1, (FALL_TIME + 0.6 - timer) / FALL_TIME)
        const body = Transform.getMutable(wolx)
        body.rotation = Quaternion.slerp(fallStart, FALLEN_ROT, k * k)
        body.position.y = FLOOR + FALL_LIFT * k
        if (k === 1 && !landed) {
          landed = true
          shakeCamera()
          sfx('boss_wall')
        }
        if (timer <= 0) {
          beat = 'briefing'
          gs.phase = 'langChoice'
        }
      }
      else if (gs.phase === 'playing' && Math.abs(hero.x - MOUTH_X) < 0.9 && hero.y < 1.3) enterInterior()
      break
    case 'inside':
      interior()
      break
    case 'heart':
      guardHeart()
      break
    case 'briefing': {
      if (timer > 0) break
      const lines = PRINCESS_LINES[lang()].fallen
      if (++dialogueLine < lines.length) {
        timer = BRIEF_LINE_TIME
        say(lines[dialogueLine], timer, 'princess')
      } else {
        say('', 0)
        beat = 'fallen'
        openMouth()
      }
      break
    }
    case 'dialogue':
      if (timer <= 0) watchEnding()
      break
  }
}

onReset(() => {
  checkpoint = undefined
  clearScenery()
  applyStageEnvironment('castle')
})
