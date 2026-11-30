import ReactEcs, { UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { Color4 } from '@dcl/sdk/math'
import { InputAction, inputSystem, PointerEventType } from '@dcl/sdk/ecs'
import { gs } from './gameState'
import { NeonText } from './neonText'
import { sfx } from './sfx'
import { continueRun } from './player'

/** Diálogo «INSERT COIN TO CONTINUE» (AR-205): se monta en hud.tsx durante la fase 'dead'. */

/** Pulsaciones de E durante el derribo no cuentan: el diálogo tarda esto en aceptar la tecla. */
const INPUT_LOCK = 0.5
const WHITE = Color4.create(1, 1, 1, 1)
/** Arte AR-206 (concept H, ai-studio flux3-klein): marco de amatista negra low-poly con líneas rojas. */
const PANEL_TEX = 'images/ui/continue/panel.png' // 1024×439
const BUTTON_TEX = 'images/ui/continue/button.png' // 512×128

let openT = 0

function insertCoin() {
  if (gs.phase === 'dead') continueRun()
}

/**
 * E (IA_PRIMARY) solo se lee aquí mientras dura 'dead': combat.ts, hero.ts y parry.ts
 * no hacen nada fuera de 'playing', así que la tecla no dispara otra acción.
 */
export function continueInputSystem(dt: number) {
  if (gs.phase !== 'dead') {
    openT = 0
    return
  }
  openT += dt
  if (openT >= INPUT_LOCK && inputSystem.isTriggered(InputAction.IA_PRIMARY, PointerEventType.PET_DOWN)) {
    sfx('click')
    insertCoin()
  }
}

type NeonButton = (value: string, size: number, selected: boolean, onMouseDown: () => void, uiTransform: UiTransformProps) => ReactEcs.JSX.Element

/** El botón propio con la textura de amatista sustituye a neonButton de hud.tsx; se mantiene la firma para no tocar hud.tsx. */
export function continueScreen(s: (n: number) => number, _button: NeonButton) {
  return (
    <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%', justifyContent: 'center', alignItems: 'center' }}
      uiBackground={{ color: Color4.create(0, 0, 0, 0.6) }}>
      <UiEntity uiTransform={{ width: s(480), height: s(206), flexShrink: 0, flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}
        uiBackground={{ textureMode: 'stretch', texture: { src: PANEL_TEX }, color: WHITE }}>
        <UiEntity uiTransform={{ height: s(40), flexShrink: 0, justifyContent: 'center', alignItems: 'center' }}>
          <NeonText value="INSERT COIN TO CONTINUE" size={s(26)} color="red" />
        </UiEntity>
        {/* También es el botón táctil en móvil */}
        <UiEntity uiTransform={{ margin: { top: s(12) }, width: s(232), height: s(58), flexShrink: 0, justifyContent: 'center', alignItems: 'center' }}
          uiBackground={{ textureMode: 'stretch', texture: { src: BUTTON_TEX }, color: WHITE }}
          onMouseDown={() => { sfx('click'); insertCoin() }}>
          <NeonText value="INSERT COIN (E)" size={s(18)} color="white" />
        </UiEntity>
      </UiEntity>
    </UiEntity>
  )
}
