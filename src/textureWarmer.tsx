import { AssetLoad, engine } from '@dcl/sdk/ecs'
import { Color4 } from '@dcl/sdk/math'
import ReactEcs, { ReactEcsRenderer, UiEntity } from '@dcl/sdk/react-ecs'
import { DEFERRED_TEXTURES } from './preloadTextures'

/**
 * Calentador de texturas de UI (AR-191). En móvil, descargar con AssetLoad no basta: el renderer de UI
 * pinta un cuadro blanco hasta que monta la textura. Aquí se montan todas casi invisibles y se quedan
 * toda la sesión para que el Explorer no las descarte.
 */

// 2 px virtuales: siguen midiendo al menos 1 px real aunque la UI se escale a la mitad.
const DOT = 2
const FAINT = Color4.create(1, 1, 1, 0.01) // con alfa 0 el Explorer podría no cargarlas

/** En fila y no apiladas: las alfas superpuestas se acumularían en un punto visible. */
const strip = (textures: string[]) => (
  <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 0, left: 0 }, flexDirection: 'row' }}>
    {textures.map((src) => (
      <UiEntity key={src} uiTransform={{ width: DOT, height: DOT, flexShrink: 0 }}
        uiBackground={{ textureMode: 'stretch', texture: { src }, color: FAINT }} />
    ))}
  </UiEntity>
)

export function mountTextureWarmer(textures: string[]) {
  let mounted = strip(textures) // el mismo elemento cada frame: React no vuelve a recorrer la fila
  // zIndex 1: por debajo de la pantalla de carga.
  ReactEcsRenderer.addUiRenderer(engine.addEntity(), () => mounted, { screenInset: 'none', zIndex: 1 })

  /** Las diferidas se montan cuando introMap.ts las pide, al mostrar el mapa. */
  function deferredSystem() {
    for (const [, load] of engine.getEntitiesWith(AssetLoad)) {
      if (!load.assets.includes(DEFERRED_TEXTURES[0])) continue
      mounted = strip([...textures, ...DEFERRED_TEXTURES])
      engine.removeSystem(deferredSystem)
      return
    }
  }
  engine.addSystem(deferredSystem)
}
