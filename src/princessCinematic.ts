import { engine, Entity, MainCamera, Transform, VirtualCamera } from '@dcl/sdk/ecs'
import { Quaternion, Vector3 } from '@dcl/sdk/math'
import { activateGameCamera } from './camera'
import { gs } from './gameState'

// The hold gives the princess' wearables time to load before the push-in starts.
const HOLD = 1.2
const DURATION = 3.8
const FOV = 35
// 3/4 view: turned from the camera (-Z) slightly toward Wolx and the hero (-X).
const PRINCESS_YAW = -160
// Camera offsets from the princess' feet, looking horizontally to +Z: full body, then shins up.
// Wolx (x=61) stays outside this frustum.
const FROM = Vector3.create(0, 1.05, -4.1)
const TO = Vector3.create(0, 1.18, -2.8)

let shot: { camera: Entity; princess: Entity; rotation: Quaternion; time: number } | undefined

/** Seconds since the HOLD ended (the princess is dressed), or undefined outside that part of the shot. */
export function princessShotAge(): number | undefined {
  return shot !== undefined && shot.time >= HOLD ? shot.time - HOLD : undefined
}

/** The caller must have halted the hero: calling haltHero() after placeHero() would cancel its teleport. */
export function playPrincessCinematic(princess: Entity) {
  endPrincessCinematic()
  const transform = Transform.getMutable(princess)
  const rotation = { ...transform.rotation }
  transform.rotation = Quaternion.fromEulerDegrees(0, PRINCESS_YAW, 0)
  const camera = engine.addEntity()
  Transform.create(camera, { position: Vector3.add(transform.position, FROM) })
  VirtualCamera.create(camera, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0) },
    fov: FOV
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camera })
  shot = { camera, princess, rotation, time: 0 }
  gs.phase = 'cutscene'
  engine.addSystem(cinematicSystem)
}

/** Restores the princess and the game camera; safe to call when no shot is running. */
export function endPrincessCinematic() {
  if (shot === undefined) return
  engine.removeSystem(cinematicSystem)
  Transform.getMutable(shot.princess).rotation = shot.rotation
  activateGameCamera()
  engine.removeEntity(shot.camera)
  shot = undefined
}

function cinematicSystem(dt: number) {
  if (shot === undefined) return
  // Clamped so a loading hitch does not skip the shot.
  shot.time += Math.min(dt, 0.1)
  const k = Math.max(0, Math.min(1, (shot.time - HOLD) / (DURATION - HOLD)))
  const offset = Vector3.lerp(FROM, TO, k * k * (3 - 2 * k))
  Transform.getMutable(shot.camera).position = Vector3.add(Transform.get(shot.princess).position, offset)
  if (shot.time < DURATION) return
  endPrincessCinematic()
  gs.phase = 'playing'
}
