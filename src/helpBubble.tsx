import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { engine, UiCanvasInformation } from '@dcl/sdk/ecs'
import { isMobile } from '@dcl/sdk/platform'
import { measureNeonText, NeonText } from './neonText'
import { princessShotAge } from './princessCinematic'

const TEXT = 'HELP!'
const POP = 0.25
/** Tail tip (bottom-left of the bubble) sits just above-right of the princess' head, which the
 *  shot frames at the horizontal centre and roughly 27% from the top. */
const TAIL_X = 0.54
const TAIL_Y = 0.21
const HEIGHT = 0.2

/** Ease-out-back: overshoots a little, then settles at 1. */
function pop(t: number) {
  const k = Math.min(1, t / POP) - 1
  return 1 + 2.7 * k * k * k + 1.7 * k * k
}

export function helpBubble() {
  const age = princessShotAge()
  const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
  if (age === undefined || canvas === null) return null
  // react-ecs lays out in a virtual 1920x1080 (1600x720 mobile) canvas scaled to fit the screen.
  const [vw, vh] = isMobile() ? [1600, 720] : [1920, 1080]
  const k = Math.min(canvas.width / vw, canvas.height / vh) || 1
  const w = canvas.width / k
  const h = canvas.height / k
  const height = h * HEIGHT * pop(age)
  const width = height * 1.35
  const size = (10 * width * 0.6) / measureNeonText(TEXT, 10)
  return (
    <UiEntity
      uiTransform={{
        positionType: 'absolute',
        position: { left: w * TAIL_X, top: h * TAIL_Y - height },
        width,
        height,
        justifyContent: 'center',
        alignItems: 'center',
        borderWidth: Math.max(2, height * 0.05),
        borderColor: Color4.Black(),
        borderRadius: height * 0.5
      }}
      uiBackground={{ color: Color4.White() }}
    >
      <NeonText value={TEXT} size={size} color="red" />
    </UiEntity>
  )
}
