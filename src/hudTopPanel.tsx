import ReactEcs, { UiEntity } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { engine, UiCanvasInformation } from '@dcl/sdk/ecs'
import { isMobile } from '@dcl/sdk/platform'
import { measureNeonText, NeonText } from './neonText'
import { gs } from './gameState'
import { COMBAT, GOD_MODE } from './config'

/** Panel superior en partida: vida, vidas, monedas, power y enemigos. */

type Px = (n: number) => number
const rgba = (r: number, g: number, b: number, a = 1) => Color4.create(r, g, b, a)
const CRIMSON = rgba(1, 0.34, 0.4)
const PANEL_W = 654
const PANEL_INSET = 46
const BAR_W = PANEL_W - 2 * PANEL_INSET

/** Tamaño de NeonText que mete `value` en una sola línea de `maxWidth`, sin pasar de `size`. */
export function fitNeonSize(value: string, size: number, maxWidth: number) {
  return Math.min(size, (size * maxWidth) / Math.max(1, measureNeonText(value, size)))
}

/** Ancho de la pantalla en px virtuales (lienzo por defecto de react-ecs): NeonText ajusta línea en px. */
export function screenWidth() {
  const [w, h] = isMobile() ? [1600, 720] : [1920, 1080]
  const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
  if (!canvas || canvas.width <= 0 || canvas.height <= 0) return w
  const inset = canvas.screenInsetArea
  return (canvas.width - (inset?.left ?? 0) - (inset?.right ?? 0)) / Math.min(canvas.width / w, canvas.height / h)
}

/** Icono + número con ancho fijo (3 dígitos) para que los grupos no se junten ni bailen. */
function iconStat(s: Px, icon: string, value: string, color: 'cyan' | 'magenta') {
  return (
    <UiEntity uiTransform={{ width: s(32), height: '100%', flexShrink: 0, flexDirection: 'row', alignItems: 'center' }}>
      <UiEntity uiTransform={{ width: s(11), height: s(11), flexShrink: 0, margin: { right: s(3) } }}
        uiBackground={{ textureMode: 'stretch', texture: { src: icon } }} />
      <NeonText value={value} size={s(7.5)} color={color} />
    </UiEntity>
  )
}

export function hudTopPanel(s: Px) {
  const lifeLost = gs.lifeLostT > 0
  const lives = String(gs.lives)
  const enemies = `${gs.kills}/${gs.totalSpawned}`
  const lowHp = gs.hp <= 2
  const health = Math.max(0, Math.min(1, gs.hp / gs.maxHp))
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 64, left: 0 }, width: '100%', flexDirection: 'column', alignItems: 'center' }}>
      <UiEntity uiTransform={{ width: PANEL_W, height: 114, flexShrink: 0 }}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/health-frame.png' } }}>
        {/* El relleno se alinea con la ranura del marco. */}
        {health > 0 && (
          <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 28, left: PANEL_INSET }, width: Math.round(BAR_W * health), height: 20 }}
            uiBackground={{ color: lowHp ? CRIMSON : rgba(1, 0.64, 0.24) }}>
            <UiEntity uiTransform={{ width: '100%', height: 3 }}
              uiBackground={{ color: lowHp ? rgba(1, 0.68, 0.69) : rgba(1, 0.88, 0.58) }} />
          </UiEntity>
        )}
        <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 51, left: PANEL_INSET }, width: BAR_W, height: 53,
          flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <UiEntity uiTransform={{ height: '100%', flexDirection: 'row', alignItems: 'center' }}>
            <UiEntity uiTransform={{ width: s(23), height: '100%', flexShrink: 0, alignItems: 'center', margin: { right: s(2) } }}>
              <NeonText value="LIVES" size={s(7.5)} uiTransform={{ opacity: 0.75 }} />
            </UiEntity>
            <UiEntity uiTransform={{ width: s(7 * lives.length), height: '100%', flexShrink: 0, alignItems: 'center' }}>
              <NeonText value={lives} size={s(11)} color={lifeLost || gs.lives <= 0 ? 'red' : 'white'} />
            </UiEntity>
            {lifeLost && (
              <UiEntity uiTransform={{ width: s(40), height: '100%', flexShrink: 0, alignItems: 'center', margin: { left: s(3) } }}>
                <NeonText value="LIFE LOST" size={s(7)} color="red" />
              </UiEntity>
            )}
          </UiEntity>
          <UiEntity uiTransform={{ height: '100%', flexDirection: 'row', alignItems: 'center' }}>
            {iconStat(s, 'assets/images/ui/coin-icon.png', String(gs.coins), 'cyan')}
            <UiEntity uiTransform={{ width: s(10), flexShrink: 0 }} />
            {iconStat(s, 'assets/images/ui/power-icon.png', String(gs.powerLevel), 'magenta')}
          </UiEntity>
          {gs.objective === '' && (
            <UiEntity uiTransform={{ height: '100%', flexDirection: 'row', alignItems: 'center' }}>
              <UiEntity uiTransform={{ width: s(GOD_MODE ? 90 : 42), height: '100%', flexShrink: 0, justifyContent: 'flex-end', alignItems: 'center' }}>
                <NeonText value={GOD_MODE ? 'GOD MODE · ENEMIES' : 'ENEMIES'} size={s(7.5)} uiTransform={{ opacity: 0.75 }} />
              </UiEntity>
              <UiEntity uiTransform={{ width: s(7 * enemies.length), height: '100%', flexShrink: 0, justifyContent: 'flex-end', alignItems: 'center', margin: { left: s(2) } }}>
                <NeonText value={enemies} size={s(11)} />
              </UiEntity>
            </UiEntity>
          )}
        </UiEntity>
      </UiEntity>
      {/* corazones bajo el panel (AR-115); altura fija para que la barra de carga no salte al perder vidas */}
      <UiEntity uiTransform={{ height: s(26), flexShrink: 0, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', margin: { top: 6 } }}>
        {Array.from({ length: Math.max(0, gs.lives) }, (_, i) => (
          <UiEntity key={i} uiTransform={{ width: s(22), height: s(22), flexShrink: 0, margin: { left: s(2), right: s(2) } }}
            uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/life-heart.png' } }} />
        ))}
      </UiEntity>
      {/* fuera del panel: barra de carga del cañón (hueco fijo) */}
      <UiEntity uiTransform={{ width: 320, height: 30, flexShrink: 0, margin: { top: 6 } }}
        uiBackground={gs.charging ? { textureMode: 'stretch', texture: { src: 'assets/images/fx/meter-frame.png' } } : undefined}>
        {gs.charging && (
          <UiEntity uiTransform={{ width: 276 * Math.min(1, gs.charge / COMBAT.chargeMin), height: 12,
            position: { top: 9, left: 22 }, positionType: 'absolute' }}
            uiBackground={{ color: gs.charge >= COMBAT.chargeMin ? CRIMSON : rgba(1, 0.64, 0.24) }} />
        )}
      </UiEntity>
    </UiEntity>
  )
}
