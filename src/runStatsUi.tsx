import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { chosenLang, Lang } from './lang'
import { measureNeonText, NeonText } from './neonText'
import { leaderboardPanel } from './leaderboardUi'
import { accuracyPercent, coinMultiplier, currentScore, formatTime, runStats } from './runStats'

const FRAME = { textureMode: 'stretch', texture: { src: 'assets/images/pickups/buff-frame.png' } } as const

/** Ficha de combo en partida: va bajo las de power-ups, con su mismo tamaño. */
export function comboBadge() {
  if (runStats.combo < 2) return null
  return (
    <UiEntity key="combo" uiTransform={{ width: 290, height: 79, flexShrink: 0, flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}
      uiBackground={FRAME}>
      <NeonText value={`COMBO ${runStats.combo}`} size={26} color="magenta" />
      <NeonText value={`COINS ×${coinMultiplier()}`} size={17} color="cyan" />
    </UiEntity>
  )
}

export type StatLabels = { time: string; maxCombo: string; accuracy: string }

/** Rótulos de la puntuación (AR-210). La fuente neón no tiene letras polacas acentuadas ni «+». */
const SCORE_COPY: Record<Lang, { score: string; time: string; lives: string; continues: string }> = {
  es: { score: 'PUNTOS', time: 'BONUS TIEMPO', lives: 'BONUS VIDAS', continues: 'CONTINUES' },
  en: { score: 'SCORE', time: 'TIME BONUS', lives: 'LIVES BONUS', continues: 'CONTINUES' },
  pl: { score: 'PUNKTY', time: 'BONUS ZA CZAS', lives: 'BONUS ZA SERCA', continues: 'KONTYNUACJE' },
  pt: { score: 'PONTOS', time: 'BONUS DE TEMPO', lives: 'BONUS DE VIDAS', continues: 'CONTINUES' }
}

/** Marcador de la pantalla final: total en neón, desglose breve y tiempo/combo/precisión. `s` es la escala del HUD. */
export function runStatsPanel(labels: StatLabels, s: (n: number) => number) {
  const copy = SCORE_COPY[chosenLang() ?? 'en']
  const score = currentScore()
  const breakdown = `${copy.time} ${score.time} · ${copy.lives} ${score.lives} · ${copy.continues} ${runStats.continues}`
  const columns = [
    [labels.time, formatTime(runStats.time)],
    [labels.maxCombo, String(runStats.maxCombo)],
    [labels.accuracy, `${accuracyPercent()}%`]
  ]
  const half = Math.max(s(100), measureNeonText(breakdown, s(7)) / 2)
  return (
    <UiEntity uiTransform={{ flexShrink: 0, flexDirection: 'column', alignItems: 'center' }}>
      {leaderboardPanel(s, half)}
      <UiEntity uiTransform={{ height: s(22), flexShrink: 0, flexDirection: 'row', alignItems: 'center' }}>
        <NeonText value={`${copy.score} `} size={s(13)} />
        <NeonText value={String(score.total)} size={s(19)} color="magenta" />
      </UiEntity>
      <UiEntity uiTransform={{ height: s(11), flexShrink: 0, justifyContent: 'center', alignItems: 'center' }}>
        <NeonText value={breakdown} size={s(7)} color="cyan" />
      </UiEntity>
      <UiEntity uiTransform={{ width: s(200), height: s(34), flexShrink: 0, flexDirection: 'row', padding: { left: s(8), right: s(8) }, margin: { top: s(2), bottom: s(2) } }}
        uiBackground={FRAME}>
        {columns.map(([label, value]) => (
          <UiEntity key={label} uiTransform={{ height: '100%', flexGrow: 1, flexBasis: 0, flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
            <NeonText value={label} size={s(7)} />
            <NeonText value={value} size={s(13)} color="cyan" />
          </UiEntity>
        ))}
      </UiEntity>
    </UiEntity>
  )
}
