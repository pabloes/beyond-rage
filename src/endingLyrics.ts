import { Lang } from './lang'

/**
 * Segundos del vídeo del final, no de assets/audio/end_*.mp3: el montaje recorta
 * el arranque del mp3 (ES 1 s, EN 2,375 s; tools/gen_ending_video.py).
 * Letra aportada por el propietario; la canción ES termina en la segunda estrofa puente.
 */
export type Cue = { start: number; end: number; text: string }

const cue = (start: number, end: number, text: string): Cue => ({ start, end, text })

export const ENDING_LYRICS: Record<Lang, Cue[]> = {
  es: [
    cue(0, 3.6, 'Si hoy pesa el camino,'),
    cue(7, 10.7, 'si no sabes dónde ir,'),
    cue(14, 18.3, 'puedes descansar conmigo,'),
    cue(19.3, 24.1, 'no te voy a dejar partir.'),
    cue(27.4, 31.2, 'Cuando el mundo se haga grande,'),
    cue(31.2, 34.7, 'y te cueste respirar,'),
    cue(34.7, 37.9, 'pon tu mano junto a la mía,'),
    cue(37.9, 42, 'no hace falta hablar.'),
    cue(43.5, 50.3, 'No estás solo, aquí estoy,'),
    cue(50.3, 56.5, 'siempre amigos, tú y yo.'),
    cue(57.3, 60.7, 'De la mano, paso a paso,'),
    cue(60.7, 64.1, 'cruzaremos lo que venga.'),
    cue(64.1, 68, 'No estás solo, mírame,'),
    cue(68, 73.5, 'mi amistad te cuidará.'),
    cue(84.8, 89.4, 'Si mañana trae preguntas'),
    cue(91.8, 96, 'y la noche tarda en ir,'),
    cue(98.9, 103.4, 'guardaré un lugar contigo,'),
    cue(103.4, 108.3, 'siempre puedes volver aquí.'),
    cue(112.8, 116.2, 'Y aunque cambien los caminos,'),
    cue(116.2, 119.8, 'aunque cueste continuar,'),
    cue(119.8, 123.2, 'pon tu mano junto a la mía,'),
    cue(123.2, 130.12, 'no te voy a soltar.')
  ],
  en: [
    cue(0.2, 4.8, 'If the road feels heavy today,'),
    cue(5.7, 9.1, 'if you don’t know where to go,'),
    cue(9.7, 11.9, 'you can rest with me;'),
    cue(11.9, 15, 'I won’t let you leave.'),
    cue(15.2, 19.1, 'When the world feels overwhelming,'),
    cue(19.1, 22.6, 'and it’s hard to breathe,'),
    cue(22.6, 26.4, 'place your hand in mine—'),
    cue(26.4, 30.8, 'there’s no need for words.'),
    cue(31.9, 34.8, 'You are not alone;'),
    cue(34.8, 36.7, 'I am here—'),
    cue(36.7, 40.3, 'always friends, you and I.'),
    cue(40.3, 43.9, 'Hand in hand, step by step,'),
    cue(43.9, 47.4, 'we’ll face whatever comes our way.'),
    cue(47.4, 51.7, 'You are not alone; look at me—'),
    cue(51.7, 56.8, 'my friendship will watch over you.'),
    cue(64.3, 67.8, 'When the world feels overwhelming,'),
    cue(67.8, 71.4, 'and it’s hard to breathe,'),
    cue(71.4, 75.2, 'place your hand in mine—'),
    cue(75.2, 81, 'there’s no need for words.'),
    cue(82.3, 85.3, 'You are not alone;'),
    cue(85.3, 87.3, 'I am here—'),
    cue(87.3, 90.9, 'always friends, you and I.'),
    cue(90.9, 94.4, 'Hand in hand, step by step,'),
    cue(94.4, 97.9, 'we’ll face whatever comes our way.'),
    cue(97.9, 102.5, 'You are not alone; look at me—'),
    cue(102.5, 107.6, 'my friendship will watch over you.'),
    cue(114.5, 117.2, 'Hand in hand...'),
    cue(118.4, 121.3, 'step by step...'),
    cue(121.4, 125.6, 'You are not alone.'),
    cue(125.6, 128.8, 'I am here.')
  ]
}

export function lyricAt(lang: Lang, seconds: number): string {
  return ENDING_LYRICS[lang].find((c) => seconds >= c.start && seconds < c.end)?.text ?? ''
}
