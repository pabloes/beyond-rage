import { engine, EngineInfo, UiCanvasInformation } from '@dcl/sdk/ecs'
import { Color4 } from '@dcl/sdk/math'
import ReactEcs, { ReactEcsRenderer, UiEntity } from '@dcl/sdk/react-ecs'
import { introUi } from './introMap'

/**
 * Rótulo del logo antes de la intro del mapa (AR-127).
 *
 * Va en un renderer de UI propio, por encima del HUD. El fundido es un tinte
 * negro sobre la textura (no alfa), así la imagen ya está pedida y cargada
 * mientras aún no se ve.
 */

const LOGO = 'assets/images/title-logo.png'
const ASPECT = 16 / 9 // 1280×720
const DUR = 2
const FADE_IN = 0.4
const FADE_OUT = 0.5
const ZOOM = 0.03
const PRELOAD = 0.35 // negro mínimo para que la textura llegue cargada
const MAX_WAIT = 8
const HANDOFF_FRAMES = 3 // el HUD ya está en negro debajo antes de retirar el rótulo

const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)

export function playTitleCard(done: () => void) {
  let waited = 0
  let t = -1 // <0: precarga en negro
  let handoff = -1
  introUi.black = 1

  const root = engine.addEntity()
  ReactEcsRenderer.addUiRenderer(root, render, { screenInset: 'none', zIndex: 100 })
  engine.addSystem(titleSystem)

  function titleSystem(dt: number) {
    if (handoff >= 0) {
      if (++handoff < HANDOFF_FRAMES) return
      engine.removeSystem(titleSystem)
      engine.removeEntity(root)
      return
    }
    if (t < 0) {
      waited += dt
      const info = EngineInfo.getOrNull(engine.RootEntity)
      const hidden = !info || info.sceneHidden
      if ((hidden || waited < PRELOAD) && waited < MAX_WAIT) return
      t = 0
      return
    }
    t += dt
    if (t < DUR) return
    handoff = 0
    done()
  }

  function render() {
    const shown = t < 0 || handoff >= 0 ? 0 : Math.min(clamp01(t / FADE_IN), clamp01((DUR - t) / FADE_OUT))
    const scale = 1 + ZOOM * clamp01(t / DUR)
    const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
    const aspect = canvas && canvas.height > 0 ? canvas.width / canvas.height : ASPECT
    // encaja el 16:9 entero en pantalla y lo agranda desde el centro
    const w = (aspect > ASPECT ? ASPECT / aspect : 1) * scale * 100
    const h = (aspect > ASPECT ? 1 : aspect / ASPECT) * scale * 100
    return ReactEcs.createElement(
      UiEntity,
      {
        uiTransform: { positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%', overflow: 'hidden' },
        uiBackground: { color: Color4.Black() }
      },
      ReactEcs.createElement(UiEntity, {
        uiTransform: {
          positionType: 'absolute',
          position: { left: `${(100 - w) / 2}%`, top: `${(100 - h) / 2}%` },
          width: `${w}%`,
          height: `${h}%`
        },
        uiBackground: { textureMode: 'stretch', texture: { src: LOGO }, color: Color4.create(shown, shown, shown, 1) }
      })
    )
  }
}
