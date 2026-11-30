import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { pastSideCameraEdge } from './camera'
import { enemies } from './enemies'

/** Aviso de enemigos fuera de plano por la izquierda (AR-133). */

/** Semiancho de cada modelo ya escalado: solo cuenta como fuera cuando no asoma nada. */
const HALF_WIDTH = { bat: 1, viper: 1.1, spitter: 1.2 }
const SIZE = 150
/** Separación del borde para librar la barra lateral del Explorer. */
const LEFT = 100
const SWAY = 10

export function offscreenArrow() {
  if (!enemies.some((e) => pastSideCameraEdge(e.x, -1, HALF_WIDTH[e.kind]))) return null
  const left = LEFT + Math.round(Math.sin(Date.now() / 180) * SWAY)
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '50%', left }, width: SIZE, height: SIZE, margin: { top: -SIZE / 2 } }}
      uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/arrow-left.png' } }} />
  )
}
