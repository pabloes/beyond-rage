import ReactEcs, { UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { engine, inputSystem, InputAction, PointerEventType } from '@dcl/sdk/ecs'
import { Color4 } from '@dcl/sdk/math'
import { getPlayer } from '@dcl/sdk/players'
import { gs } from './gameState'
import { fitNeonSize, screenWidth } from './hudTopPanel'
import { NeonColor, NeonText } from './neonText'

/** Pantalla «HOW TO PLAY» entre la intro del mapa y la partida (AR-104). */

const FADE_IN = 0.45
const FADE_OUT = 0.25
const INPUT_LOCK = 0.6
const CLOSE_KEYS = [InputAction.IA_POINTER, InputAction.IA_PRIMARY, InputAction.IA_JUMP]
const SYSTEM_NAME = 'controlsScreen'

const ui = { t: 0, alpha: 0, scale: 0.94, blink: 1, closing: false, outT: 0 }
let active = false

/**
 * Entra en la fase 'controls' (el juego queda congelado) y vuelve a 'playing' al cerrar.
 * El cierre espera a que se suelten click/E/space: así combat.ts (dispara al PET_UP
 * de una carga empezada en PET_DOWN) y hero.ts (salta en PET_DOWN) no ven ese input.
 */
export function showControlsScreen() {
  gs.phase = 'controls'
  Object.assign(ui, { t: 0, alpha: 0, scale: 0.94, blink: 1, closing: false, outT: 0 })
  if (!active) {
    active = true
    engine.addSystem(controlsScreenSystem, undefined, SYSTEM_NAME)
  }
}

function stop() {
  active = false
  engine.removeSystem(SYSTEM_NAME)
}

function controlsScreenSystem(dt: number) {
  if (gs.phase !== 'controls') return stop()
  ui.t += dt
  const k = Math.min(1, ui.t / FADE_IN)
  const ease = 1 - (1 - k) * (1 - k)
  ui.scale = 0.94 + 0.06 * ease
  ui.blink = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(ui.t * 5))

  if (!ui.closing) {
    ui.alpha = ease
    if (ui.t >= INPUT_LOCK && CLOSE_KEYS.some((key) => inputSystem.isTriggered(key, PointerEventType.PET_DOWN))) {
      ui.closing = true
    }
    return
  }
  ui.outT += dt
  ui.alpha = Math.max(0, 1 - ui.outT / FADE_OUT)
  if (ui.alpha <= 0 && !CLOSE_KEYS.some((key) => inputSystem.isPressed(key))) {
    gs.phase = 'playing'
    stop()
  }
}

// ── paleta neón ──
const c = (r: number, g: number, b: number, a = 1) => Color4.create(r, g, b, a * ui.alpha)
const CYAN = () => c(0.35, 0.9, 1)
const MAGENTA = () => c(1, 0.3, 1)
const GOLD = () => c(1, 0.82, 0.35)

const px = (n: number) => Math.round(n * ui.scale)

/** NeonText no admite alfa por color: el fundido va en la opacidad de su contenedor. */
function text(value: string, size: number, color: NeonColor, uiTransform?: UiTransformProps, maxWidth?: number) {
  return (
    <NeonText value={value} size={size} color={color} align={maxWidth ? 'center' : 'left'} wrap={!!maxWidth}
      maxWidth={maxWidth} uiTransform={{ flexShrink: 0, opacity: ui.alpha, ...uiTransform }} />
  )
}

function keycap(label: string, width: number) {
  return (
    <UiEntity key={label} uiTransform={{ width: px(width), height: px(56), flexShrink: 0, margin: { right: px(10) }, justifyContent: 'center', alignItems: 'center' }}
      uiBackground={{ textureMode: 'nine-slices', textureSlices: { top: 0.3, bottom: 0.3, left: 0.3, right: 0.3 },
        texture: { src: 'assets/images/ui/howto/keycap.png' }, color: c(1, 1, 1) }}>
      {text(label, px(24), 'white')}
    </UiEntity>
  )
}

type Row = { keys: [string, number][]; action: string; hint: string; color: NeonColor }
const ROWS: Row[] = [
  { keys: [['A', 56], ['D', 56]], action: 'MOVE', hint: 'Run left and right', color: 'cyan' },
  { keys: [['W', 56], ['SPACE', 120]], action: 'JUMP', hint: 'Hold for higher · tap again mid-air to double jump', color: 'cyan' },
  { keys: [['S', 56]], action: 'CROUCH', hint: 'Duck down · no shooting while crouched', color: 'cyan' },
  { keys: [['CLICK', 110], ['E', 56]], action: 'PULSE', hint: 'Tap to fire an energy pulse', color: 'magenta' },
  { keys: [['HOLD CLICK', 190]], action: 'CANNON', hint: 'Charge, then release · 3× damage', color: 'magenta' }
]

function controlRow(row: Row, width: number) {
  return (
    <UiEntity key={row.action} uiTransform={{ width: '100%', height: px(60), flexShrink: 0, flexDirection: 'row', alignItems: 'center' }}>
      <UiEntity uiTransform={{ width: px(250), height: '100%', flexShrink: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-end', margin: { right: px(14) } }}>
        {row.keys.map(([label, width]) => keycap(label, width))}
      </UiEntity>
      <UiEntity uiTransform={{ flexGrow: 1, flexShrink: 1, height: '100%', flexDirection: 'column', justifyContent: 'center' }}>
        {text(row.action, px(28), row.color)}
        {text(row.hint, fitNeonSize(row.hint, px(22), width), 'white', { opacity: 0.8 * ui.alpha })}
      </UiEntity>
    </UiEntity>
  )
}

/** userId del jugador local, perezoso: getPlayer() no lo tiene en los primeros frames. */
let localUserId = ''
function portraitBackground() {
  if (!localUserId) localUserId = getPlayer()?.userId ?? ''
  if (localUserId) return { textureMode: 'stretch', avatarTexture: { userId: localUserId }, color: c(1, 1, 1) } as const
  return { textureMode: 'stretch', texture: { src: 'assets/images/portraits/hero.png' }, color: c(1, 1, 1) } as const
}

function missionBlock(width: number) {
  return (
    <UiEntity uiTransform={{ width: '100%', flexGrow: 1, flexDirection: 'column', alignItems: 'center' }}>
      {/* marco Flux (centro oscuro al 19–81 %) con la foto del avatar encima */}
      <UiEntity uiTransform={{ width: px(130), height: px(130), flexShrink: 0, margin: { bottom: px(4) } }}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/howto/portrait.jpg' }, color: c(1, 1, 1) }}>
        <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '19%', bottom: '19%', left: '19%', right: '19%' } }}
          uiBackground={portraitBackground()} />
      </UiEntity>
      {text('MISSION', px(32), 'gold')}
      <UiEntity uiTransform={{ width: '60%', height: 3, flexShrink: 0, margin: { bottom: px(8) } }} uiBackground={{ color: GOLD() }} />
      {text('Clear the 3 zones of the castle hall, then defeat WOLX in the throne room.', px(22), 'white',
        { margin: { bottom: px(4) } }, width)}
      <UiEntity uiTransform={{ width: '100%', height: px(30), flexShrink: 0, flexDirection: 'row', justifyContent: 'center', alignItems: 'center' }}>
        {[0, 1, 2].map((i) => (
          <UiEntity key={i} uiTransform={{ width: px(28), height: px(28), flexShrink: 0, margin: { left: 4, right: 4 } }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/heart.png' }, color: c(1, 1, 1) }} />
        ))}
      </UiEntity>
      {text('Empty your health bar and you lose a heart, then fight on.', px(22), 'magenta', { margin: { top: px(4) } }, width)}
    </UiEntity>
  )
}

export function controlsScreen() {
  const fill = { positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%' } as const
  // anchos de las columnas en px, para ajustar el texto: panel (86 %) menos bordes (17 %)
  const content = screenWidth() * 0.86 * ui.scale * 0.83
  const actionWidth = content * 0.62 - px(264)
  const missionWidth = content * 0.38 - px(34) - 2
  return (
    <UiEntity uiTransform={fill}>
      <UiEntity uiTransform={fill} uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/intro/map_bg.png' }, color: c(0.4, 0.3, 0.55) }} />
      <UiEntity uiTransform={fill} uiBackground={{ color: c(0.025, 0.01, 0.06, 0.88) }} />
      <UiEntity uiTransform={{ ...fill, justifyContent: 'center', alignItems: 'center' }}>
        {/* panel Flux: el contenido va dentro del centro oscuro (bordes pintados ≈7 % lados, ≈12 % arriba/abajo) */}
        <UiEntity uiTransform={{ width: `${Math.round(86 * ui.scale)}%`, height: `${Math.round(92 * ui.scale)}%` }}
          uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/howto/panel.jpg' }, color: c(1, 1, 1) }}>
              <UiEntity uiTransform={{ positionType: 'absolute', position: { top: '12%', bottom: '12%', left: '8.5%', right: '8.5%' }, flexDirection: 'column', alignItems: 'center' }}>
                {text('HOW TO PLAY', px(64), 'cyan')}
                <UiEntity uiTransform={{ width: px(420), height: 4, flexShrink: 0, flexDirection: 'row', margin: { bottom: px(10) } }}>
                  <UiEntity uiTransform={{ width: '35%', height: '100%' }} uiBackground={{ color: MAGENTA() }} />
                  <UiEntity uiTransform={{ width: '30%', height: '100%' }} uiBackground={{ color: GOLD() }} />
                  <UiEntity uiTransform={{ width: '35%', height: '100%' }} uiBackground={{ color: MAGENTA() }} />
                </UiEntity>
                <UiEntity uiTransform={{ width: '100%', flexGrow: 1, flexShrink: 1, flexDirection: 'row' }}>
                  <UiEntity uiTransform={{ width: '62%', height: '100%', flexDirection: 'column', justifyContent: 'center' }}>
                    {ROWS.map((row) => controlRow(row, actionWidth))}
                  </UiEntity>
                  <UiEntity uiTransform={{ width: 2, height: '90%', flexShrink: 0, margin: { left: px(14), right: px(20) } }} uiBackground={{ color: c(0.35, 0.9, 1, 0.35) }} />
                  <UiEntity uiTransform={{ flexGrow: 1, flexShrink: 1, height: '100%', flexDirection: 'column', justifyContent: 'center' }}>
                    {missionBlock(missionWidth)}
                  </UiEntity>
                </UiEntity>
                {text('PRESS SPACE OR CLICK TO START', px(32), 'gold',
                  { margin: { top: px(8) }, opacity: ui.alpha * (ui.closing ? 1 : ui.blink) })}
              </UiEntity>
        </UiEntity>
      </UiEntity>
    </UiEntity>
  )
}
