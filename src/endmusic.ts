import { engine, Entity, Transform, AudioSource } from '@dcl/sdk/ecs'
import { Vector3 } from '@dcl/sdk/math'
import { END_SONG, LANE_Z } from './config'
import { Lang } from './lang'
import { onReset } from './gameState'
import { sfxAmbience } from './sfx'

/**
 * Tema del videoclip final. Fuente propia, no el pool de sfx.ts: dura más de
 * dos minutos, hay que poder pararlo y cambiarlo de idioma, y un one-shot del
 * pool se lo comería el siguiente efecto.
 *
 * Mismas reglas que sfx.ts: Transform obligatorio aunque suene en global, y se
 * dispara con playSound — escribir `playing` a mano no vuelve a sonar porque
 * el CRDT descarta el valor repetido.
 *
 * La fuente se crea la primera vez que se pide: son ~2,8 MB por idioma y el
 * Explorer no los carga hasta que suenan.
 */
let src: Entity | null = null
let playing: Lang | null = null

function source(): Entity {
  if (src === null) {
    src = engine.addEntity()
    Transform.create(src, { position: Vector3.create(32, 1, LANE_Z) })
    AudioSource.create(src, {
      audioClipUrl: END_SONG.en.src,
      playing: false,
      global: true,
      volume: 1
    })
  }
  return src
}

/** Arranca el tema en ese idioma; si ya sonaba el otro, lo sustituye desde cero. */
export function playEndSong(lang: Lang) {
  const e = source()
  playing = lang
  sfxAmbience('none')   // la cama de ambiente estorba al tema
  AudioSource.getMutable(e).volume = 1
  AudioSource.playSound(e, END_SONG[lang].src)
}

export function stopEndSong() {
  if (src === null || playing === null) return
  playing = null
  AudioSource.stopSound(src)
}

/** Idioma que está sonando, o null si no suena. */
export function endSongPlaying(): Lang | null {
  return playing
}

onReset(() => stopEndSong())

