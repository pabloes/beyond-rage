import { engine, Entity, Transform, VirtualCamera, MainCamera, UiCanvasInformation } from '@dcl/sdk/ecs'
import { Quaternion, Vector3 } from '@dcl/sdk/math'
import { CAM, LANE_Z } from './config'
import { hero } from './hero'
import { gs } from './gameState'

let camEntity: Entity
let castleCamera: Entity
let closeCamera: Entity
let wideCamera: Entity
let pullOutCamera: Entity
/** Camera being left during a pull-out; its X is driven together with the active one. */
let pullOutFrom: Entity | undefined
let wide = false
let shakeTime = 0

type SideView = { minX: number; maxX: number; y: number; z: number; fov: number; pitch: number }

const CLOSE_VIEW: SideView = { minX: 14, maxX: 82, y: 3.15, z: 10, fov: 54, pitch: CAM.pitch }
/**
 * Giant Wolx (lane 14.9 m ahead, vertical FOV). Screen height v of a point on the lane, 0 = top, 1 = bottom:
 * v = 0.5 + tan(atan((y - height) / 14.9) - pitch) / (2 tan(fov / 2))
 * Hero's feet: 0.74, above the bottom HUD (from ~0.80). Wolx's head (13.4 m): 0.01.
 * The bottom edge meets the floor at z = 7.1 + y / tan(pitch + fov / 2) = 15.9; the rift floor starts at 15.5.
 * minX/maxX keep a 1.87:1 view (±27.1 m at the backdrop, z = 29.25) inside its x = 1.5..94.5 span.
 */
const WIDE_VIEW: SideView = { minX: 29, maxX: 67, y: 10.1, z: 7.1, fov: 62, pitch: 18 }
/** Height of torsos and shots, where pastSideCameraEdge() measures the view width. */
const EDGE_HEIGHT = 1.2

export const PULL_OUT_TIME = 2.7

function framing(): SideView {
  if (gs.stage === 'castle') return CAM
  return wide ? WIDE_VIEW : CLOSE_VIEW
}

function createSideCamera(view: SideView, blend = 0) {
  const entity = engine.addEntity()
  Transform.create(entity, {
    position: Vector3.create(view.minX, view.y, view.z),
    rotation: Quaternion.fromEulerDegrees(view.pitch, 0, 0)
  })
  VirtualCamera.create(entity, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(blend) },
    fov: view.fov
  })
  return entity
}

/** Cámara lateral fija estilo beat'em up: sigue al héroe en X desde -Z. */
export function setupSideCamera() {
  // Explorer aplica el FOV al activar una cámara distinta.
  castleCamera = createSideCamera(CAM)
  closeCamera = createSideCamera(CLOSE_VIEW)
  wideCamera = createSideCamera(WIDE_VIEW)
  pullOutCamera = createSideCamera(WIDE_VIEW, PULL_OUT_TIME)
  camEntity = castleCamera
  activateGameCamera()
  engine.addSystem(followSystem)
}

function followSystem(dt: number) {
  if (!camEntity || pullOutFrom !== undefined) return
  const t = Transform.getMutable(camEntity)
  // con el jefe activo encuadra el punto medio, sin dejar al héroe fuera de plano
  let want = hero.x
  const offset = wide ? 15 : 7
  if (gs.camFocusX !== null) want = Math.max(hero.x - offset, Math.min(hero.x + offset, gs.camFocusX))
  const view = framing()
  const targetX = Math.min(view.maxX, Math.max(view.minX, want))
  t.position.x += (targetX - t.position.x) * Math.min(1, dt * CAM.lerp)
  shakeTime = Math.max(0, shakeTime - dt)
  t.position.y = gs.floorY + view.y + Math.sin(shakeTime * 63) * shakeTime * 0.35
}

/** Devuelve el control a la cámara lateral del juego (tras la cinemática). */
export function activateGameCamera() {
  if (!camEntity) return
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })
}

export function snapCameraToPlayer() {
  if (!camEntity) return
  const view = framing()
  Transform.getMutable(camEntity).position = Vector3.create(
    Math.min(view.maxX, Math.max(view.minX, gs.camFocusX ?? hero.x)),
    gs.floorY + view.y,
    view.z
  )
}

export function setWideCamera(enabled: boolean) {
  const wasActive = MainCamera.getOrNull(engine.CameraEntity)?.virtualCameraEntity === camEntity
  wide = enabled
  pullOutFrom = undefined
  shakeTime = 0
  camEntity = gs.stage === 'castle' ? castleCamera : wide ? wideCamera : closeCamera
  snapCameraToPlayer()
  if (wasActive) activateGameCamera()
}

/**
 * Blends from the current framing to the wide one over PULL_OUT_TIME and returns the starting X.
 * Explorer only applies a FOV when another camera is activated, so the blend goes to a separate camera.
 * Until endPullOut(), X comes from panPullOut() and the blend changes only height, distance, pitch and FOV.
 */
export function startPullOut() {
  const from = camEntity
  const x = Transform.get(from).position.x
  wide = true
  shakeTime = 0
  camEntity = pullOutCamera
  Transform.getMutable(camEntity).position = Vector3.create(x, gs.floorY + WIDE_VIEW.y, WIDE_VIEW.z)
  pullOutFrom = from
  activateGameCamera()
  return x
}

export function panPullOut(x: number) {
  if (pullOutFrom === undefined) return
  Transform.getMutable(pullOutFrom).position.x = x
  Transform.getMutable(camEntity).position.x = x
}

/** Resumes following; the wide camera of the pull-out stays active. */
export function endPullOut() {
  pullOutFrom = undefined
}

export function pastSideCameraEdge(x: number, vx: number, halfWidth: number): boolean {
  if (!camEntity || vx === 0) return false
  const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
  if (!canvas || canvas.width <= 0 || canvas.height <= 0) return false
  const camera = Transform.get(camEntity).position
  const view = framing()
  const pitch = view.pitch * Math.PI / 180
  // Distancia al pasillo medida sobre el eje de la cámara, que mira hacia +Z inclinada `pitch`.
  const depth = (LANE_Z - camera.z) * Math.cos(pitch) + (view.y - EDGE_HEIGHT) * Math.sin(pitch)
  const halfView = depth * Math.tan(view.fov * Math.PI / 360) * canvas.width / canvas.height
  const distance = Math.sign(vx) * (x - camera.x)
  return distance > halfView + halfWidth
}

export function shakeCamera() {
  shakeTime = 0.65
}
