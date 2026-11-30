import {
  engine, Entity, Transform, inputSystem, InputAction, PointerEventType, AvatarShape, Tween, EasingFunction,
  Billboard, BillboardMode, Material, MaterialTransparencyMode, MeshRenderer, TextureWrapMode
} from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { getPlayer } from '@dcl/sdk/players'
import { gs, onReset, Stage } from './gameState'
import { HERO, PLAYER, LANE_Z, MIN_X, MAX_X, BUFFS, BuffKind } from './config'
import { spawnPop } from './projectiles'
import { sfx } from './sfx'


/**
 * Héroe AvatarShape con locomoción nativa (tweens) y personaje animado por
 * emotes encadenados.
 *
 * REGLAS (del código del explorer, verificadas in-world):
 * - Un emote de cuerpo entero solo ARRANCA con el avatar visualmente quieto
 *   (MOVEMENT_BLEND ≤ 0.1); si no, el intent queda aparcado.
 * - Si ya suena un emote, la puerta se salta: los encadenados entran al
 *   instante a cualquier velocidad.
 * - Por eso: corriendo suena SIEMPRE el emote RUN (el clip Jog nativo, en
 *   bucle re-encadenado) → saltos y puñetazos encadenan sin esperas.
 *   Desde parado la puerta pasa sola (blend 0 sin amortiguación).
 * - Nunca se para un emote con '': se encadena otro corto (LAND) y se deja
 *   acabar.
 */
export const hero = {
  x: 6,
  y: 0,
  vy: 0,
  grounded: true,
  coyote: 0,
  moving: false
}

/** Segundos restantes de cada power-up; 0 = inactivo. */
export const heroBuffs: Record<BuffKind, number> = { shield: 0, triple: 0 }
const BUFF_KINDS = Object.keys(BUFFS) as BuffKind[]
let buffStage: Stage = 'castle'

/** Burbuja del escudo; offset = separación hacia la cámara para que no corte al avatar. */
const BUBBLE = { size: 2.5, y: 0.95, crouchScale: 0.7, offset: 0.55, glow: 1.4, alpha: 0.9, pulse: 0.05, pulseSpeed: 6 }
let bubble: Entity
let bubbleAge = 0

let rootV: Entity        // padre: tweens verticales (saltos)
let avatarH: Entity      // hijo: AvatarShape + tween horizontal de carrera
let avatarReady = false

let runDir = 0
let runSpeed = 0
let runBound = 0         // límite hacia el que apunta el tween de carrera
let holding = false      // tween quieto de sostén (en el aire, sin carrera)
let boundMin = MIN_X        // límites del héroe (la arena del jefe los cambia)
let boundMax = MAX_X
let jumpsLeft = 2
let airPhase: 'none' | 'up' | 'down' = 'none'
let apexY = 0
let jumpCut = false
let riseT = 0            // tiempo desde el último despegue (salto o doble salto)
// Salto variable: soltar antes de MIN_RISE_T no corta (toque ≈ 0.9 m); al cortar,
// vy baja a CUT_VY (no a 0) y sigue subiendo con un arco suave.
const MIN_RISE_T = 0.08
const CUT_VY = 3
let platforms: readonly { min: number; max: number; y: number }[] = []
let lastFacing = 1
let emoteTs = 1
let squatT = 0           // mini-anticipación solo para el salto desde parado
let hPendingT = 0        // retraso de 2-3 frames del tween al arrancar a correr
let knockT = 0           // derribo en curso: sin control (movimiento, salto, agacharse, disparo)
let knockPending = false // derribo pedido en el aire: arranca al tocar suelo

// ── catálogo de emotes del héroe ──
const EMOTES = {
  jump:     { id: 'assets/asset-packs/jump_native/Jump_Native_emote.glb', dur: 0.86 },
  fall:     { id: 'assets/asset-packs/fall_native/Fall_Native_emote.glb', dur: 1.33 },
  land:     { id: 'assets/asset-packs/land_native/Land_Native_emote.glb', dur: 0.26 },
  run:      { id: 'assets/asset-packs/run_native/Run_Native_emote.glb', dur: 3.28 },
  runpunch: { id: 'assets/asset-packs/run_punch/Run_Punch_emote.glb', dur: 0.82 },
  sit:      { id: 'sittingGround1', dur: Infinity },
  punch:    { id: 'punch', dur: 1.1 },
  throw:    { id: 'throw', dur: 1.3 },
  parry:    { id: 'fistpump', dur: 1.2 },
  hurt:     { id: 'assets/asset-packs/hurt/Hurt_emote.glb', dur: 0.42 }, // tools/gen_hurt_emote.py
  knockdown: { id: 'assets/asset-packs/knockdown/Knockdown_emote.glb', dur: 1.7 } // tools/gen_knockdown_emote.py
} as const
type EmoteKey = keyof typeof EMOTES

let curEmote: EmoteKey | null = null
let emoteLeft = 0
const CHAIN_MARGIN = 0.15 // re-encadenar antes de que el clip actual muera
const RUN_OVERSHOOT = 0.2 // s de recorrido tras el límite: la carrera se sustituye antes de completarse
const HOLD_MS = 600000

function play(k: EmoteKey) {
  if (!avatarReady) return
  const a = AvatarShape.getMutable(avatarH)
  a.expressionTriggerId = EMOTES[k].id
  a.expressionTriggerTimestamp = emoteTs++
  curEmote = k
  emoteLeft = EMOTES[k].dur
}

export function buildHero() {
  rootV = engine.addEntity()
  Transform.create(rootV, { position: Vector3.create(0, 0, LANE_Z) })

  avatarH = engine.addEntity()
  Transform.create(avatarH, {
    parent: rootV,
    position: Vector3.create(hero.x, 0, 0),
    rotation: Quaternion.fromEulerDegrees(0, 90, 0)
  })

  buildBubble()
  engine.addSystem(avatarCloneSystem)
}

/** Se crea a escala 0 al arrancar para que la textura esté aplicada cuando caiga el primer escudo. */
function buildBubble() {
  bubble = engine.addEntity()
  Transform.create(bubble, { parent: avatarH, scale: Vector3.Zero() })
  MeshRenderer.setPlane(bubble)
  Billboard.create(bubble, { billboardMode: BillboardMode.BM_Y })
  const texture = Material.Texture.Common({ src: 'assets/images/pickups/bubble.png', wrapMode: TextureWrapMode.TWM_CLAMP })
  Material.setPbrMaterial(bubble, {
    texture,
    emissiveTexture: texture,
    albedoColor: Color4.create(1, 1, 1, BUBBLE.alpha),
    emissiveColor: Color3.White(),
    emissiveIntensity: BUBBLE.glow,
    transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
    castShadows: false
  })
}

export function grantBuff(kind: BuffKind) {
  heroBuffs[kind] = BUFFS[kind].duration
}

/** Gasta el escudo si está activo: true = el golpe queda absorbido. */
export function absorbHit(): boolean {
  if (heroBuffs.shield <= 0) return false
  heroBuffs.shield = 0
  showBubble(0)
  spawnPop(hero.x, hero.y + BUBBLE.y, Color3.create(0.35, 0.9, 1), 1.4)
  sfx('hit')
  return true
}

function clearBuffs() {
  for (const kind of BUFF_KINDS) heroBuffs[kind] = 0
}

/** El escalado es en local del avatar, que está girado 90°: su +X apunta a la cámara solo mirando a la derecha. */
function showBubble(dt: number) {
  const t = Transform.getMutableOrNull(bubble)
  if (!t) return
  if (heroBuffs.shield <= 0 || gs.phase !== 'playing') {
    if (t.scale.x !== 0) t.scale = Vector3.Zero()
    return
  }
  bubbleAge += dt
  const k = (gs.crouching ? BUBBLE.crouchScale : 1) * (1 + BUBBLE.pulse * Math.sin(bubbleAge * BUBBLE.pulseSpeed))
  t.position = Vector3.create(BUBBLE.offset * lastFacing, BUBBLE.y * (gs.crouching ? BUBBLE.crouchScale : 1), 0)
  t.scale = Vector3.create(BUBBLE.size * k, BUBBLE.size * k, 1)
}

/** El tiempo solo corre jugando; un duelo con Wolx o un cambio de escenario retiran los power-ups. */
function updateBuffs(dt: number) {
  if (gs.bossActive || gs.stage !== buffStage) {
    clearBuffs()
    buffStage = gs.stage
  }
  if (gs.phase === 'playing') {
    for (const kind of BUFF_KINDS) heroBuffs[kind] = Math.max(0, heroBuffs[kind] - dt)
  }
  showBubble(dt)
}

/** Guanteletes que el héroe viste siempre (item 0 de la colección). */
const GAUNTLETS_URN = 'urn:decentraland:matic:collections-v2:0x75e8860281572b0f401c8821140123874d37ccbf:0'

/** Añade los guanteletes si faltan; el perfil puede traer el URN con sufijo `:<tokenId>`. */
function withGauntlets(wearables: readonly string[] | undefined): string[] {
  const list = [...(wearables ?? [])]
  const has = list.some((w) => {
    const u = w.toLowerCase()
    return u === GAUNTLETS_URN || u.startsWith(GAUNTLETS_URN + ':')
  })
  if (!has) list.push(GAUNTLETS_URN)
  return list
}

/** Clona el look del jugador en cuanto el perfil está disponible. */
function avatarCloneSystem() {
  if (avatarReady) return
  const p = getPlayer()
  if (!p) return
  const av = p.avatar
  AvatarShape.createOrReplace(avatarH, {
    id: 'hero-' + p.userId,
    name: '',
    bodyShape: av?.bodyShapeUrn,
    skinColor: av?.skinColor,
    hairColor: av?.hairColor,
    eyeColor: av?.eyesColor,
    wearables: withGauntlets(p.wearables),
    emotes: []
  })
  avatarReady = true
  engine.removeSystem(avatarCloneSystem)
}

/**
 * Tween horizontal. El avatar no puede tener un tween TERMINADO mientras el
 * padre se mueve (el explorer lo deja clavado donde acabó), ni estrenar uno a
 * mitad de salto sin otro activo (conserva el retraso, incluso bajo el suelo).
 * - dir ≠ 0: carrera lineal.
 * - dir 0 con hold (aire o squat): tween quieto, el avatar va rígido con el padre.
 * - dir 0 sin hold: borrar tween (idle limpio del motor).
 */
function hTween(fromX: number, dir: number, speed: number, hold = false) {
  if (dir !== 0) {
    runBound = dir > 0 ? boundMax : boundMin
    const endX = runBound + dir * speed * RUN_OVERSHOOT
    Tween.createOrReplace(avatarH, {
      mode: Tween.Mode.Move({ start: Vector3.create(fromX, 0, 0), end: Vector3.create(endX, 0, 0) }),
      duration: Math.max(1, (Math.abs(endX - fromX) / speed) * 1000),
      easingFunction: EasingFunction.EF_LINEAR
    })
  } else if (hold) {
    stillTween(fromX, HOLD_MS)
  } else {
    Tween.deleteFrom(avatarH)
    Transform.getMutable(avatarH).position.x = fromX
  }
  runDir = dir
  runSpeed = speed
  holding = dir === 0 && hold
}

function stillTween(x: number, duration: number) {
  Tween.createOrReplace(avatarH, {
    mode: Tween.Mode.Move({ start: Vector3.create(x, 0, 0), end: Vector3.create(x, 0, 0) }),
    duration,
    easingFunction: EasingFunction.EF_LINEAR
  })
}

function vTweenUp(fromY: number, vy: number) {
  const t = vy / HERO.gravity
  apexY = fromY + (vy * vy) / (2 * HERO.gravity)
  Tween.createOrReplace(rootV, {
    mode: Tween.Mode.Move({
      start: Vector3.create(0, gs.floorY + fromY, LANE_Z),
      end: Vector3.create(0, gs.floorY + apexY, LANE_Z)
    }),
    duration: Math.max(1, t * 1000),
    easingFunction: EasingFunction.EF_EASEOUTQUAD
  })
  airPhase = 'up'
}

function vTweenDown(fromY: number) {
  const t = Math.sqrt((2 * Math.max(0.01, fromY)) / HERO.gravity)
  Tween.createOrReplace(rootV, {
    mode: Tween.Mode.Move({
      start: Vector3.create(0, gs.floorY + fromY, LANE_Z),
      end: Vector3.create(0, gs.floorY, LANE_Z)
    }),
    duration: Math.max(1, t * 1000),
    easingFunction: EasingFunction.EF_EASEINQUAD
  })
  airPhase = 'down'
}

/** Emote de ataque desde combat.ts: visible también corriendo (fusión Jog+Punch). */
export function heroAttackEmote(charged: boolean) {
  if (!avatarReady || gs.crouching) return
  if (!hero.grounded) {
    play('punch')               // aéreo: encadena sobre jump/fall; el scheduler devuelve fall
  } else if (hero.moving) {
    if (curEmote) play('runpunch') // encadena sobre RUN; si RUN se perdió, mejor no aparcar un intent
  } else {
    play(charged ? 'throw' : 'punch') // parado: la puerta pasa (blend 0)
  }
}

/** Gesto de parry (puño en alto) al reflejar el rayo; mismas reglas de encadenado que el daño. */
export function heroParryEmote() {
  if (!avatarReady || gs.crouching) return
  if (hero.grounded && hero.moving && !curEmote) return // corriendo sin cadena: no aparcar un intent
  play('parry')
}

/** Reacción de daño desde damagePlayer: encadena sobre lo que suene; el scheduler devuelve la cadena. */
export function heroHurtEmote() {
  if (!avatarReady) return
  if (hero.grounded && hero.moving && !curEmote) return // corriendo sin cadena: no aparcar un intent
  play('hurt')
}

/** Derribo al perder una vida: corta la carrera; en el aire cae sin control y el clip arranca al aterrizar. */
export function heroKnockdown() {
  squatT = 0
  hPendingT = 0
  gs.crouching = false
  if (hero.grounded) {
    play('knockdown') // emote antes que tween: encadena sobre RUN/sit o pasa la puerta parado
    knockT = PLAYER.knockdown
  } else {
    if (avatarReady) play('hurt')
    knockPending = true
  }
  hero.moving = false
  hTween(hero.x, 0, 0, !hero.grounded)
}

/** Segundos de derribo ya en el suelo (0 mientras cae): el insert coin (AR-205) se abre con el héroe tumbado. */
export function heroKnockElapsed(): number {
  return knockPending ? 0 : PLAYER.knockdown - knockT
}

/** Sin vidas: se sienta en el suelo (emote en bucle) mientras está abierto el diálogo de continuar. */
export function heroStayDown() {
  if (avatarReady) play('sit')
}

/** Al continuar: clip corto de levantarse y sin control durante `lockT` s. */
export function heroGetUp(lockT: number) {
  knockPending = false
  knockT = lockT
  if (avatarReady) play('land')
}

/** true mientras dura el derribo (hero.ts, combat.ts y la invulnerabilidad de player.ts lo leen). */
export function heroLocked(): boolean {
  return knockT > 0 || knockPending
}

export function heroPos(): Vector3 {
  return Vector3.create(hero.x, hero.y, LANE_Z)
}

/** Cambia los límites en X del héroe (pasillo, puerta abierta, arena del jefe). */
export function setHeroBounds(min: number, max: number) {
  boundMin = min
  boundMax = max
}

/** Para al héroe en seco (cinemáticas): fuera tween de carrera, agachado y salto pendiente. */
export function haltHero() {
  squatT = 0
  knockT = 0
  knockPending = false
  hPendingT = 0
  hero.moving = false
  gs.crouching = false
  gs.charging = false
  gs.charge = 0
  hTween(hero.x, 0, 0)
  Tween.deleteFrom(rootV)
  Transform.getMutable(rootV).position.y = gs.floorY + hero.y
}

/** Coloca al héroe en una x (atajos de prueba). */
export function placeHero(x: number, supports: typeof platforms = platforms) {
  platforms = supports
  knockT = 0
  knockPending = false
  hero.x = x
  hero.y = 0
  hero.vy = 0
  hero.grounded = true
  airPhase = 'none'
  Tween.deleteFrom(rootV)
  Transform.getMutable(rootV).position.y = gs.floorY
  teleportH(x)
}

function floorAt(x: number, ceiling: number) {
  let floor = 0
  for (const p of platforms) {
    if (x >= p.min && x <= p.max && p.y <= ceiling) floor = Math.max(floor, p.y)
  }
  return floor
}

export function resetHero() {
  boundMin = MIN_X
  boundMax = MAX_X
  haltHero()
  placeHero(6, [])
  gs.facing = 1
  squatT = 0
  hPendingT = 0
  curEmote = null
  emoteLeft = 0
  if (gs.crouching) gs.crouching = false
  // sin emote aquí: con el avatar llegando, el intent quedaría aparcado y saltaría tarde
}

onReset(clearBuffs)

/**
 * Teletransporte instantáneo del AvatarShape.
 * Escribir el Transform sin tween hace que el motor lo lleve CORRIENDO al
 * destino (SDKAvatarShapesMotionSystem, 4-10 m/s). Un tween activo cede el
 * control, así que un micro-tween con inicio = fin = destino lo planta ahí
 * en el acto; al completarse se queda quieto (el motor no vuelve a
 * interpolar un tween terminado).
 */
function teleportH(x: number) {
  stillTween(x, 1)
  runDir = 0
  runSpeed = 0
  holding = false
}

export function heroSystem(dt: number) {
  updateBuffs(dt)
  if (gs.phase !== 'playing') return

  if (knockT > 0) knockT -= dt
  const locked = heroLocked() // derribo: se ignora todo el input

  // ── input ──
  const left = !locked && inputSystem.isPressed(InputAction.IA_LEFT)
  const right = !locked && inputSystem.isPressed(InputAction.IA_RIGHT)
  const jumpPressed =
    !locked &&
    (inputSystem.isTriggered(InputAction.IA_JUMP, PointerEventType.PET_DOWN) ||
      inputSystem.isTriggered(InputAction.IA_FORWARD, PointerEventType.PET_DOWN)) // W también salta
  const jumpHeld = !locked && (inputSystem.isPressed(InputAction.IA_JUMP) || inputSystem.isPressed(InputAction.IA_FORWARD))

  // ── agacharse: quieto + emote sentado mantenido ──
  const wantCrouch = !locked && inputSystem.isPressed(InputAction.IA_BACKWARD) && hero.grounded
  if (wantCrouch && !gs.crouching) {
    gs.crouching = true
    hero.moving = false
    play('sit') // encadena sobre RUN si veníamos corriendo; desde parado pasa la puerta
  } else if (!wantCrouch && gs.crouching) {
    gs.crouching = false
    play('land') // levantarse: clip corto y vuelve la locomoción
  }

  // ── horizontal ──
  let dir = 0
  if (!gs.crouching && squatT <= 0) {
    if (right) dir += 1
    if (left) dir -= 1
  }
  if (dir !== 0) gs.facing = dir
  const speed = HERO.speed
  hero.x = Math.min(boundMax, Math.max(boundMin, hero.x + dir * speed * dt))
  // empujando contra un límite: mira hacia él, pero cuenta como parado
  if ((dir > 0 && hero.x >= boundMax) || (dir < 0 && hero.x <= boundMin)) dir = 0
  const wasMoving = hero.moving
  hero.moving = dir !== 0
  const wasAirborne = !hero.grounded
  if (hero.grounded && platforms.length > 0) {
    const support = floorAt(hero.x, hero.y + 0.16)
    if (support < hero.y - 0.16) {
      hero.grounded = false
      jumpsLeft = 1
      vTweenDown(hero.y)
    } else if (support !== hero.y) {
      hero.y = support
      Transform.getMutable(rootV).position.y = gs.floorY + support
    }
  }

  // arrancar a correr desde parado: emote RUN ya, tween 3 frames después
  // (así el intent entra con blend 0 antes de que el avatar se mueva)
  if (!wasMoving && hero.moving && hero.grounded && !curEmote) {
    play('run')
    hPendingT = 0.05
  }

  // ── salto ──
  if (hero.grounded) {
    hero.coyote = HERO.coyote
    jumpsLeft = 2
  } else hero.coyote -= dt
  if (jumpPressed && !gs.crouching && squatT <= 0) {
    if (hero.grounded && hero.coyote > 0) {
      // corriendo con un emote sonando (p.ej. RUN) el salto encadena al instante
      const instant = curEmote !== null && runDir !== 0
      jumpsLeft = 1
      play('jump')
      if (instant) {
        jumpCut = false
        launch()
      } else {
        // desde parado: mini-squat para que el intent entre con blend 0 y el
        // tween de sostén esté activo antes de que el padre suba
        squatT = 0.09
        hPendingT = 0
        dir = 0
      }
    } else if (!hero.grounded && jumpsLeft === 1) {
      hero.vy = HERO.jumpVy * 0.92
      jumpsLeft = 0
      jumpCut = false
      riseT = 0
      sfx('djump')
      play('jump')
      vTweenUp(hero.y, hero.vy)
      spawnPop(hero.x, hero.y + 0.3, Color3.create(0.5, 0.9, 1), 0.7)
    }
  }
  if (squatT > 0) {
    squatT -= dt
    if (squatT <= 0) {
      jumpCut = false
      launch()
    }
  }

  // ── gravedad / arco ──
  if (!hero.grounded) {
    riseT += dt
    if (!jumpHeld && !jumpCut && riseT >= MIN_RISE_T && hero.vy > CUT_VY && airPhase === 'up') {
      // sigue subiendo: nuevo tween de subida hasta el ápice recortado; el cruce
      // vy ≤ 0 de abajo pone 'fall' + vTweenDown como en el salto completo
      hero.vy = CUT_VY
      jumpCut = true
      vTweenUp(hero.y, hero.vy)
    }
    const prevVy = hero.vy
    const prevY = hero.y
    hero.vy -= HERO.gravity * dt
    hero.y += hero.vy * dt
    if (prevVy > 0 && hero.vy <= 0 && airPhase === 'up') {
      play('fall')
      vTweenDown(hero.y)
    }
    const floor = floorAt(hero.x, prevY + 0.02)
    if (hero.vy <= 0 && hero.y <= floor) {
      hero.y = floor
      hero.vy = 0
      hero.grounded = true
      if (airPhase !== 'none') {
        sfx('land')
        play('land')
        Tween.deleteFrom(rootV)
        Transform.getMutable(rootV).position.y = gs.floorY + floor
        airPhase = 'none'
      }
      if (knockPending) {
        knockPending = false
        knockT = PLAYER.knockdown
        play('knockdown') // encadena sobre fall/land: el derribo empieza en el suelo
      }
    }
  }

  // tween horizontal: carrera (retrasada al arrancar), sostén en el aire o ninguno
  const hold = dir === 0 && (squatT > 0 || wasAirborne || !hero.grounded)
  if (dir === 0) hPendingT = 0
  if (hPendingT > 0) hPendingT -= dt
  const stale =
    dir !== runDir ||
    hold !== holding ||
    (dir !== 0 && (speed !== runSpeed || runBound !== (dir > 0 ? boundMax : boundMin)))
  if (hPendingT <= 0 && stale) hTween(hero.x, dir, speed, hold)

  // un write-back tardío del tween vertical puede pisar el aterrizaje: reafirmar el soporte
  const supportY = gs.floorY + hero.y
  if (hero.grounded && Math.abs(Transform.get(rootV).position.y - supportY) > 0.001) {
    Transform.getMutable(rootV).position.y = supportY
  }

  // ── scheduler de emotes: nunca dejar morir la cadena donde hace falta ──
  if (emoteLeft !== Infinity) emoteLeft -= dt
  if (curEmote && emoteLeft <= 0) curEmote = null
  if (!hero.grounded) {
    if (!curEmote || emoteLeft < CHAIN_MARGIN) play(hero.vy > 0 ? 'jump' : 'fall')
  } else if (hero.moving && !gs.crouching && speed === HERO.speed) {
    if (curEmote && emoteLeft < CHAIN_MARGIN) play('run')
  } else if (!hero.moving && !gs.crouching && curEmote === 'run') {
    play('land') // parar de correr: transición corta y a idle (machaca intents aparcados)
  } else if (gs.crouching && curEmote === 'hurt' && emoteLeft < CHAIN_MARGIN) {
    play('sit') // golpe agachado: volver a la pose mantenida
  }

  // facing: solo al cambiar
  if (gs.facing !== lastFacing) {
    lastFacing = gs.facing
    Transform.getMutable(avatarH).rotation = Quaternion.fromEulerDegrees(0, gs.facing > 0 ? 90 : -90, 0)
  }
}

function launch() {
  sfx('jump')
  hero.vy = HERO.jumpVy
  hero.grounded = false
  hero.coyote = 0
  riseT = 0
  vTweenUp(hero.y, hero.vy)
}
