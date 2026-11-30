import ReactEcs, { ReactEcsRenderer, UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { engine, UiCanvasInformation } from '@dcl/sdk/ecs'
import { getPlayer } from '@dcl/sdk/players'
import { isMobile } from '@dcl/sdk/platform'
import { openExternalUrl } from '~system/RestrictedActions'
import { gs, Speaker } from './gameState'
import { BUILD_VERSION, BUILD_TIME } from './version'
import { sfx } from './sfx'
import { chosenLang, Lang, REPLAY_ENDING_LABEL } from './lang'
import { replayEnding } from './campaign'
import { continueInputSystem, continueScreen } from './continueScreen'
import { introUi } from './introMap'
import { controlsScreen } from './controlsScreen'
import { hudTopPanel, screenWidth } from './hudTopPanel'
import { measureNeonText, NeonColor, neonLineHeight, NeonText } from './neonText'
import { offscreenArrow } from './offscreenArrow'
import { helpBubble } from './helpBubble'
import { heroBuffs } from './hero'
import { BUFFS, BuffKind } from './config'
import { comboBadge, runStatsPanel } from './runStatsUi'

/** Escala única de textos y layout del HUD (AR-96): ajustar aquí. */
const UI_SCALE = 3
const s = (n: number) => Math.round(n * UI_SCALE)

const fill = { positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%' } as const
const rgba = (r: number, g: number, b: number, a: number) => Color4.create(r, g, b, a)
const BUTTON_RED = rgba(0.98, 0.17, 0.33, 1)

/** Nombre y color de cada hablante; retrato en assets/images/portraits/<speaker>.png (AR-79). */
const SPEAKERS: Record<Exclude<Speaker, ''>, { name: string; color: NeonColor }> = {
  princess: { name: 'PRINCESS', color: 'cyan' },
  hero: { name: 'HERO', color: 'gold' },
  wolx: { name: 'WOLX', color: 'red' },
  child: { name: 'CHILD', color: 'white' } // la fuente no tiene atlas verde
}

/** userId del jugador local, resuelto perezosamente (getPlayer() no lo tiene en los primeros frames). */
let localUserId = ''
function portraitBackground(speaker: Exclude<Speaker, ''>) {
  if (speaker === 'hero') {
    if (!localUserId) localUserId = getPlayer()?.userId ?? ''
    if (localUserId) return { textureMode: 'stretch', avatarTexture: { userId: localUserId } } as const
  }
  return { textureMode: 'stretch', texture: { src: `assets/images/portraits/${speaker}.png` } } as const
}

function wrappedLineCount(text: string, size: number, maxWidth: number) {
  let lines = 1
  let current = ''
  for (const word of text.split(' ')) {
    const candidate = current ? `${current} ${word}` : word
    if (current && measureNeonText(candidate, size) > maxWidth) {
      lines++
      current = word
    } else current = candidate
  }
  return lines
}

function dialogueBox(speaker: Exclude<Speaker, ''>) {
  const { name, color } = SPEAKERS[speaker]
  // ancho de la caja menos padding, retrato y separación
  const textWidth = screenWidth() * 0.8 - s(7) * 2 - s(80) - s(8)
  let size = s(22)
  while (size > s(14) && wrappedLineCount(gs.subtitle, size, textWidth) * neonLineHeight(size) > s(72)) size -= 2
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '35%', left: '10%' }, width: '80%', height: s(106), flexDirection: 'row', alignItems: 'center', padding: s(7) }}
      uiBackground={{ color: rgba(0, 0, 0, 0.7) }}>
      <UiEntity uiTransform={{ width: s(80), height: s(80), flexShrink: 0 }}
        uiBackground={portraitBackground(speaker)} />
      <UiEntity uiTransform={{ flexGrow: 1, flexShrink: 1, height: s(92), flexDirection: 'column', margin: { left: s(8) } }}>
        <UiEntity uiTransform={{ width: '100%', height: s(20), flexShrink: 0, alignItems: 'center' }}>
          <NeonText value={name} size={s(16)} color={color} />
        </UiEntity>
        <UiEntity uiTransform={{ width: '100%', height: s(72), alignItems: 'flex-start' }}>
          <NeonText value={gs.subtitle} size={size} color={color} wrap maxWidth={textWidth} />
        </UiEntity>
      </UiEntity>
    </UiEntity>
  )
}

/** Línea de texto centrada en una franja de ancho completo y alto fijo. */
function textRow(value: string, size: number, height: number, color: NeonColor = 'white', uiTransform?: UiTransformProps) {
  return (
    <UiEntity uiTransform={{ width: '100%', height, flexShrink: 0, justifyContent: 'center', alignItems: 'center', ...uiTransform }}>
      <NeonText value={value} size={size} color={color} />
    </UiEntity>
  )
}

function neonButton(value: string, size: number, selected: boolean, onMouseDown: () => void, uiTransform: UiTransformProps) {
  return (
    <UiEntity uiTransform={{ ...uiTransform, flexShrink: 0, justifyContent: 'center', alignItems: 'center', borderWidth: 2, borderColor: BUTTON_RED }}
      uiBackground={{ color: selected ? BUTTON_RED : rgba(0.05, 0.02, 0.04, 0.95) }}
      onMouseDown={() => { sfx('click'); onMouseDown() }}>
      <NeonText value={value} size={size} color={selected ? 'white' : 'red'} />
    </UiEntity>
  )
}

const BUFF_LABELS: Record<BuffKind, { name: string; color: NeonColor; bar: Color4 }> = {
  shield: { name: 'SHIELD', color: 'cyan', bar: rgba(0.35, 0.9, 1, 1) },
  triple: { name: 'TRIPLE PULSE', color: 'magenta', bar: rgba(1, 0.3, 1, 1) }
}

/** Power-ups activos con su tiempo restante (AR-185) y combo (AR-187), arriba a la derecha: libre del panel y de los botones táctiles. */
function buffPanel() {
  const active = (Object.keys(BUFF_LABELS) as BuffKind[]).filter((kind) => heroBuffs[kind] > 0)
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 64, right: 32 }, width: 290, flexDirection: 'column' }}>
      {active.map((kind) => {
        const { name, color, bar } = BUFF_LABELS[kind]
        // Como mucho 3 fichas con la del combo (64 + 2 × 83 + 79): acaban sobre el botón FIRE del lienzo móvil (y = 316)
        return (
          <UiEntity key={kind} uiTransform={{ width: 290, height: 79, flexShrink: 0, flexDirection: 'row', alignItems: 'center', padding: { left: 18, right: 18 }, margin: { bottom: 4 } }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/pickups/buff-frame.png' } }}>
            <UiEntity uiTransform={{ width: 52, height: 52, flexShrink: 0, margin: { right: 10 } }}
              uiBackground={{ textureMode: 'stretch', texture: { src: `assets/images/pickups/${kind}.png` } }} />
            <UiEntity uiTransform={{ width: 192, flexShrink: 0, flexDirection: 'column' }}>
              <NeonText value={`${name} ${Math.ceil(heroBuffs[kind])}S`} size={18} color={color} />
              <UiEntity uiTransform={{ width: 192 * Math.min(1, heroBuffs[kind] / BUFFS[kind].duration), height: 8, flexShrink: 0, margin: { top: 4 } }}
                uiBackground={{ color: bar }} />
            </UiEntity>
          </UiEntity>
        )
      })}
      {comboBadge()}
    </UiEntity>
  )
}

/** Rótulos y fundidos de la cinemática de apertura (estado en introMap.ts). */
function introOverlay() {
  const u = introUi
  return (
    <UiEntity uiTransform={fill}>
      {u.title > 0.01 && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '6%', left: 0 }, width: '100%', flexDirection: 'column', alignItems: 'center', opacity: u.title }}>
          {textRow('BEYOND RAGE', s(34), s(44), 'cyan')}
          {textRow('FOUR STAGES DOWN. ONE LEFT.', s(20), s(28))}
        </UiEntity>
      )}
      {u.flash > 0.01 && <UiEntity uiTransform={fill} uiBackground={{ color: rgba(1, 1, 1, 0.75 * u.flash) }} />}
      {/* montados desde el principio (alfa 0) para que las texturas ya estén cargadas al entrar */}
      <UiEntity uiTransform={{ ...fill, justifyContent: 'center', alignItems: 'center' }}>
        <UiEntity uiTransform={{ width: 1600, height: 700, flexShrink: 0 }}
          uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/final_stage_shadow.png' }, color: rgba(1, 1, 1, u.final) }} />
      </UiEntity>
      {/* rótulo minimalista en blanco, misma tipografía que los controles */}
      <UiEntity uiTransform={{ ...fill, justifyContent: 'center', alignItems: 'center', flexDirection: 'column', opacity: u.final }}>
        {textRow('FINAL STAGE', s(64), s(84))}
        {textRow('THE CASTLE', s(28), s(40))}
      </UiEntity>
      {u.black > 0.01 && <UiEntity uiTransform={fill} uiBackground={{ color: rgba(0, 0, 0, u.black) }} />}
    </UiEntity>
  )
}

const GOLD = rgba(1, 0.82, 0.48, 1)
const VICTORY_ART_ASPECT = 16 / 9 // assets/images/ending/victory_story.jpg (1600x900)
/** Rótulo del botón de la pantalla final bajo el puntero. */
let victoryHover = ''

/** UVs (BL, TL, TR, BR) que recortan la ilustración centrada para cubrir el lienzo sin deformarla. */
function coverUvs(): number[] {
  const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
  const aspect = canvas && canvas.height > 0 ? canvas.width / canvas.height : VICTORY_ART_ASPECT
  if (aspect > VICTORY_ART_ASPECT) {
    const m = (1 - VICTORY_ART_ASPECT / aspect) / 2
    return [0, m, 0, 1 - m, 1, 1 - m, 1, m]
  }
  const m = (1 - aspect / VICTORY_ART_ASPECT) / 2
  return [m, 0, m, 1, 1 - m, 1, 1 - m, 0]
}

/** Textos del HUD que siguen el idioma elegido al arrancar. */
const COPY = {
  es: {
    farewell: 'Wolx ya no espera solo.', playAgain: 'VOLVER AL INICIO',
    time: 'TIEMPO', maxCombo: 'COMBO MÁXIMO', accuracy: 'PRECISIÓN',
    gauntlets: 'GUANTELETES GALÁCTICOS', onSale: 'A LA VENTA EN EL MARKETPLACE', getThem: 'CONSEGUIR'
  },
  en: {
    farewell: 'Wolx doesn’t have to wait alone anymore.', playAgain: 'PLAY AGAIN',
    time: 'TIME', maxCombo: 'MAX COMBO', accuracy: 'ACCURACY',
    gauntlets: 'GALACTIC GAUNTLETS', onSale: 'ON SALE AT THE MARKETPLACE', getThem: 'GET THEM'
  },
  pl: {
    farewell: 'Wolx nie musi już czekać sam.', playAgain: 'ZAGRAJ PONOWNIE',
    // la fuente no tiene Ś ni Ć: se evita «CELNOŚĆ»
    time: 'CZAS', maxCombo: 'MAKS. COMBO', accuracy: 'TRAFIENIA',
    gauntlets: 'GALAKTYCZNE RĘKAWICE', onSale: 'DOSTĘPNE NA MARKETPLACE', getThem: 'ZDOBĄDŹ'
  },
  pt: {
    farewell: 'Wolx não precisa mais esperar sozinho.', playAgain: 'JOGAR DE NOVO',
    time: 'TEMPO', maxCombo: 'COMBO MÁXIMO', accuracy: 'PRECISÃO',
    gauntlets: 'MANOPLAS GALÁCTICAS', onSale: 'À VENDA NO MARKETPLACE', getThem: 'CONSEGUIR'
  }
} satisfies Record<Lang, Record<string, string>>
type Copy = (typeof COPY)[Lang]

const GAUNTLETS_SHOP_URL = 'https://decentraland.org/marketplace/contracts/0x75e8860281572b0f401c8821140123874d37ccbf/items/0'
let gauntletsHover = false

/** Anuncio de los guanteletes a la derecha de la pantalla final (AR-175), por encima de la insignia. */
function gauntletsAd(copy: Copy) {
  // s(145) reserva la mitad del rótulo central más ancho (la frase en inglés); si no cabe, todo encoge.
  const width = Math.min(s(110), Math.floor(screenWidth() / 2 - s(145) - 16))
  const px = (n: number) => Math.round((s(n) * width) / s(110))
  const inner = width - px(5) * 2 - 4
  return (
    <UiEntity
      uiTransform={{ positionType: 'absolute', position: { bottom: 18 + s(34) + s(8), right: 16 }, width, flexDirection: 'column', alignItems: 'center', padding: px(5), borderWidth: 2, borderRadius: px(8), borderColor: GOLD }}
      uiBackground={{ color: gauntletsHover ? rgba(0.55, 0.36, 0.1, 0.95) : rgba(0.06, 0.03, 0.02, 0.72) }}
      onMouseEnter={() => { gauntletsHover = true }}
      onMouseLeave={() => { gauntletsHover = false }}
      onMouseDown={() => { gauntletsHover = false; sfx('click'); void openExternalUrl({ url: GAUNTLETS_SHOP_URL }) }}>
      <UiEntity uiTransform={{ width: inner, height: inner / 2, flexShrink: 0 }}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/fx/fist_cannon_R.png' } }} />
      <NeonText value={copy.gauntlets} size={px(11)} color="gold" align="center" wrap maxWidth={inner}
        uiTransform={{ flexShrink: 0, margin: { top: px(2) } }} />
      <NeonText value={copy.onSale} size={px(8)} align="center" wrap maxWidth={inner}
        uiTransform={{ flexShrink: 0, margin: { top: px(4) } }} />
      <UiEntity uiTransform={{ width: '100%', height: px(20), flexShrink: 0, margin: { top: px(5) }, justifyContent: 'center', alignItems: 'center', borderWidth: 2, borderRadius: px(6), borderColor: GOLD }}>
        <NeonText value={copy.getThem} size={px(12)} color={gauntletsHover ? 'white' : 'gold'} />
      </UiEntity>
    </UiEntity>
  )
}

/** Botón de la pantalla final. La insignia de la esquina está a su altura: en pantallas estrechas encogen. */
function victoryButton(label: string, onClick: () => void, icon?: string) {
  const width = Math.min(s(130), Math.floor(screenWidth() / 2) - s(96) - 16 - s(4))
  const px = (n: number) => (s(n) * width) / s(130)
  const iconSize = icon ? Math.round(px(20)) : 0
  const iconGap = icon ? Math.round(px(4)) : 0
  // el rótulo encoge si no cabe junto al icono (polaco)
  const textRoom = width - px(8) - iconSize - iconGap
  const size = Math.floor(px(12) * Math.min(1, textRoom / measureNeonText(label, px(12))))
  const hover = victoryHover === label
  return (
    <UiEntity
      uiTransform={{ width, height: s(28), flexShrink: 0, margin: { left: s(2), right: s(2) }, justifyContent: 'center', alignItems: 'center', borderWidth: 2, borderRadius: s(8), borderColor: GOLD }}
      uiBackground={{ color: hover ? rgba(0.55, 0.36, 0.1, 0.95) : rgba(0.06, 0.03, 0.02, 0.72) }}
      onMouseEnter={() => { victoryHover = label }}
      onMouseLeave={() => { if (victoryHover === label) victoryHover = '' }}
      onMouseDown={() => { victoryHover = ''; sfx('click'); onClick() }}>
      {icon && (
        <UiEntity uiTransform={{ width: iconSize, height: iconSize, flexShrink: 0, margin: { right: iconGap } }}
          uiBackground={{ textureMode: 'stretch', texture: { src: icon } }} />
      )}
      <NeonText value={label} size={size} color={hover ? 'white' : 'gold'} />
    </UiEntity>
  )
}

/** Pantalla final (AR-100): ilustración a pantalla completa y rótulos sobre un degradado en el tercio inferior. */
function victoryScreen(lang: Lang, playAgain: () => void) {
  const copy = COPY[lang]
  // Degradado por bandas: UiBackground no tiene gradiente.
  const veil = [0.18, 0.36, 0.55, 0.72, 0.82]
  return (
    <UiEntity uiTransform={fill} uiBackground={{ color: rgba(0.03, 0.02, 0.05, 1) }}>
      <UiEntity uiTransform={fill}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ending/victory_story.jpg' }, uvs: coverUvs() }} />
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 0, left: 0 }, width: '100%', height: '46%', flexDirection: 'column' }}>
        {veil.map((a) => <UiEntity uiTransform={{ width: '100%', flexGrow: 1 }} uiBackground={{ color: rgba(0.02, 0.01, 0.03, a) }} />)}
      </UiEntity>
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: s(6), left: 0 }, width: '100%', flexDirection: 'column', alignItems: 'center' }}>
        {textRow('BEYOND RAGE', s(34), s(32), 'gold')}
        {textRow(copy.farewell, s(15), s(22))}
        {runStatsPanel(copy, s)}
        {textRow('GAME OVER 2026 · DECENTRALAND', s(10), s(12), 'white', { opacity: 0.5 })}
        <UiEntity uiTransform={{ height: s(28), flexShrink: 0, flexDirection: 'row', margin: { top: s(4) } }}>
          {victoryButton(copy.playAgain, playAgain)}
          {victoryButton(REPLAY_ENDING_LABEL[lang], replayEnding, 'assets/images/ui/replay-video-icon.png')}
        </UiEntity>
      </UiEntity>
      {gauntletsAd(copy)}
    </UiEntity>
  )
}

function buildInfo() {
  const showingVideo = gs.phase === 'intro' || gs.phase === 'ending'
  // en partida móvil la esquina es del botón de salto: la insignia pasa al centro
  const right = isMobile() && gs.phase === 'playing' ? (screenWidth() - s(96)) / 2 : 16
  return (
    <UiEntity uiTransform={fill}>
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 18, right }, width: s(96), height: s(34), flexDirection: 'column' }}>
        <UiEntity uiTransform={{ width: '100%', height: s(24), flexShrink: 0 }}
          uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/zeroxwork-badge.png' } }}
          onMouseDown={() => { void openExternalUrl({ url: 'https://zeroxwork.com/member/pablo' }) }} />
        {!showingVideo && (
          <UiEntity uiTransform={{ width: '100%', height: s(8), flexShrink: 0, margin: { top: s(2) }, justifyContent: 'flex-end', alignItems: 'flex-end', opacity: 0.8 }}>
            <NeonText value={`${BUILD_VERSION} · ${BUILD_TIME}`} size={s(6)} />
          </UiEntity>
        )}
      </UiEntity>
    </UiEntity>
  )
}

export function setupHud(playAgain: () => void) {
  ReactEcsRenderer.setUiRenderer(() => ui(playAgain))
  engine.addSystem(continueInputSystem)
  // La etiqueta también se dibuja sobre la apertura, cuyo renderer usa zIndex 100.
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), buildInfo, { zIndex: 101 })
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), helpBubble)
  // sin márgenes seguros, como el vídeo, y por encima de su imagen superpuesta
}

function ui(playAgain: () => void) {
  const showingVideo = gs.phase === 'intro' || gs.phase === 'ending'
  return (
    <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute' }}>
      {/* flash rojo al recibir daño */}
      {gs.hurtFlash > 0 && (
        <UiEntity
          uiTransform={{ width: '100%', height: '100%', positionType: 'absolute' }}
          uiBackground={{ color: Color4.create(1, 0, 0, Math.min(0.35, gs.hurtFlash)) }}
        />
      )}

      {/* HUD de juego (AR-109): panel centrado arriba, bajo el badge de notificaciones.
          Nunca arriba-izquierda: ahí van minimapa, chat y barra lateral del Explorer. */}
      {gs.phase === 'playing' && hudTopPanel(s)}
      {gs.phase === 'playing' && offscreenArrow()}
      {gs.phase === 'playing' && buffPanel()}

      {/* barra de vida de Wolx */}
      {gs.bossActive && gs.phase === 'playing' && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 124, left: 0 }, width: '100%', flexDirection: 'column', alignItems: 'center' }}>
          {textRow('WOLX', s(15), s(18), 'red')}
          <UiEntity uiTransform={{ width: 760, height: 42, flexShrink: 0 }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/fx/meter-frame.png' } }}>
            <UiEntity uiTransform={{ width: 654 * Math.max(0, Math.min(1, gs.bossHp / gs.bossMaxHp)), height: 18,
              position: { top: 12, left: 53 }, positionType: 'absolute' }}
              uiBackground={{ color: gs.bossHp > gs.bossMaxHp * 0.5 ? Color4.create(1, 0.25, 0.35, 1) : Color4.create(1, 0.55, 0.15, 1) }} />
          </UiEntity>
        </UiEntity>
      )}

      {/* subtítulo grande (rugido de Wolx, la voz de la princesa) */}
      {gs.subtitle !== '' && !showingVideo && gs.phase !== 'controls' && gs.subtitleSpeaker !== '' && dialogueBox(gs.subtitleSpeaker)}
      {gs.subtitle !== '' && !showingVideo && gs.phase !== 'controls' && gs.subtitleSpeaker === '' && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '35%', left: 0 }, width: '100%', height: s(64), justifyContent: 'center', alignItems: 'center' }}>
          <NeonText value={gs.subtitle} size={s(26)} align="center" wrap maxWidth={screenWidth() * 0.9} />
        </UiEntity>
      )}

      {/* rótulo gráfico de la fase 2 de Wolx (el texto va dentro de la imagen) */}
      {gs.enragedBannerT > 0 && !showingVideo && gs.phase !== 'controls' && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '30%', left: 0 }, width: '100%', height: s(140), justifyContent: 'center', alignItems: 'center' }}>
          <UiEntity uiTransform={{ width: s(340), height: s(70), flexShrink: 0 }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/wolx_enraged.png' } }} />
        </UiEntity>
      )}

      {/* ayuda de teclado: en móvil mandan los botones de mobileControls.tsx */}
      {gs.phase === 'playing' && !isMobile() && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 18, left: 0 }, width: '100%', height: s(32.5), justifyContent: 'center' }}>
          <UiEntity uiTransform={{ width: s(218), height: '100%', flexShrink: 0 }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/controls-frame.png' } }} />
        </UiEntity>
      )}
      {gs.phase === 'intro' && introOverlay()}
      {gs.phase === 'controls' && controlsScreen()}

      {/* sin vidas: insert coin (AR-205) */}
      {gs.phase === 'dead' && continueScreen(s, neonButton)}

      {gs.phase === 'victory' && victoryScreen(chosenLang() ?? 'en', playAgain)}
    </UiEntity>
  )
}
