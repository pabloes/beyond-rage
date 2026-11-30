import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { NeonText } from './neonText'

/** Estado de la barra de progreso de `playVideo`: lo escribe su sistema, lo lee esta UI. */
export const videoProgress = { elapsed: 0, duration: 0, visible: false }

const s = (n: number) => Math.round(n * 3) // misma escala que hud.tsx
// Hueco libre abajo: el chat del Explorer ocupa el 35 % izquierdo; a la derecha,
// la insignia de zeroxwork (right 16 + s(96)) más s(10) de margen.
const LEFT = '35%'
const RIGHT = 16 + s(96) + s(10)
const BOTTOM = 22
const BAR_H = 4
const TEXT = s(6)
const TRACK = Color4.create(1, 1, 1, 0.18)
const FILL = Color4.create(0.35, 0.9, 1, 0.95) // cian del héroe/UI (#59E6FF)

function clock(t: number) {
  const sec = Math.max(0, Math.floor(t))
  return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`
}

export function videoProgressUi() {
  const { elapsed, duration, visible } = videoProgress
  if (!visible || duration <= 0) return null
  const k = Math.min(1, elapsed / duration)
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { left: LEFT, right: RIGHT, bottom: BOTTOM }, height: TEXT, flexDirection: 'row', alignItems: 'center' }}>
      <UiEntity uiTransform={{ flexGrow: 1, height: BAR_H }} uiBackground={{ color: TRACK }}>
        <UiEntity uiTransform={{ width: `${k * 100}%`, height: '100%' }} uiBackground={{ color: FILL }} />
      </UiEntity>
      <NeonText value={`${clock(Math.min(elapsed, duration))} / ${clock(duration)}`} size={TEXT} color="cyan" uiTransform={{ margin: { left: s(4) }, flexShrink: 0 }} />
    </UiEntity>
  )
}
