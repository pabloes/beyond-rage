import ReactEcs, { ReactEcsRenderer, UiEntity, Label, Button } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { gs } from './gameState'
import { BUILD_VERSION, BUILD_TIME } from './version'
import { COMBAT, GOD_MODE } from './config'
import { retry } from './player'

const CYAN = Color4.create(0.35, 0.9, 1, 1)
const MAGENTA = Color4.create(1, 0.3, 1, 1)

export function setupHud() {
  ReactEcsRenderer.setUiRenderer(ui)
}

function ui() {
  return (
    <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute' }}>
      {/* flash rojo al recibir daño */}
      {gs.hurtFlash > 0 && (
        <UiEntity
          uiTransform={{ width: '100%', height: '100%', positionType: 'absolute' }}
          uiBackground={{ color: Color4.create(1, 0, 0, Math.min(0.35, gs.hurtFlash)) }}
        />
      )}

      {/* HUD de juego: centrado arriba, bajo el badge de notificaciones.
          Nunca arriba-izquierda: ahí van minimapa, chat y barra lateral del Explorer. */}
      {gs.phase !== 'intro' && (
      <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 64, left: 0 }, width: '100%', height: 90, flexDirection: 'column', alignItems: 'center' }}>
        {/* barra de vida */}
        <UiEntity uiTransform={{ width: 300, height: 22, flexShrink: 0 }}
          uiBackground={{ color: Color4.create(0, 0, 0, 0.6) }}>
          <UiEntity uiTransform={{ width: Math.max(1, 292 * (gs.hp / gs.maxHp)), height: 14, position: { top: 4, left: 4 }, positionType: 'absolute' }}
            uiBackground={{ color: gs.hp > 2 ? Color4.create(0.2, 1, 0.5, 1) : Color4.create(1, 0.25, 0.25, 1) }} />
        </UiEntity>
        <Label value={`${GOD_MODE ? 'GOD MODE · ' : ''}ZONE ${gs.zone}/3 · ENEMIES ${gs.kills}/${gs.totalSpawned}`}
          fontSize={14} color={CYAN} textAlign="middle-center"
          uiTransform={{ width: 300, height: 22, flexShrink: 0 }} />
        {/* barra de carga del cañón (hueco fijo para que nada salte) */}
        <UiEntity uiTransform={{ width: 160, height: 12, flexShrink: 0 }}
          uiBackground={{ color: gs.charging ? Color4.create(0, 0, 0, 0.6) : Color4.create(0, 0, 0, 0) }}>
          {gs.charging && (
            <UiEntity uiTransform={{ width: Math.max(1, 154 * Math.min(1, gs.charge / COMBAT.chargeMin)), height: 6, position: { top: 3, left: 3 }, positionType: 'absolute' }}
              uiBackground={{ color: gs.charge >= COMBAT.chargeMin ? MAGENTA : Color4.create(0.6, 0.6, 0.7, 1) }} />
          )}
        </UiEntity>
        <Label value={gs.crouching && gs.phase === 'playing' ? 'CROUCHING' : ''}
          fontSize={13} color={MAGENTA} textAlign="middle-center"
          uiTransform={{ width: 200, height: 20, flexShrink: 0 }} />
      </UiEntity>
      )}

      {/* versión de la build */}
      <Label
        value={`${BUILD_VERSION} · ${BUILD_TIME}`}
        fontSize={12} color={Color4.create(1, 1, 1, 0.45)}
        textAlign="bottom-right"
        uiTransform={{ positionType: 'absolute', position: { bottom: 18, right: 16 }, width: 180, height: 16 }}
      />

      {/* controles */}
      {gs.phase !== 'intro' && (
        <Label
          value="A/D move · W/SPACE jump · S crouch · CLICK pulse (hold → CANNON)"
          fontSize={13} color={Color4.create(1, 1, 1, 0.65)}
          uiTransform={{ positionType: 'absolute', position: { bottom: 18, left: 0 }, width: '100%', height: 20 }}
        />
      )}

      {/* muerte */}
      {gs.phase === 'dead' && (
        <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute', justifyContent: 'center', alignItems: 'center', flexDirection: 'column' }}
          uiBackground={{ color: Color4.create(0, 0, 0, 0.75) }}>
          <Label value="YOU HAVE FALLEN" fontSize={44} color={MAGENTA} uiTransform={{ width: 500, height: 70 }} />
          <Button value="RETRY" fontSize={22} variant="primary"
            uiTransform={{ width: 220, height: 50, margin: { top: 20 } }}
            onMouseDown={() => retry()} />
        </UiEntity>
      )}

      {/* victoria */}
      {gs.phase === 'victory' && (
        <UiEntity uiTransform={{ width: '100%', height: '100%', positionType: 'absolute', justifyContent: 'center', alignItems: 'center', flexDirection: 'column' }}
          uiBackground={{ color: Color4.create(0.05, 0, 0.1, 0.8) }}>
          <Label value="FINAL STAGE CLEARED" fontSize={40} color={CYAN} uiTransform={{ width: 600, height: 60 }} />
          <Label value="Wolx is waiting on the other side of the rift..." fontSize={20} color={Color4.White()} uiTransform={{ width: 600, height: 40 }} />
          <Button value="PLAY AGAIN" fontSize={20} variant="secondary"
            uiTransform={{ width: 240, height: 48, margin: { top: 24 } }}
            onMouseDown={() => retry()} />
        </UiEntity>
      )}
    </UiEntity>
  )
}
