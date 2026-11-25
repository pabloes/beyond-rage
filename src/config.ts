// ── Beyond Rage · Fase final ── tunables ──────────────────────────────
export const LANE_Z = 22          // centro del pasillo (eje Z)
export const CORRIDOR_LEN = 64    // largo total del pasillo (4 parcelas en X)
export const MIN_X = 1.5          // límite izquierdo jugable
export const MAX_X = 62           // límite derecho (puerta del boss)

export const CAM = {
  y: 2.7,                         // centro de vista alto: los pies del avatar caen al 75% de pantalla
  z: 11.6,                        // distancia ~10.4m → avatar al 75% del tamaño anterior
  pitch: 0,                       // horizontal
  fov: 55,
  minX: 9.3,                      // clamp para no encuadrar fuera de escena
  maxX: 54,
  lerp: 5
}

export const HERO = {
  speed: 6.5,                     // >4 m/s → anim de jog del avatar
  walkSpeed: 3,                   // con Shift: ≤4 m/s → anim de andar
  gravity: 26,
  jumpVy: 10,                     // salto ≈ 1.9 m
  coyote: 0.1                     // margen para saltar tras dejar el suelo
}

/** PRUEBAS: vida infinita. Poner a false antes de publicar (el HUD lo avisa). */
export const GOD_MODE = true

/** Cinemática de apertura: mapa de campaña → "FASE FINAL". */
export const INTRO = {
  enabled: true,                          // false para entrar directo al pasillo
  src: 'assets/video/intro_map.mp4',
  duration: 11.6                          // respaldo si el Explorer no informa la real
}

export const PLAYER = {
  maxHp: 5,
  hurtCooldown: 0.9               // invulnerabilidad tras golpe
}

export const COMBAT = {
  pulseCooldown: 0.28,
  pulseDelay: 0.22,               // el pulso sale cuando el puño está delante
  cannonDelay: 0.38,              // el cañonazo, al soltar el brazo del throw
  chargeMin: 0.45,                // mantener pulsado ≥ esto → cañonazo
  chargeMax: 1.2,
  pulse:  { speed: 15, life: 0.22, damage: 1, radius: 0.55 },
  cannon: { speed: 19, life: 0.85, damage: 3, radius: 0.85 }
}

export const ENEMY = {
  bat:     { hp: 1, aggroRange: 4.5, diveSpeed: 6.5, hoverY: 2.4, touchDamage: 1, touchRadius: 0.8 },
  viper:   { hp: 2, idleTime: 2.0, telegraphTime: 0.9, beamTime: 0.35, beamLen: 9, beamY: 1.45, damage: 1, range: 11 },
  spitter: { hp: 3, idleTime: 2.4, bombY0: 2.0, flightTime: 1.1, blastRadius: 1.35, damage: 1, range: 12 }
}
