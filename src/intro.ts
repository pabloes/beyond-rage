import {
  engine,
  Entity,
  Transform,
  MeshRenderer,
  Material,
  VideoPlayer,
  VirtualCamera,
  MainCamera,
  EngineInfo,
  inputSystem,
  InputAction,
  PointerEventType,
  videoEventsSystem
} from '@dcl/sdk/ecs'
import { Color4, Vector3 } from '@dcl/sdk/math'
import { INTRO } from './config'
import { gs } from './gameState'

/**
 * Cinemática de apertura: el vídeo del mapa de campaña (las 4 fases ya caídas,
 * el héroe llegando a la última) y el rótulo "FASE FINAL".
 *
 * Se ve en una pantalla plana colocada delante de una VirtualCamera propia,
 * lejos del pasillo. Un panel negro detrás tapa el mundo, así que la escena
 * no asoma por los lados en pantallas panorámicas.
 *
 * El vídeo NO arranca hasta que el Explorer deja de tapar la escena
 * (EngineInfo.sceneHidden), o se reproduciría detrás de la pantalla de carga.
 */

const VS_ERROR = 1
const VS_PLAYING = 4

// pantalla fuera del pasillo jugable, dentro de los límites de la escena
const SCREEN = Vector3.create(32, 12, 16)
const DIST = 5 // cámara ↔ pantalla
const FOV = 60 // vertical

let screen: Entity
let backdrop: Entity
let camEntity: Entity
let state: 'wait' | 'playing' | 'done' = 'wait'
let waited = 0
let elapsed = 0
let videoLen = INTRO.duration
let onFinish: () => void = () => {}

export function setupIntro(done: () => void) {
  onFinish = done

  // cámara de la cinemática: mira hacia +Z, igual que la del juego
  camEntity = engine.addEntity()
  Transform.create(camEntity, { position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z - DIST) })
  VirtualCamera.create(camEntity, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0) },
    fov: FOV
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })

  // tamaño que llena el alto de la vista a esa distancia
  const h = 2 * DIST * Math.tan(((FOV / 2) * Math.PI) / 180)
  const w = (h * 16) / 9

  backdrop = engine.addEntity()
  Transform.create(backdrop, {
    position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z + 0.4),
    scale: Vector3.create(w * 3, h * 3, 1)
  })
  MeshRenderer.setPlane(backdrop)
  Material.setBasicMaterial(backdrop, { diffuseColor: Color4.create(0, 0, 0, 1), castShadows: false })

  screen = engine.addEntity()
  Transform.create(screen, { position: SCREEN, scale: Vector3.create(w, h, 1) })
  MeshRenderer.setPlane(screen)
  VideoPlayer.create(screen, { src: INTRO.src, playing: false, loop: false, volume: 1 })
  Material.setBasicMaterial(screen, {
    texture: Material.Texture.Video({ videoPlayerEntity: screen }),
    castShadows: false
  })

  videoEventsSystem.registerVideoEventsEntity(screen, (e) => {
    // si el fichero no carga, no dejamos al jugador mirando una pantalla negra
    if (e.state === VS_ERROR) finish()
    // duración real del fichero: manda sobre la constante
    if (e.state === VS_PLAYING && e.videoLength > 0.5) videoLen = e.videoLength
  })

  engine.addSystem(introSystem)
}

function introSystem(dt: number) {
  if (state === 'done') return

  if (state === 'wait') {
    waited += dt
    const info = EngineInfo.getOrNull(engine.RootEntity)
    // el Explorer sigue tapando la escena (carga, mapa, mochila): esperamos,
    // pero con tope — si nunca llega el dato, mejor arrancar que colgarse
    if ((!info || info.sceneHidden) && waited < 8) return
    VideoPlayer.getMutable(screen).playing = true
    state = 'playing'
    return
  }

  elapsed += dt
  const skip =
    elapsed > 0.5 &&
    (inputSystem.isTriggered(InputAction.IA_PRIMARY, PointerEventType.PET_DOWN) ||
      inputSystem.isTriggered(InputAction.IA_POINTER, PointerEventType.PET_DOWN) ||
      inputSystem.isTriggered(InputAction.IA_JUMP, PointerEventType.PET_DOWN))

  if (skip || elapsed >= videoLen + 0.15) finish()
}

function finish() {
  if (state === 'done') return
  state = 'done'
  videoEventsSystem.removeVideoEventsEntity(screen)
  engine.removeSystem(introSystem)
  onFinish() // devuelve la cámara al juego antes de borrar la de la cinemática
  engine.removeEntity(screen)
  engine.removeEntity(backdrop)
  engine.removeEntity(camEntity)
  gs.phase = 'playing'
}
