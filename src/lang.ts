import { END_SONG } from './config'

/** Idiomas con contenido propio en la escena. */
export type Lang = 'es' | 'en'

/**
 * Idioma del tema final: lo ELIGE el jugador, no se detecta.
 *
 * Medido el 25/11/2026 contra el Explorer de escritorio v0.199.0-alpha:
 *
 * - `getExplorerInformation()` responde
 *   `{agent:"unity-explorer", platform:"desktop", configurations:{installSource:"launcher"}}`
 *   — sin `locale`. Así que `getPlayerLanguage()` de `@dcl/sdk/platform`
 *   devuelve 'en' para todo el mundo (la Mac estaba en es_ES y daba 'en').
 * - La suscripción a `localeChanged` que hace el SDK responde "deprecated",
 *   o sea que `onPlayerLanguageChanged` tampoco se dispara en este cliente.
 * - En el runtime de escena no hay `navigator` ni `window` (los globals son
 *   las APIs `Unity*`, `fetch`, `WebSocket` y los timers), y `navigator` ni
 *   siquiera está declarado en los tipos de `@dcl/js-runtime`.
 * - `Intl` sí existe, pero su `locale` es el 'en-US' por defecto de V8; lo
 *   único real que da es `timeZone` ('Europe/Madrid'), que es geografía y no
 *   idioma. Descartado a propósito.
 *
 * El día que un cliente informe el idioma, este módulo es el sitio donde
 * enchufarlo como preselección del selector.
 */
let chosen: Lang | null = null

/** Idioma elegido por el jugador, o null si todavía no ha elegido. */
export function chosenLang(): Lang | null {
  return chosen
}

export function setLang(lang: Lang) {
  chosen = lang
}

/** Pista del videoclip final en ese idioma. */
export function endSong(lang: Lang) {
  return END_SONG[lang]
}

/** Frases de la princesa tras tumbar a Wolx, en el idioma elegido en el selector. */
export const PRINCESS_LINES: Record<Lang, { fallen: string[]; heart: string }> = {
  es: {
    fallen: ['Cuanto más daño recibe, más grande y poderoso se vuelve.', 'Hay que entrar por la boca hasta su corazón.'],
    heart: '¡No! ¡Para! No es malo, solo está triste y enfadado.'
  },
  en: {
    fallen: ['The more damage he takes, the bigger and more powerful he becomes.', 'We have to go in through his mouth, all the way to his heart.'],
    heart: 'No! Stop! He isn’t evil, he’s just sad and angry.'
  }
}
