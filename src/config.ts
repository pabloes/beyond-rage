// ── Beyond Rage · Fase final ── tunables ──────────────────────────────
export const LANE_Z = 22          // centro del pasillo (eje Z)
export const CORRIDOR_LEN = 96    // largo total en X: pasillo (0..64) + sala del trono (64..96)
export const MIN_X = 1.5          // límite izquierdo jugable
export const MAX_X = 63.8         // límite derecho: el rastrillo del portal (x=64.35)

export const CAM = {
  y: 2.7,                         // centro de vista alto: los pies del avatar caen al 75% de pantalla
  z: 11.6,                        // distancia ~10.4m → avatar al 75% del tamaño anterior
  pitch: 0,                       // horizontal
  fov: 55,
  minX: 9.3,                      // clamp para no encuadrar fuera de escena
  maxX: 86,                      // 96 m de escena menos media vista
  lerp: 5
}

export const HERO = {
  speed: 6.5,                     // >4 m/s → anim de jog del avatar
  walkSpeed: 3,                   // con Shift: ≤4 m/s → anim de andar
  gravity: 26,
  jumpVy: 10,                     // salto ≈ 1.9 m
  coyote: 0.1                     // margen para saltar tras dejar el suelo
}

/** PRUEBAS: empieza en la puerta de la sala del trono (sin vídeo ni oleadas). */
export const SKIP_TO_BOSS = false

/** PRUEBAS: vida infinita. Poner a false antes de publicar (el HUD lo avisa). */
export const GOD_MODE = false

/** PRUEBAS: 'rift' (The Other Side) o 'interior' (dentro de Wolx) entran directo, sin apertura. undefined antes de publicar. */
export const DEV_START_STAGE: 'interior' | 'rift' | undefined = undefined

/** Cinemática de apertura: mapa de campaña → "FASE FINAL". */
export const INTRO = {
  enabled: DEV_START_STAGE === undefined, // false para entrar directo al pasillo
  music: 'assets/audio/intro_map.mp3',    // Neon Labyrinth, recortada al guion (src/introMap.ts)
  volume: 0.9
}

export const MUSIC_VOLUME = 0.25

/** Videoclip final: una canción por idioma del jugador (ver src/lang.ts). */
export const END_SONG = {
  es: { src: 'assets/audio/end_es.mp3', video: 'assets/video/ending_es.mp4', duration: 130.12 },
  en: { src: 'assets/audio/end_en.mp3', video: 'assets/video/ending_en.mp4', duration: 140.583333 }
}

/** Wolx, jefe de la sala del trono (x 64..96). */
export const BOSS = {
  scale: 2.6,            // el GLB mide ~1 m → ~2.6 m
  yawPlusX: 90,          // yaw que hace mirar al modelo hacia +X
  height: 2.6,
  hp: 9,                // primer encuentro: huye por la grieta (~20 % de los 45 originales)
  rageStops: [0.75, 0.25], // de mayor a menor; el 50 % activa la fase 2
  poise: 6,              // daño acumulado para que se tambalee (×fase)
  damage: 1,
  arenaMin: 65.5,
  arenaMax: 94,
  triggerX: 69,          // al cruzar esta x empieza la intro
  meleeRange: 2.4,
  walkSpeed: 2.2,
  chargeSpeed: 10,
  chargeHitTop: 2.1,     // hay que estar por encima para esquivar la embestida (doble salto)
  stunTime: 2.0,
  idleTime: 0.9,
  phase2Speed: 1.3,
  leapTime: 1.0,
  leapHeight: 4.5,
  waveSpeed: 9,
  beamLen: 14,
  beamY: 2.2,
  beamHeight: 1.8,
  beamThickness: 0.32,
  beamTime: 0.6
}

/** Rayos de Wolx (trono, duelo y gigante): segundos entre golpes mientras el haz toca al héroe. */
export const BEAM_TICK = 0.4

export const PLAYER = {
  maxHp: 5,
  hurtCooldown: 0.9,              // invulnerabilidad tras golpe
  lives: 3,
  respawnInvuln: 2,               // invulnerabilidad al reaparecer tras perder una vida (desde que recupera el control)
  knockdown: 1.7                  // derribo al perder una vida: sin control; = duración del clip knockdown
}

export const COMBAT = {
  pulseCooldown: 0.28,
  pulseDelay: 0.22,               // el pulso sale cuando el puño está delante
  cannonDelay: 0.38,              // el cañonazo, al soltar el brazo del throw
  chargeMin: 0.45,                // mantener pulsado ≥ esto → cañonazo
  chargeMax: 1.2,
  powerScales: [0.5, 0.75, 1, 1.25, 1.5],
  pulse:  { speed: 15, damage: 1, radius: 0.55 },
  cannon: { speed: 19, damage: 3, radius: 0.85 }
}

export const PICKUPS = {
  coinChance: 0.5,
  powerChance: 0.3, // el resto es vida
  size: 0.9,
  gravity: 12,
  reachX: 0.75,
  heroHeight: 1.7,
  crouchHeight: 0.9,
  riftBounds: [14, 73],
  // Los enemigos de cada oleada del interior nacen a un lado del primer portón.
  interiorBounds: { min: 14, firstGate: 35, secondGate: 58 }
} as const

export const ENEMY = {
  // hoverY: disparo más alto = 1.25 + salto 1.92 + doble salto 1.63 (9.2²/52) ≈ 4.80; alcance vertical del
  // cañonazo = radius 0.85 + margen 0.9 = 1.75 → toca hasta 6.55. Reposo 7.0 − oscilación 0.3 = 6.7 > 6.55.
  // barY: altura de la barra de vida sobre el origen (bat: su centro; viper/spitter: los pies).
  // *X: velocidad horizontal del murciélago, aparte de la vertical. idleSpeedX / idleFreqX = recorrido del vaivén.
  bat:     { hp: 2, barY: 0.8, aggroRange: 5.5, diveSpeed: 8, diveSpeedX: 4.8, idleSpeedX: 0.72, idleFreqX: 0.48, hoverY: 7.0, touchDamage: 1, touchRadius: 0.8,
             flockSize: 2, flockSpread: 1.8, flockLift: 0.15, attackStagger: 0.9,
             lowTime: 2.5, lowSpeed: 3.5, lowSpeedX: 2.1, biteCooldown: 0.8 },
  viper:   { hp: 6, barY: 2.0, idleTime: 2.0, telegraphTime: 0.9, beamTime: 0.35, beamLen: 9, beamY: 1.45, damage: 1, range: 11,
             walkSpeed: 0.8, minDist: 4, aggroRange: 16 },
  spitter: { hp: 10, barY: 2.4, idleTime: 2.4, bombY0: 2.0, flightTime: 1.1, blastRadius: 1.35, damage: 1, range: 12 }
}
