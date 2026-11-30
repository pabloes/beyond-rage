import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { chosenLang, Lang } from './lang'
import { measureNeonText, NeonText } from './neonText'
import { screenWidth } from './hudTopPanel'
import { leaderboard } from './statsClient'

/** La fuente neón no tiene letras polacas acentuadas ni «+». */
const TITLE: Record<Lang, string> = { es: 'RANKING TOP 10', en: 'TOP 10 PLAYERS', pl: 'RANKING TOP 10', pt: 'TOP 10 JOGADORES' }
const CYAN = Color4.create(0.35, 0.9, 1, 1)
const MAGENTA = Color4.create(1, 0.3, 1, 1)

function fit(text: string, size: number, maxWidth: number) {
  let t = text
  while (t.length > 1 && measureNeonText(t, size) > maxWidth) t = t.slice(0, -1)
  return t === text ? t : `${t.slice(0, -1)}.`
}

/**
 * Top 10 de la pantalla final (AR-212), a la izquierda del marcador: se coloca en absoluto contra su borde.
 * `half` es la mitad del ancho del marcador; si no queda sitio en pantalla, no se muestra.
 */
export function leaderboardPanel(s: (n: number) => number, half: number) {
  const rows = leaderboard.rows
  if (!rows) return null
  const width = Math.min(s(120), Math.floor(screenWidth() / 2 - half - s(8) - 16))
  if (width < s(70)) return null
  const px = (n: number) => Math.round((s(n) * width) / s(120))
  const size = px(8)
  const inner = width - px(6) * 2 - 4
  const rankW = measureNeonText('10', size) + px(4)
  const pointsW = Math.max(...rows.map((r) => measureNeonText(String(r.points), size))) + px(2)
  const nameW = inner - rankW - pointsW
  return (
    <UiEntity
      uiTransform={{ positionType: 'absolute', position: { right: '100%', bottom: 0 }, margin: { right: s(8) }, width, flexDirection: 'column', alignItems: 'center', padding: px(6), borderWidth: 2, borderRadius: px(8), borderColor: CYAN }}
      uiBackground={{ color: Color4.create(0.02, 0.01, 0.04, 0.82) }}>
      <NeonText value={TITLE[chosenLang() ?? 'en']} size={px(10)} color="cyan" uiTransform={{ flexShrink: 0, margin: { bottom: px(3) } }} />
      {rows.map((r) => {
        const mine = r.userId === leaderboard.localId
        const color = mine ? 'magenta' : 'white'
        return (
          <UiEntity key={`${r.rank}`} uiTransform={{ width: inner, flexShrink: 0, flexDirection: 'row', alignItems: 'center', padding: { top: px(1), bottom: px(1) }, borderWidth: mine ? 1 : 0, borderRadius: px(3), borderColor: MAGENTA }}>
            <UiEntity uiTransform={{ width: rankW, flexShrink: 0 }}>
              <NeonText value={String(r.rank)} size={size} color="cyan" />
            </UiEntity>
            <UiEntity uiTransform={{ width: nameW, flexShrink: 0 }}>
              <NeonText value={fit(r.name, size, nameW - px(2))} size={size} color={color} />
            </UiEntity>
            <UiEntity uiTransform={{ width: pointsW, flexShrink: 0, justifyContent: 'flex-end' }}>
              <NeonText value={String(r.points)} size={size} color={mine ? 'magenta' : 'gold'} />
            </UiEntity>
          </UiEntity>
        )
      })}
    </UiEntity>
  )
}
