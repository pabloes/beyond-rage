import {
  engine,
  Entity,
  Transform,
  MeshRenderer,
  Material,
  MaterialTransparencyMode,
  VisibilityComponent,
  VideoPlayer,
  VirtualCamera,
  MainCamera,
  EngineInfo,
  UiCanvasInformation,
  inputSystem,
  InputAction,
  PointerEventType,
  videoEventsSystem,
  VideoState
} from '@dcl/sdk/ecs'
import { Color3, Color4, Vector3 } from '@dcl/sdk/math'
import { isMobile } from '@dcl/sdk/platform'
import ReactEcs, { ReactEcsRenderer, UiEntity } from '@dcl/sdk/react-ecs'
import { videoProgress, videoProgressUi } from './videoProgress'

/**
 * Reproductor para las cinemáticas de apertura y cierre.
 *
 * Se ve en una pantalla plana colocada delante de una VirtualCamera propia,
 * lejos del pasillo. Un panel negro detrás tapa el mundo, así que la escena
 * no asoma por los lados en pantallas panorámicas.
 *
 * El vídeo NO arranca hasta que el Explorer deja de tapar la escena
 * (EngineInfo.sceneHidden), o se reproduciría detrás de la pantalla de carga.
 *
 * Con `skippable: false` el vídeo no termina al hacer click: solo al acabar
 * (o por los respaldos de fallo de carga), para cinemáticas que no se saltan.
 *
 * Con `fadeIn` no hay cámara ni panel propios: la pantalla se pone delante de la
 * cámara que ya está activa, sube de opacidad sobre su plano y cubre toda la vista
 * con cualquier aspecto, recortando lo que sobre.
 *
 * Con `overlay` una imagen se superpone a los primeros segundos del vídeo.
 */

// pantalla fuera del pasillo jugable, dentro de los límites de la escena
const SCREEN = Vector3.create(32, 12, 16)
const DIST = 5 // cámara ↔ pantalla
const FOV = 60 // vertical
// el Explorer de mobile ignora VirtualCamera.fov y siempre usa este
const MOBILE_FOV = 60
const VIDEO_ASPECT = 16 / 9
// margen para que no asome una línea de escena por los bordes en el modo con fundido
const BLEED = 1.02
// cámara ↔ pantalla del modo con fundido: por delante de lo que encuadre el plano
const FADE_DIST = 0.5
// iguala el brillo del material básico (medido en el Explorer)
const FADE_EMISSIVE = 1.3
// por debajo de la insignia de la build (zIndex 101)
const OVERLAY_Z = 50
// barra de progreso: sobre la imagen superpuesta, bajo la insignia
const PROGRESS_Z = 60
let progressMounted = false

/** `height` va de inicial a final, en fracción del alto de pantalla; `aspect` es ancho/alto de la imagen. */
export type VideoOverlay = {
  src: string; aspect: number; seconds: number; fadeIn: number; fadeOut: number; height: [number, number]
}

export function playVideo(
  clip: {
    src: string; duration: number; volume: number; skippable?: boolean
    /** `eye` y `fov` son los de la cámara activa, que mira hacia +Z sin rotación. */
    fadeIn?: { seconds: number; eye: Vector3; fov: number }
    overlay?: VideoOverlay
    /** Posición del vídeo en segundos, cada frame desde que empieza a reproducirse. */
    onTime?: (seconds: number) => void
  },
  /** `complete`: el vídeo llegó al final (no se saltó, ni falló, ni se cortó por esperar a la carga). */
  done: (complete: boolean) => void
) {
  const fade = clip.fadeIn
  const skippable = clip.skippable !== false
  let started = false
  let playing = false
  let finished = false
  let waited = 0
  let loading = 0
  let elapsed = 0
  let videoLen = clip.duration
  if (!progressMounted) {
    progressMounted = true
    ReactEcsRenderer.addUiRenderer(engine.addEntity(), videoProgressUi, { zIndex: PROGRESS_Z })
  }

  const dist = fade ? FADE_DIST : DIST
  const fov = fade ? (isMobile() ? MOBILE_FOV : fade.fov) : FOV
  const center = fade ? Vector3.create(fade.eye.x, fade.eye.y, fade.eye.z + dist) : SCREEN

  // tamaño que llena el alto de la vista a esa distancia
  const h = 2 * dist * Math.tan(((fov / 2) * Math.PI) / 180)
  const w = h * VIDEO_ASPECT

  const props: Entity[] = []
  if (!fade) {
    // cámara de la cinemática: mira hacia +Z, igual que la del juego
    const camEntity = engine.addEntity()
    Transform.create(camEntity, { position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z - DIST) })
    VirtualCamera.create(camEntity, {
      defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0) },
      fov: FOV
    })
    MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })

    const backdrop = engine.addEntity()
    Transform.create(backdrop, {
      position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z + 0.4),
      scale: Vector3.create(w * 3, h * 3, 0.1)
    })
    MeshRenderer.setBox(backdrop)
    Material.setBasicMaterial(backdrop, { diffuseColor: Color4.create(0, 0, 0, 1), castShadows: false })
    props.push(backdrop, camEntity)
  }

  const screen = engine.addEntity()
  Transform.create(screen, { position: center, scale: Vector3.create(w, h, 1) })
  MeshRenderer.setPlane(screen)
  VisibilityComponent.create(screen, { visible: false })
  VideoPlayer.create(screen, { src: clip.src, playing: false, loop: false, volume: clip.volume })
  const texture = Material.Texture.Video({ videoPlayerEntity: screen })
  let faded = 0
  if (fade) {
    cover()
    paint(0)
  } else Material.setBasicMaterial(screen, { texture, castShadows: false })

  // El material básico del Explorer no mezcla alfa: el fundido usa un PBR que solo emite el vídeo,
  // y se queda hasta el final porque cambiar a básico a mitad deja la pantalla en gris.
  function paint(alpha: number) {
    Material.setPbrMaterial(screen, {
      albedoColor: Color4.create(0, 0, 0, alpha),
      metallic: 0,
      roughness: 1,
      specularIntensity: 0,
      transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
      castShadows: false,
      texture,
      emissiveTexture: texture,
      emissiveColor: Color3.White(),
      emissiveIntensity: FADE_EMISSIVE
    })
  }

  // La vista mide `h` de alto y `h * aspecto` de ancho: el plano 16:9 crece hasta tapar el lado que más pida.
  // En pantallas más anchas que el vídeo sobresale solo por arriba, para no cortar los subtítulos grabados.
  function cover() {
    const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
    const aspect = canvas && canvas.height > 0 ? canvas.width / canvas.height : VIDEO_ASPECT
    const minHeight = h * BLEED
    const height = minHeight * Math.max(1, aspect / VIDEO_ASPECT)
    const transform = Transform.getMutable(screen)
    transform.position = Vector3.create(center.x, center.y + (height - minHeight) / 2, center.z)
    transform.scale = Vector3.create(height * VIDEO_ASPECT, height, 1)
  }

  videoEventsSystem.registerVideoEventsEntity(screen, (e) => {
    // si el fichero no carga, no dejamos al jugador mirando una pantalla negra
    if (e.state === VideoState.VS_ERROR) finish()
    if (e.state === VideoState.VS_PLAYING) {
      playing = true
      VisibilityComponent.getMutable(screen).visible = true
      if (e.videoLength > 0.5) videoLen = e.videoLength
      elapsed = Math.max(elapsed, e.currentOffset)
    }
  })

  // el tiempo es el del vídeo: la imagen espera a que arranque y se congela si se queda cargando
  let removeOverlay = clip.overlay && showOverlay(clip.overlay, () => elapsed)

  engine.addSystem(videoSystem)

  function videoSystem(dt: number) {
    if (finished) return
    // la ventana puede cambiar de tamaño a mitad del vídeo
    if (fade) cover()
    if (!started) {
      waited += dt
      const info = EngineInfo.getOrNull(engine.RootEntity)
      if ((!info || info.sceneHidden) && waited < 8) return
      VideoPlayer.getMutable(screen).playing = true
      started = true
      return
    }

    loading += dt
    const skip = skippable && loading > 0.5 &&
      (inputSystem.isTriggered(InputAction.IA_PRIMARY, PointerEventType.PET_DOWN) ||
        inputSystem.isTriggered(InputAction.IA_POINTER, PointerEventType.PET_DOWN) ||
        inputSystem.isTriggered(InputAction.IA_JUMP, PointerEventType.PET_DOWN))

    if (playing) {
      const event = videoEventsSystem.getVideoState(screen)
      if (event?.state !== VideoState.VS_BUFFERING && event?.state !== VideoState.VS_SEEKING) elapsed += dt
      if (fade && faded < fade.seconds) {
        // acotado para que un tirón de carga no se coma el fundido
        faded = Math.min(fade.seconds, faded + Math.min(dt, 0.1))
        paint(faded / fade.seconds)
      }
      clip.onTime?.(elapsed)
    }
    videoProgress.visible = playing
    videoProgress.elapsed = elapsed
    videoProgress.duration = videoLen
    if (clip.overlay && elapsed >= clip.overlay.seconds) clearOverlay()
    if (skip || elapsed >= videoLen + 0.2 || (!playing && loading >= videoLen + 8) || loading >= videoLen + 35) finish()
  }

  function clearOverlay() {
    removeOverlay?.()
    removeOverlay = undefined
  }

  function finish() {
    if (finished) return
    finished = true
    videoProgress.visible = false
    videoEventsSystem.removeVideoEventsEntity(screen)
    engine.removeSystem(videoSystem)
    clearOverlay()
    done(playing && elapsed >= videoLen - 0.5)
    engine.removeEntity(screen)
    for (const e of props) engine.removeEntity(e)
  }
}

/** Fundido de entrada, zoom lento y fundido de salida, anclada abajo (para que el corte de la imagen no se vea) y a la derecha. */
function showOverlay(spec: VideoOverlay, time: () => number) {
  const root = engine.addEntity()
  // transparente desde el primer frame, así la textura se pide antes de que haga falta
  ReactEcsRenderer.addUiRenderer(root, render, { screenInset: 'none', zIndex: OVERLAY_Z })

  function render() {
    const t = time()
    const alpha = Math.max(0, Math.min(1, t / spec.fadeIn, (spec.seconds - t) / spec.fadeOut))
    const height = spec.height[0] + (spec.height[1] - spec.height[0]) * Math.min(1, t / spec.seconds)
    const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
    const screenAspect = canvas && canvas.height > 0 ? canvas.width / canvas.height : 16 / 9
    const width = (height * spec.aspect) / screenAspect
    return ReactEcs.createElement(
      UiEntity,
      { uiTransform: { positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%', overflow: 'hidden' } },
      ReactEcs.createElement(UiEntity, {
        uiTransform: {
          positionType: 'absolute',
          position: { right: 0, bottom: 0 },
          width: `${width * 100}%`,
          height: `${height * 100}%`
        },
        uiBackground: { textureMode: 'stretch', texture: { src: spec.src }, color: Color4.create(1, 1, 1, alpha) }
      })
    )
  }

  return () => {
    ReactEcsRenderer.removeUiRenderer(root)
    engine.removeEntity(root)
  }
}
