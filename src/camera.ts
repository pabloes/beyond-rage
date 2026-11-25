import { engine, Entity, Transform, VirtualCamera, MainCamera } from '@dcl/sdk/ecs'
import { Quaternion, Vector3 } from '@dcl/sdk/math'
import { CAM } from './config'
import { hero } from './hero'

let camEntity: Entity

/** Cámara lateral fija estilo beat'em up: sigue al héroe en X desde -Z. */
export function setupSideCamera() {
  camEntity = engine.addEntity()
  Transform.create(camEntity, {
    position: Vector3.create(CAM.minX, CAM.y, CAM.z),
    rotation: Quaternion.fromEulerDegrees(CAM.pitch, 0, 0)
  })
  VirtualCamera.create(camEntity, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0) },
    fov: CAM.fov
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })
  engine.addSystem(followSystem)
}

function followSystem(dt: number) {
  if (!camEntity) return
  const t = Transform.getMutable(camEntity)
  const targetX = Math.min(CAM.maxX, Math.max(CAM.minX, hero.x))
  t.position.x += (targetX - t.position.x) * Math.min(1, dt * CAM.lerp)
}

/** Devuelve el control a la cámara lateral del juego (tras la cinemática). */
export function activateGameCamera() {
  if (!camEntity) return
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })
}

export function snapCameraToPlayer() {
  if (!camEntity) return
  Transform.getMutable(camEntity).position.x = Math.min(CAM.maxX, Math.max(CAM.minX, hero.x))
}
