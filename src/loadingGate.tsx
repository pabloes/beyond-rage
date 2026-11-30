import {
  AssetLoad, AssetLoadLoadingState, engine, EngineInfo, GltfContainer, GltfContainerLoadingState,
  InputAction, inputSystem, LoadingState
} from '@dcl/sdk/ecs'
import { Color4 } from '@dcl/sdk/math'
import ReactEcs, { ReactEcsRenderer, UiEntity } from '@dcl/sdk/react-ecs'
import { gs } from './gameState'
import { chosenLang, Lang, setLang } from './lang'
import { NeonText } from './neonText'
import { CRITICAL_TEXTURES } from './preloadTextures'
import { sfx } from './sfx'
import { mountTextureWarmer } from './textureWarmer'

/**
 * Pantalla de carga previa a la apertura (AR-142): congela el juego hasta que
 * los modelos están listos y nunca bloquea sin salida. Al terminar pide el idioma
 * y la apertura no empieza hasta que el jugador elige.
 */

/** GLB que se instancian más tarde (campaign.ts, enemies.ts): se precargan aquí. */
const PRELOAD = ['bat', 'dimension', 'gate', 'heart', 'interior', 'mouth', 'princess', 'spitter', 'viper']
  .map((name) => `assets/Models/campaign/${name}.glb`)

const LANGUAGES: { lang: Lang; label: string }[] = [
  { lang: 'es', label: 'ESPAÑOL' },
  { lang: 'en', label: 'ENGLISH' },
  { lang: 'pl', label: 'POLSKI' },
  { lang: 'pt', label: 'PORTUGUÊS' }
]
const flag = (lang: Lang) => `assets/images/flags/${lang}.png`

const PRELOAD_TEXTURES = [...CRITICAL_TEXTURES, ...LANGUAGES.map((l) => flag(l.lang))]
const TEXTURES = new Set(PRELOAD_TEXTURES)
const TIMEOUT = 30
const MAX_HIDDEN_WAIT = 30 // la pantalla de carga del Explorer no consume TIMEOUT, hasta este tope
const HANDOFF_FRAMES = 3 // lo siguiente ya se dibuja debajo antes de retirar la pantalla
const WARM_MARGIN = 1 // s tras el AssetLoad para que el renderer de UI termine de montar las texturas
// Tope de la lista del aviso para que los botones sigan visibles también en móvil (720 px de alto).
const LIST_ROWS = 8
const LIST_COLUMNS = 3

type Kind = 'scene' | 'preload' | 'texture'
type Asset = { src: string; state: LoadingState; kind: Kind }

const isFailedState = (s: LoadingState) => s === LoadingState.NOT_FOUND || s === LoadingState.FINISHED_WITH_ERROR
const isFailed = (a: Asset) => isFailedState(a.state)
const isDone = (a: Asset) => a.state === LoadingState.FINISHED
const isPending = (a: Asset) => !isDone(a) && !isFailed(a)

const STATE_NAME: Record<number, string> = {
  [LoadingState.UNKNOWN]: 'UNKNOWN',
  [LoadingState.LOADING]: 'LOADING',
  [LoadingState.NOT_FOUND]: 'NOT_FOUND',
  [LoadingState.FINISHED_WITH_ERROR]: 'FINISHED_WITH_ERROR',
  [LoadingState.FINISHED]: 'FINISHED'
}

/** Estado conjunto de las entidades que comparten un modelo. */
function combine(states: LoadingState[]): LoadingState {
  const failed = states.find(isFailedState)
  if (failed !== undefined) return failed
  if (states.every((s) => s === LoadingState.FINISHED)) return LoadingState.FINISHED
  return states.includes(LoadingState.LOADING) ? LoadingState.LOADING : LoadingState.UNKNOWN
}

export function waitForModels(done: () => void) {
  gs.phase = 'cutscene' // héroe, combate, enemigos y oleadas solo actúan en 'playing'

  const preloader = engine.addEntity()
  AssetLoad.create(preloader, { assets: [...PRELOAD, ...PRELOAD_TEXTURES] })
  const root = engine.addEntity()
  ReactEcsRenderer.addUiRenderer(root, render, { screenInset: 'none', zIndex: 100 })
  mountTextureWarmer(PRELOAD_TEXTURES)
  engine.addSystem(loadingSystem)

  let assets: Asset[] = []
  /** Si el Explorer ha informado alguna vez de cada tipo de carga. */
  const reports: Record<Kind, boolean> = { scene: false, preload: false, texture: false }
  let frames = 0
  let elapsed = 0
  let hiddenTime = 0
  let deadline = TIMEOUT
  let warning = false
  let keptWaiting = false
  let continueRequested = false
  let choosing = false
  let handoff = -1
  let warmTime = 0
  let hover = ''

  /** Se relee cada frame: la puerta aparece en el primer tick de waveSystem. */
  function readAssets(): Asset[] {
    const models = new Map<string, LoadingState[]>()
    for (const [entity, gltf] of engine.getEntitiesWith(GltfContainer)) {
      const state = GltfContainerLoadingState.getOrNull(entity)?.currentState ?? LoadingState.UNKNOWN
      if (state !== LoadingState.UNKNOWN) reports.scene = true
      const states = models.get(gltf.src)
      if (states) states.push(state)
      else models.set(gltf.src, [state])
    }

    const latest = new Map<string, { state: LoadingState; timestamp: number }>()
    for (const v of AssetLoadLoadingState.get(preloader)) {
      if (v.currentState !== LoadingState.UNKNOWN) reports[TEXTURES.has(v.asset) ? 'texture' : 'preload'] = true
      const previous = latest.get(v.asset)
      if (!previous || v.timestamp >= previous.timestamp) latest.set(v.asset, { state: v.currentState, timestamp: v.timestamp })
    }

    return [
      ...Array.from(models, ([src, states]) => ({ src, state: combine(states), kind: 'scene' as Kind })),
      ...PRELOAD.map((src) => ({ src, state: latest.get(src)?.state ?? LoadingState.UNKNOWN, kind: 'preload' as Kind })),
      ...PRELOAD_TEXTURES.map((src) => ({ src, state: latest.get(src)?.state ?? LoadingState.UNKNOWN, kind: 'texture' as Kind }))
    ]
  }

  function logUnloaded(reason: string) {
    const unloaded = assets.filter((a) => !isDone(a))
    console.log(`[loading] ${reason} after ${elapsed.toFixed(1)}s: ${unloaded.length}/${assets.length} assets not loaded`)
    for (const a of unloaded) console.log(`[loading]   ${STATE_NAME[a.state]} ${a.kind} ${a.src}`)
  }

  function askLanguage() {
    choosing = true
    hover = ''
  }

  function leave() {
    handoff = 0
    done()
  }

  function loadingSystem(dt: number) {
    if (handoff >= 0) {
      if (++handoff < HANDOFF_FRAMES) return
      engine.removeSystem(loadingSystem)
      engine.removeEntity(root)
      return
    }
    // Se avanza al soltar el botón para que el clic no llegue a la pantalla siguiente ni como disparo.
    if (choosing) {
      if (chosenLang() !== null && !inputSystem.isPressed(InputAction.IA_POINTER)) leave()
      return
    }
    if (continueRequested) {
      if (!inputSystem.isPressed(InputAction.IA_POINTER)) askLanguage()
      return
    }

    assets = readAssets()
    if (++frames < 2) return
    if (assets.every(isDone)) {
      warmTime += dt
      if (warmTime < WARM_MARGIN) return
      console.log(`[loading] ${assets.length} assets ready after ${elapsed.toFixed(1)}s`)
      askLanguage()
      return
    }
    if (warning) return

    const info = EngineInfo.getOrNull(engine.RootEntity)
    if ((!info || info.sceneHidden) && hiddenTime < MAX_HIDDEN_WAIT) {
      hiddenTime += dt
      return
    }
    elapsed += dt

    const settledWithErrors = !keptWaiting && !assets.some(isPending)
    if (!settledWithErrors && elapsed < deadline) return

    // Un Explorer que no informa de un tipo de carga no puede dejar al jugador esperando.
    if (assets.every((a) => isDone(a) || (isPending(a) && !reports[a.kind]))) {
      logUnloaded('no loading state reported, continuing')
      askLanguage()
      return
    }
    logUnloaded(settledWithErrors ? 'load errors' : 'timed out')
    warning = true
  }

  function keepWaiting() {
    warning = false
    keptWaiting = true
    deadline = elapsed + TIMEOUT
    hover = ''
  }

  function continueAnyway() {
    logUnloaded('player continued')
    continueRequested = true
  }

  function button(label: string, onPress: () => void) {
    return (
      <UiEntity
        key={label}
        uiTransform={{ width: 460, height: 112, flexShrink: 0, margin: { left: 20, right: 20 }, justifyContent: 'center', alignItems: 'center' }}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/fx/meter-frame.png' } }}
        onMouseEnter={() => { hover = label }}
        onMouseLeave={() => { if (hover === label) hover = '' }}
        onMouseDown={() => { sfx('click'); onPress() }}>
        <NeonText value={label} size={40} color={hover === label ? 'cyan' : 'white'} />
      </UiEntity>
    )
  }

  function languageButton({ lang, label }: (typeof LANGUAGES)[number]) {
    const active = hover === lang || chosenLang() === lang
    return (
      <UiEntity
        key={lang}
        uiTransform={{ width: 512, height: 120, flexShrink: 0, margin: { top: 16 }, flexDirection: 'row', alignItems: 'center', padding: { left: 56 } }}
        uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/pickups/buff-frame.png' } }}
        onMouseEnter={() => { hover = lang }}
        onMouseLeave={() => { if (hover === lang) hover = '' }}
        onMouseDown={() => { sfx('click'); setLang(lang) }}>
        <UiEntity uiTransform={{ width: 120, height: 80, flexShrink: 0, margin: { right: 32 } }}
          uiBackground={{ textureMode: 'stretch', texture: { src: flag(lang) } }} />
        <NeonText value={label} size={44} color={active ? 'cyan' : 'white'} />
      </UiEntity>
    )
  }

  function languageScreen() {
    return (
      <UiEntity
        uiTransform={{ positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}
        uiBackground={{ color: Color4.Black() }}>
        {line('ELIGE IDIOMA · CHOOSE LANGUAGE · WYBIERZ JĘZYK', 34, 'white', 0)}
        {LANGUAGES.map(languageButton)}
      </UiEntity>
    )
  }

  function line(value: string, size: number, color: 'white' | 'cyan' | 'red', top: number) {
    return (
      <UiEntity uiTransform={{ width: '100%', height: size * 1.4, flexShrink: 0, justifyContent: 'center', alignItems: 'center', margin: { top } }}>
        <NeonText value={value} size={size} color={color} />
      </UiEntity>
    )
  }

  /** Modelos sin cargar, fallidos primero; el resto queda en consola. */
  function unloadedList() {
    const unloaded = [...assets.filter(isFailed), ...assets.filter(isPending)]
    const shown = unloaded.slice(0, LIST_ROWS * LIST_COLUMNS)
    const columns = []
    for (let i = 0; i < shown.length; i += LIST_ROWS) columns.push(shown.slice(i, i + LIST_ROWS))
    return (
      <UiEntity uiTransform={{ width: '100%', flexShrink: 0, flexDirection: 'column', alignItems: 'center', margin: { top: 12 } }}>
        <UiEntity uiTransform={{ flexDirection: 'row', justifyContent: 'center', alignItems: 'flex-start' }}>
          {columns.map((column, i) => (
            <UiEntity key={i} uiTransform={{ width: 500, flexShrink: 0, flexDirection: 'column', alignItems: 'center' }}>
              {column.map((a) => (
                // la fuente no tiene '_'
                <UiEntity key={a.src} uiTransform={{ flexShrink: 0 }}>
                  <NeonText size={20} color={isFailed(a) ? 'red' : 'white'}
                    value={`${a.src.slice(a.src.lastIndexOf('/') + 1).replace(/_/g, '-')} · ${STATE_NAME[a.state].replace(/_/g, ' ')}`} />
                </UiEntity>
              ))}
            </UiEntity>
          ))}
        </UiEntity>
        {unloaded.length > shown.length && (
          <NeonText value={`AND ${unloaded.length - shown.length} MORE IN THE CONSOLE`} size={20} />
        )}
      </UiEntity>
    )
  }

  function render() {
    if (choosing) return languageScreen()
    const loaded = assets.filter(isDone).length
    const failed = assets.filter(isFailed).length
    const progress = assets.length > 0 ? loaded / assets.length : 0
    return (
      <UiEntity
        uiTransform={{ positionType: 'absolute', position: { top: 0, left: 0 }, width: '100%', height: '100%', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}
        uiBackground={{ color: Color4.Black() }}>
        {line(warning ? 'SOME ASSETS ARE NOT LOADED' : 'LOADING', warning ? 48 : 60, warning ? 'red' : 'cyan', 0)}
        {/* health-frame.png: la barra va dentro de su ranura */}
        <UiEntity uiTransform={{ width: 654, height: 114, flexShrink: 0, margin: { top: 28 } }}
          uiBackground={{ textureMode: 'stretch', texture: { src: 'assets/images/ui/health-frame.png' } }}>
          {progress > 0 && (
            <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 28, left: 46 }, width: Math.round(562 * progress), height: 20 }}
              uiBackground={{ color: Color4.create(0.35, 0.9, 1, 1) }} />
          )}
          <UiEntity uiTransform={{ positionType: 'absolute', position: { top: 51, left: 46 }, width: 562, height: 53, justifyContent: 'center', alignItems: 'center' }}>
            <NeonText value={`${loaded} / ${assets.length} ASSETS`} size={28} />
          </UiEntity>
        </UiEntity>
        {warning && line(`${failed} FAILED · ${assets.length - loaded - failed} PENDING`, 32, 'white', 24)}
        {warning && unloadedList()}
        {warning && (
          <UiEntity uiTransform={{ width: '100%', height: 112, flexShrink: 0, flexDirection: 'row', justifyContent: 'center', margin: { top: 32 } }}>
            {button('KEEP WAITING', keepWaiting)}
            {button('CONTINUE', continueAnyway)}
          </UiEntity>
        )}
      </UiEntity>
    )
  }
}
