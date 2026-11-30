import ReactEcs, { ReactEcsRenderer, UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { engine, InputAction, inputSystem, TouchScreenControls } from '@dcl/sdk/ecs'
import { Color4 } from '@dcl/sdk/math'
import { getPlatform, isMobile } from '@dcl/sdk/platform'
import { gs } from './gameState'
import { NeonText } from './neonText'

/** Controles táctiles holográficos, solo en móvil (AR-184). */

// Medidas en el lienzo virtual móvil (1600x720).
const SIZE = 170
const GAP = 24
const EDGE = 48
const BOTTOM = 40

const NATIVE_BUTTONS = [
  InputAction.IA_POINTER,
  InputAction.IA_PRIMARY,
  InputAction.IA_SECONDARY,
  InputAction.IA_JUMP,
  InputAction.IA_ACTION_3,
  InputAction.IA_ACTION_4,
  InputAction.IA_ACTION_5,
  InputAction.IA_ACTION_6
]

type Button = { action: InputAction; label: string; color: 'cyan' | 'magenta'; position: UiTransformProps['position'] }

const BUTTONS: Button[] = [
  { action: InputAction.IA_LEFT, label: 'LEFT', color: 'cyan', position: { left: EDGE, bottom: BOTTOM } },
  { action: InputAction.IA_RIGHT, label: 'RIGHT', color: 'cyan', position: { left: EDGE + SIZE + GAP, bottom: BOTTOM } },
  { action: InputAction.IA_BACKWARD, label: 'CROUCH', color: 'cyan', position: { left: EDGE + (SIZE + GAP) / 2, bottom: BOTTOM + SIZE + GAP } },
  { action: InputAction.IA_JUMP, label: 'JUMP', color: 'cyan', position: { right: EDGE, bottom: BOTTOM } },
  { action: InputAction.IA_PRIMARY, label: 'FIRE', color: 'magenta', position: { right: EDGE, bottom: BOTTOM + SIZE + GAP } }
]

const TINT = { cyan: Color4.create(0.35, 0.9, 1, 1), magenta: Color4.create(1, 0.3, 1, 1) }
const alpha = (c: Color4, a: number) => Color4.create(c.r, c.g, c.b, a)

export function setupMobileControls() {
  engine.addSystem(hideNativeControlsSystem)
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), mobileControls, { zIndex: 1 })
}

/** La plataforma llega de forma asíncrona: hasta entonces no se sabe si es móvil. */
function hideNativeControlsSystem() {
  if (getPlatform() === null) return
  engine.removeSystem(hideNativeControlsSystem)
  if (!isMobile()) return
  TouchScreenControls.createOrReplace(engine.RootEntity, {
    hideJoystick: true,
    hideCrosshair: true,
    touchInputs: NATIVE_BUTTONS.map((inputAction) => ({ inputAction, hide: true }))
  })
}

function mobileControls() {
  if (!isMobile()) return null
  const playing = gs.phase === 'playing'
  // Un botón aún pulsado sigue montado (invisible) fuera de la partida: si se desmonta, el soltar
  // puede no llegar y la acción se quedaría pulsada.
  const mounted = BUTTONS.filter((b) => playing || inputSystem.isPressed(b.action))
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%' }}>
      {mounted.map((b) => holoButton(b, playing))}
    </UiEntity>
  )
}

function holoButton({ action, label, color, position }: Button, visible: boolean) {
  const pressed = inputSystem.isPressed(action)
  const tint = TINT[color]
  return (
    <UiEntity key={label}
      uiTransform={{
        positionType: 'absolute', position, width: SIZE, height: SIZE, padding: 8, pointerFilter: 'block',
        borderWidth: 3, borderColor: alpha(tint, pressed ? 1 : 0.7), opacity: visible ? 1 : 0
      }}
      uiBackground={{ color: alpha(tint, pressed ? 0.35 : 0.1) }}
      uiInputBinding={{ actions: [action] }}>
      <UiEntity uiTransform={{ width: '100%', height: '100%', justifyContent: 'center', alignItems: 'center', borderWidth: 1, borderColor: alpha(tint, 0.35) }}>
        <NeonText value={label} size={36} color={pressed ? 'white' : color} />
      </UiEntity>
    </UiEntity>
  )
}
