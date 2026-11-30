import ReactEcs, { ReactEcsRenderer, UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { engine, UiCanvasInformation } from '@dcl/sdk/ecs'
import { getPlayer } from '@dcl/sdk/players'
import { openExternalUrl } from '~system/RestrictedActions'
import { gs, Speaker } from './gameState'
import { BUILD_VERSION, BUILD_TIME } from './version'
import { sfx } from './sfx'
import { chosenLang } from './lang'
import { chooseLang, retryCheckpoint } from './campaign'
import { introUi } from './introMap'
import { controlsScreen } from './controlsScreen'
import { hudTopPanel, screenWidth } from './hudTopPanel'
import { measureNeonText, NeonColor, neonLineHeight, NeonText } from './neonText'
import { offscreenArrow } from './offscreenArrow'
import { helpBubble } from './helpBubble'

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
let victoryHover = false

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

const GAUNTLETS_SHOP_URL = 'https://decentraland.org/marketplace/contracts/0x75e8860281572b0f401c8821140123874d37ccbf/items/0'
let gauntletsHover = false

/** Anuncio de los guanteletes a la derecha de la pantalla final (AR-175), por encima de la insignia. */
function gauntletsAd(spanish: boolean) {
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
      <NeonText value={spanish ? 'GUANTELETES GALÁCTICOS' : 'GALACTIC GAUNTLETS'} size={px(11)} color="gold" align="center" wrap maxWidth={inner}
        uiTransform={{ flexShrink: 0, margin: { top: px(2) } }} />
      <NeonText value={spanish ? 'A LA VENTA EN EL MARKETPLACE' : 'ON SALE AT THE MARKETPLACE'} size={px(8)} align="center" wrap maxWidth={inner}
        uiTransform={{ flexShrink: 0, margin: { top: px(4) } }} />
      <UiEntity uiTransform={{ width: '100%', height: px(20), flexShrink: 0, margin: { top: px(5) }, justifyContent: 'center', alignItems: 'center', borderWidth: 2, borderRadius: px(6), borderColor: GOLD }}>
        <NeonText value={spanish ? 'CONSEGUIR' : 'GET THEM'} size={px(12)} color={gauntletsHover ? 'white' : 'gold'} />
      </UiEntity>
    </UiEntity>
  )
}

/** Pantalla final (AR-100): ilustración a pantalla completa y rótulos sobre un degradado en el tercio inferior. */
function victoryScreen(spanish: boolean, playAgain: () => void) {
  // Degradado por bandas: UiBackground no tiene gradiente.
  const veil = [0.18, 0.36, 0.55, 0.72, 0.82]
  return (
    <UiEntity uiTransform={fill} uiBackground={{ color: rgba(0.03, 0.02, 0.05, 1) }}>
      <UiEntity uiTransform={fill}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ending/victory_story.jpg' }, uvs: coverUvs() }} />
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 0, left: 0 }, width: '100%', height: '46%', flexDirection: 'column' }}>
        {veil.map((a) => <UiEntity uiTransform={{ width: '100%', flexGrow: 1 }} uiBackground={{ color: rgba(0.02, 0.01, 0.03, a) }} />)}
      </UiEntity>
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: s(10), left: 0 }, width: '100%', flexDirection: 'column', alignItems: 'center' }}>
        {textRow('BEYOND RAGE', s(34), s(40), 'gold')}
        {textRow(spanish ? 'Wolx ya no espera solo.' : 'Wolx doesn’t have to wait alone anymore.', s(15), s(30))}
        <UiEntity uiTransform={{ width: s(180), height: 2, flexShrink: 0, margin: { top: s(5), bottom: s(5) } }}
          uiBackground={{ color: rgba(1, 0.82, 0.48, 0.55) }} />
        {textRow('GAME OVER 2026 · DECENTRALAND', s(10), s(14), 'white', { opacity: 0.5 })}
        <UiEntity
          uiTransform={{ width: s(200), height: s(28), flexShrink: 0, margin: { top: s(8) }, justifyContent: 'center', alignItems: 'center', borderWidth: 2, borderRadius: s(8), borderColor: GOLD }}
          uiBackground={{ color: victoryHover ? rgba(0.55, 0.36, 0.1, 0.95) : rgba(0.06, 0.03, 0.02, 0.72) }}
          onMouseEnter={() => { victoryHover = true }}
          onMouseLeave={() => { victoryHover = false }}
          onMouseDown={() => { victoryHover = false; sfx('click'); playAgain() }}>
          <NeonText value={spanish ? 'VOLVER AL INICIO' : 'PLAY AGAIN'} size={s(16)} color={victoryHover ? 'white' : 'gold'} />
        </UiEntity>
      </UiEntity>
      {gauntletsAd(spanish)}
    </UiEntity>
  )
}

/** Letra de la canción, en el borde inferior para no tapar la cara de la princesa y sin pisar la insignia. */
function endingLyric() {
  const maxWidth = screenWidth() - (s(96) + 32) * 2
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 18, left: 0 }, width: '100%', justifyContent: 'center' }}>
      <NeonText value={gs.lyric} size={s(16)} align="center" wrap maxWidth={maxWidth} />
    </UiEntity>
  )
}

function buildInfo() {
  const showingVideo = gs.phase === 'intro' || gs.phase === 'ending'
  return (
    <UiEntity uiTransform={fill}>
      {/* en esta capa para quedar por encima de la imagen superpuesta al vídeo */}
      {gs.phase === 'ending' && gs.lyric !== '' && endingLyric()}
      <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 18, right: 16 }, width: s(96), height: s(34), flexDirection: 'column' }}>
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
  // La etiqueta también se dibuja sobre la apertura, cuyo renderer usa zIndex 100.
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), buildInfo, { zIndex: 101 })
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), helpBubble)
}

function ui(playAgain: () => void) {
  const showingVideo = gs.phase === 'intro' || gs.phase === 'ending'
  const spanish = chosenLang() === 'es'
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

      {gs.phase === 'playing' && (
        <UiEntity uiTransform={{ positionType: 'absolute', position: { bottom: 18, left: 0 }, width: '100%', height: s(32.5), justifyContent: 'center' }}>
          <UiEntity uiTransform={{ width: s(218), height: '100%', flexShrink: 0 }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/controls-frame.png' } }} />
        </UiEntity>
      )}
      {gs.phase === 'intro' && introOverlay()}
      {gs.phase === 'controls' && controlsScreen()}

      {/* muerte */}
      {gs.phase === 'dead' && (
        <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute', justifyContent: 'center', alignItems: 'center', flexDirection: 'column' }}
          uiBackground={{ color: Color4.create(0, 0, 0, 0.75) }}>
          {textRow('YOU HAVE FALLEN', s(44), s(60), 'magenta')}
          {neonButton('RETRY', s(22), true, retryCheckpoint, { width: s(160), height: s(36), margin: { top: s(12) } })}
        </UiEntity>
      )}

      {gs.phase === 'langChoice' && (
        <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute', justifyContent: 'center', alignItems: 'center', flexDirection: 'column' }}
          uiBackground={{ color: Color4.create(0.05, 0, 0.1, 0.8) }}>
          {textRow('ELIGE IDIOMA · CHOOSE LANGUAGE', s(16), s(44), 'white', { margin: { top: s(6) }, opacity: 0.6 })}
          <UiEntity uiTransform={{ width: '90%', height: s(36), flexDirection: 'row', justifyContent: 'center', margin: { top: s(8) } }}>
            {neonButton('ESPAÑOL', s(18), chosenLang() === 'es', () => chooseLang('es'),
              { width: s(150), height: s(34), margin: { right: s(8) } })}
            {neonButton('ENGLISH', s(18), chosenLang() === 'en', () => chooseLang('en'), { width: s(150), height: s(34) })}
          </UiEntity>
        </UiEntity>
      )}

      {gs.phase === 'victory' && victoryScreen(spanish, playAgain)}
    </UiEntity>
  )
}
