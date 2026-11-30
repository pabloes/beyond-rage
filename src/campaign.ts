import { AvatarShape, ColliderLayer, EasingFunction, engine, Entity, GltfContainer, MainCamera, MeshRenderer, Transform, Tween, TweenLoop, TweenSequence, VirtualCamera } from '@dcl/sdk/ecs'
import { Color3, Quaternion, Vector3 } from '@dcl/sdk/math'
import { createOrb, dressBeam, removeBeamFx, removeOrb, setOrbColor } from './beamFx'
import {
  BeamChargeRing, BeamDamage, createWolx, faceRot, PARRY_REEL_SPEED, planLeap, playWolx, ShockWaves, WOLX_CLIP
} from './boss'
import { activateGameCamera, endPullOut, panPullOut, PULL_OUT_TIME, setWideCamera, shakeCamera, startPullOut } from './camera'
import { BOSS, DEV_START_STAGE, LANE_Z, PARRY } from './config'
import { parryCue, parryDamage, reflectBeam } from './parry'
import { enemies, spawnEnemy } from './enemies'
import { applyStageEnvironment } from './environment'
import { gs, onReset, Speaker } from './gameState'
import { haltHero, hero, placeHero, setHeroBounds } from './hero'
import { playVideo } from './intro'
import { reportFinal, reportProgress, sendEvent } from './statsClient'
import { chosenLang, endSong, Lang, PRINCESS_LINES } from './lang'
import { damagePlayer, resetRun } from './player'
import { keepStatsOnNextReset, registerHit } from './runStats'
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
// Giant shoulder circles, measured on wolx.glb in the first idle frame (held while the rings charge and leave),
// in model units: `side` toward each shoulder, `forward` along his facing.
const SHOULDER = {
  side: 0.183, y: 0.686, forward: -0.004, radius: 0.032,
  normal: { side: 0.93, y: -0.18, forward: 0.32 }
}
const RING_WARNING = 1.4
const RING_RADIUS = 0.75
const RING_HIT_RADIUS = 0.55
// A single jump clears a ring at this height.
const RING_FLOOR_Y = 0.75
// Out of reach of a double jump.
const RING_HIGH_Y = 7.5
const RING_BOUNCE = 5
const RING_BOUNCES = 2
// Beyond the hero's farthest distance from the camera (13.5 m), so rings only change height where they cannot hit.
const RING_SWEEP_HALF = 18
// Loose rings loop: drop at one edge, low crossing, rise at the other and return out of reach. Half a period
// apart, only one of the two is low at a time.
const RING_CROSS = 3.2
const RING_DROP = 0.5
const RING_PERIOD = 2 * (RING_CROSS + RING_DROP)
// Seconds to fly from the shoulder into the loop, and when the second ring leaves.
const RING_OUT = 0.6
const RING_RELEASE = 1.2
// Rings are drawn this far in front of the lane so Wolx never hides them, projected to line up with the hero.
const RING_PULL = 3
// Mirrors WIDE_VIEW in camera.ts.
const GIANT_VIEW = { minX: 29, maxX: 67, y: 10.1, z: 7.1 }

const RED = Color3.create(0.94, 0.009, 0.045)
const AMBER = Color3.create(1, 0.57, 0.16)
const BEAM_PINK = Color3.create(1, 0.15, 0.3)
const WAVE_PINK = Color3.create(1, 0.3, 0.9)
const NEON_RED = Color3.create(1, 0.11, 0.2)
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
type Ring = {
  root: Entity; dock: Vector3; dockRot: Quaternion
  /** Seconds after the launch at which it leaves the shoulder and starts its loop. */
  leave: number; offset: number; bounce: number; away: boolean
}

/** Replicas of the giant's shoulder circles: they charge in place, then loop across the frame until removed. */
class ShoulderRings {
  private readonly rings: Ring[]
  private charges: BeamChargeRing[]
  private readonly dockScale: number
  /** Seconds since the launch; negative while charging. */
  private age = -1
  /** Frame edge (+1 / -1 from the camera) where the first ring starts its low crossing. */
  private side = 1

  constructor(bodyX: number, facing: number, size: number) {
    const homeX = bodyX + facing * SHOULDER.forward * size
    this.dockScale = SHOULDER.radius * size / RING_RADIUS
    this.rings = [-1, 1].map((side, i) => {
      const normal = Vector3.create(facing * SHOULDER.normal.forward, SHOULDER.normal.y, side * SHOULDER.normal.side)
      const centre = at(homeX, SHOULDER.y * size, LANE_Z + side * SHOULDER.side * size)
      const dock = Vector3.add(centre, Vector3.scale(normal, 0.15))
      const dockRot = Quaternion.fromToRotation(Vector3.create(0, 0, -1), Vector3.normalize(normal))
      const root = engine.addEntity()
      Transform.create(root, { position: dock, rotation: dockRot, scale: this.uniform(this.dockScale) })
      ringLayer(root, 'shock_ring', 2.05, 0, 0.35, 1.2)
      ringLayer(root, 'beam_ring', 1.83, -0.02, 1, 2.4)
      Tween.setRotateContinuous(ringLayer(root, 'fractured-ring', 2.1, -0.04, 1, 2.6), Quaternion.fromEulerDegrees(0, 0, 1), 540)
      Tween.setRotateContinuous(ringLayer(root, 'fractured-ring', 1.35, -0.06, 0.8, 2), Quaternion.fromEulerDegrees(0, 0, -1), 360)
      // The first one rolls along the floor; the second crosses bouncing, from the opposite edge.
      return {
        root, dock, dockRot, away: false,
        leave: i * RING_RELEASE, offset: RING_OUT + i * RING_PERIOD / 2, bounce: i * RING_BOUNCE
      }
    })
    this.charges = this.rings.map((ring) => new BeamChargeRing(ring.dock, 1.7, NEON_RED))
  }

  get loose() {
    return this.age >= 0
  }

  /** Charge warning before the launch; other attacks' warnings leave loose rings alone. */
  warn(progress: number) {
    if (this.loose) return
    for (const charge of this.charges) charge.update(progress)
    for (const ring of this.rings) this.throb(ring, progress)
  }

  /** `side` is where the hero stands (+1 / -1 from Wolx): the roller starts from that edge of the frame. */
  launch(side: number) {
    this.removeCharges()
    this.side = side
    this.age = 0
  }

  /** Advances the loose rings; returns whether either one touches the hero's body. */
  fly(dt: number, camX: number, touches: (x: number, y: number) => boolean) {
    if (!this.loose) return false
    this.age += dt
    let touching = false
    this.rings.forEach((ring, i) => {
      if (this.age < ring.leave) {
        this.throb(ring, this.age / ring.leave)
        return
      }
      if (!ring.away) {
        ring.away = true
        sfx(i === 0 ? 'boss_dash' : 'boss_swing')
      }
      const { x, y } = this.lanePoint(ring, i === 0 ? this.side : -this.side, camX)
      const docked = 1 - smooth((this.age - ring.leave) / RING_OUT)
      // Scaling about the camera position keeps the ring over the same screen point as the lane position.
      const eye = at(camX, GIANT_VIEW.y, GIANT_VIEW.z)
      const depth = (LANE_Z - RING_PULL - GIANT_VIEW.z) / (LANE_Z - GIANT_VIEW.z)
      const seen = Vector3.lerp(eye, at(x, y), depth)
      const transform = Transform.getMutable(ring.root)
      transform.position = Vector3.lerp(seen, ring.dock, docked)
      transform.rotation = Quaternion.slerp(Quaternion.Identity(), ring.dockRot, docked)
      transform.scale = this.uniform(depth + (this.dockScale - depth) * docked)
      touching = (docked === 0 && touches(x, y)) || touching
    })
    return touching
  }

  remove() {
    this.removeCharges()
    for (const ring of this.rings) engine.removeEntityWithChildren(ring.root)
  }

  /** Loop position on the lane; edges follow the camera so every crossing spans the whole frame. */
  private lanePoint(ring: Ring, side: number, camX: number) {
    const from = camX + side * RING_SWEEP_HALF
    const to = camX - side * RING_SWEEP_HALF
    const t = (this.age - ring.offset + RING_PERIOD) % RING_PERIOD
    const lift = RING_HIGH_Y - RING_FLOOR_Y
    if (t < RING_DROP) return { x: from, y: RING_HIGH_Y - lift * smooth(t / RING_DROP) }
    const cross = (t - RING_DROP) / RING_CROSS
    if (cross < 1) {
      const hop = ring.bounce * Math.abs(Math.sin(Math.PI * RING_BOUNCES * cross))
      return { x: from + (to - from) * cross, y: RING_FLOOR_Y + hop }
    }
    const rise = t - RING_DROP - RING_CROSS
    if (rise < RING_DROP) return { x: to, y: RING_FLOOR_Y + lift * smooth(rise / RING_DROP) }
    return { x: to + (from - to) * (rise - RING_DROP) / RING_CROSS, y: RING_HIGH_Y }
  }

  /** Docked warning: the ring swells and blinks faster as `progress` nears the release. */
  private throb(ring: Ring, progress: number) {
    const swell = 0.35 * Math.abs(Math.sin(progress * progress * 22))
    Transform.getMutable(ring.root).scale = this.uniform(this.dockScale * (1 + swell))
  }

  private uniform(s: number) {
    return Vector3.create(s, s, s)
  }

  private removeCharges() {
    for (const charge of this.charges) charge.remove()
    this.charges = []
  }
}

/** One textured plane of a shoulder ring; `size` in metres makes its circle about RING_RADIUS at scale 1. */
function ringLayer(parent: Entity, texture: string, size: number, z: number, alpha: number, glow: number) {
  const layer = engine.addEntity()
  Transform.create(layer, { parent, position: Vector3.create(0, 0, z), scale: Vector3.create(size, size, 1) })
  MeshRenderer.setPlane(layer)
  setFxMaterial(layer, texture, NEON_RED, alpha, glow)
  return layer
}

const scenery: Entity[] = []
let wolx: Entity | undefined
let princess: Entity | undefined
let beamGlow: Entity | undefined
let beamCharge: BeamChargeRing | undefined
let shoulderRings: ShoulderRings | undefined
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
/** Lives when the attack cycle started: losing one during the giant fight restarts it. */
let cycleLives = 0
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
  // Loose rings outlive attacks: only clearRings() takes them away.
  if (!shoulderRings?.loose) clearRings()
}

function clearRings() {
  shoulderRings?.remove()
  shoulderRings = undefined
}

function clearScenery() {
  endPrincessCinematic()
  clearRings()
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
  reportProgress(2, 'rift')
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
  gs.bossMaxHp = gs.bossHp = giant ? 62 : 18
  gs.objective = ''
  beat = giant ? 'giant' : 'duel'
  face = -1
  yaw = faceYaw(face)
  Transform.getMutable(wolx).rotation = Quaternion.fromEulerDegrees(0, yaw, 0)
  startCycle()
}

function startCycle() {
  if (wolx === undefined) return
  attack = 'rest'
  attackIndex = 0
  cycleLives = gs.lives
  walking = false
  timer = 1.7
  playWolx(wolx, WOLX_CLIP.idle)
}

/** The hero lost a life against the giant: the attack is cleared and the phase opens again. Loose rings keep
 * spinning until Wolx falls, so the cycle skips the opening's 'rings' instead of launching a second pair. */
function restartGiantCycle() {
  if (wolx === undefined) return
  clearAttackFx()
  Transform.getMutable(wolx).position.y = FLOOR
  startCycle()
  if (shoulderRings?.loose) attackIndex = GIANT_OPENING.length
}

function startGiant() {
  checkpoint = 'giant'
  reportProgress(3, 'giant')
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

type AttackKind = 'leap' | 'beam' | 'giantBeam' | 'quake' | 'rings'

const GIANT_OPENING: AttackKind[] = ['giantBeam', 'rings']
// The rings stay loose after the opening, so only beam and in-place hop (quake) alternate.
const GIANT_LOOP: AttackKind[] = ['giantBeam', 'quake']

/** Duel alternates leap and beam; the giant opens with beam and shoulder rings, then repeats beam and quake. */
function attackKind(giant: boolean): AttackKind {
  if (giant) return GIANT_OPENING[attackIndex] ?? GIANT_LOOP[attackIndex % GIANT_LOOP.length]
  return attackIndex % 2 === 0 ? 'leap' : 'beam'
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
    registerHit(p.hitIds, wolx, !beamActive)
    if (p.kind === 'pulse') removeProjectile(p)
    if (beamActive) continue
    gs.bossHp = Math.max(0, gs.bossHp - p.damage * (legs ? 2 : 1))
    spawnPop(pos.x, y, legs ? AMBER : RED, legs ? 0.9 : 0.65)
    sfx('boss_hit')
    if (gs.bossHp > 0) continue
    defeatWolx(giant)
    break
  }
}

function defeatWolx(giant: boolean) {
  if (wolx === undefined) return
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
}

/** Reflected mouth beam: heavy damage, and Wolx reels until the recovery ends. */
function parryBeam(giant: boolean) {
  if (wolx === undefined || beamGlow === undefined) return
  const mouth = { ...Transform.get(beamGlow).position }
  const thickness = (giant ? GIANT_BEAM : DUEL_BEAM).thickness
  clearAttackFx()
  walking = false
  attack = 'recover'
  timer = PARRY.stagger
  playWolx(wolx, WOLX_CLIP.hitHead, PARRY_REEL_SPEED)
  gs.bossHp = Math.max(0, gs.bossHp - parryDamage())
  if (gs.bossHp <= 0) defeatWolx(giant)
  reflectBeam(wolx, hero.x, hero.y, mouth, thickness * 2)
}

function fight(giant: boolean, dt: number) {
  if (wolx === undefined || gs.phase !== 'playing') return
  if (giant && gs.lives < cycleLives) restartGiantCycle()
  const body = Transform.getMutable(wolx)
  gs.camFocusX = (hero.x + wolxX()) / 2
  waves.update(dt, DUEL_MIN, DUEL_MAX)
  damageWolx(giant)
  if (gs.phase !== 'playing') return
  if (shoulderRings?.fly(dt, giantCameraX(), ringTouchesHero)) damagePlayer(1)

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
      if (beamCharge) parryCue()
      shoulderRings?.warn(1 - timer / phaseTime)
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
        if (beamDamage.update(dt, touching, spec.damage)) {
          parryBeam(kind === 'giantBeam')
          return
        }
      }
      break
    case 'quake':
      if (!hit && timer > 0 && hero.y < QUAKE_HEIGHT) {
        hit = true
        damagePlayer(1)
      }
      break
  }
  if (timer <= 0) endAttack(kind === 'quake' || kind === 'rings' ? 2.3 : 1.45)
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
  } else if (kind === 'rings') {
    shoulderRings = new ShoulderRings(body.position.x, face, body.scale.x)
    timer = RING_WARNING
    sfx('boss_beam_wind')
    // Speed 0 holds the first idle frame, where the shoulder circles were measured.
    playWolx(wolx, WOLX_CLIP.idle, 0)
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

/** Where the side camera sits during the giant fight, following the focus set in fight(). */
function giantCameraX() {
  return Math.max(GIANT_VIEW.minX, Math.min(GIANT_VIEW.maxX, (hero.x + wolxX()) / 2))
}

function heroTop() {
  return hero.y + (gs.crouching ? 0.9 : 1.7)
}

/** Distance from a lane point to the hero's vertical body line. */
function distanceToHero(x: number, y: number) {
  return Math.hypot(x - hero.x, y - Math.max(hero.y, Math.min(heroTop(), y)))
}

function ringTouchesHero(x: number, y: number) {
  return distanceToHero(x, y) < RING_HIT_RADIUS + HERO_HALF_WIDTH
}

/** Whether the mouth → tip segment touches the hero's body; lane plane, heights relative to FLOOR. */
function beamTouchesHero(spec: TrackingBeam, mouthX: number, mouthY: number) {
  const bottom = hero.y
  const top = heroTop()
  const dx = endX - mouthX
  const dy = endY - mouthY
  const k = (hero.x - mouthX) / dx
  const crossY = mouthY + dy * k
  if (k >= 0 && k <= 1 && crossY >= bottom && crossY <= top) return true
  // Without a crossing, the shortest distance between both segments starts at one of their four ends.
  const toBeam = (y: number) => {
    const along = ((hero.x - mouthX) * dx + (y - mouthY) * dy) / (dx * dx + dy * dy)
    const s = Math.max(0, Math.min(1, along))
    return Math.hypot(mouthX + dx * s - hero.x, mouthY + dy * s - y)
  }
  return Math.min(distanceToHero(mouthX, mouthY), distanceToHero(endX, endY), toBeam(bottom), toBeam(top)) <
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
  } else if (kind === 'rings') {
    shoulderRings?.launch(hero.x < body.position.x ? -1 : 1)
    // Wolx holds the measured pose until the second ring has left its shoulder.
    timer = RING_RELEASE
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
  reportProgress(4, 'interior')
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
    reportProgress(5, 'heart')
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
    registerHit(p.hitIds, heart)
    clearProjectiles()
    haltHero()
    gs.phase = 'cutscene'
    gs.camFocusX = (hero.x + HEART_X) / 2
    gs.objective = ''
    beat = 'dialogue'
    timer = 5.5
    say(PRINCESS_LINES[lang()].heart, timer, 'princess')
    sfxAmbience('none')
    approachHeart()
    showCloseUp(CLOSE_UP.zoomTime)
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

/** Moves from the game camera to the close-up (`blend` 0 cuts), which stays active under the ending's fade-in. */
function showCloseUp(blend: number) {
  const camera = engine.addEntity()
  scenery.push(camera)
  Transform.create(camera, { position: closeUpEye() })
  VirtualCamera.create(camera, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(blend) },
    fov: CLOSE_UP.fov
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camera })
}

function watchEnding() {
  gs.phase = 'ending'
  reportProgress(6, 'ending')
  const songLang = lang()
  const clip = endSong(songLang)
  const fadeIn = { seconds: ENDING_FADE, eye: closeUpEye(), fov: CLOSE_UP.fov }
  const video = { src: clip.video, duration: clip.duration, volume: 1, skippable: false, fadeIn, overlay: HEART_OVERLAY }
  // Lyrics are burned into each language's video.
  playVideo(video, (complete) => {
    activateGameCamera()
    gs.phase = 'victory'
    sendEvent('video_end', { complete, lang: songLang })
    reportFinal()
  })
}

/** Plays the ending video again from the final screen: no push-in on the princess, only the video's fade-in. */
export function replayEnding() {
  if (gs.phase !== 'victory') return
  showCloseUp(0)
  watchEnding()
}

export function retryCheckpoint() {
  const restart = checkpoint
  keepStatsOnNextReset() // continuar no es partida nueva: tiempo, combo, disparos, monedas y kills siguen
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
  if (gs.stage === 'castle' || gs.phase === 'dead' || gs.phase === 'ending' || gs.phase === 'victory') return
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
      // The loose rings keep spinning, harmless, while Wolx topples; they go when he hits the floor.
      shoulderRings?.fly(dt, giantCameraX(), ringTouchesHero)
      if (mouthArrow !== undefined) Transform.getMutable(mouthArrow).position.y = FLOOR + 3 + Math.sin(clock * 5) * 0.3
      if (gs.phase === 'cutscene' && wolx !== undefined) {
        const k = Math.min(1, (FALL_TIME + 0.6 - timer) / FALL_TIME)
        const body = Transform.getMutable(wolx)
        body.rotation = Quaternion.slerp(fallStart, FALLEN_ROT, k * k)
        body.position.y = FLOOR + FALL_LIFT * k
        if (k === 1 && !landed) {
          landed = true
          clearRings()
          shakeCamera()
          sfx('boss_wall')
        }
        if (timer <= 0) {
          beat = 'briefing'
          dialogueLine = 0
          timer = BRIEF_LINE_TIME
          say(PRINCESS_LINES[lang()].fallen[0], timer, 'princess')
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
