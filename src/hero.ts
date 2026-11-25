import { engine, Entity, Transform, inputSystem, InputAction, PointerEventType, AvatarShape, Tween, EasingFunction, MeshRenderer, Material } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { getPlayer } from '@dcl/sdk/players'
import { gs } from './gameState'
import { HERO, LANE_Z, MIN_X, MAX_X } from './config'
import { spawnPop } from './projectiles'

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

let rootV: Entity        // padre: tweens verticales (saltos)
let avatarH: Entity      // hijo: AvatarShape + tween horizontal de carrera
let avatarReady = false
export let chargeOrb: Entity

let runDir = 0
let runSpeed = 0
let jumpsLeft = 2
let airPhase: 'none' | 'up' | 'down' = 'none'
let apexY = 0
let jumpCut = false
let lastFacing = 1
let emoteTs = 1
let squatT = 0           // mini-anticipación solo para el salto desde parado
let hPendingT = 0        // retraso de 2-3 frames del tween al arrancar a correr
let hPendingDir = 0
let hPendingSpeed = 0

// ── catálogo de emotes del héroe ──
const EMOTES = {
  jump:     { id: 'assets/asset-packs/jump_native/Jump_Native_emote.glb', dur: 0.86 },
  fall:     { id: 'assets/asset-packs/fall_native/Fall_Native_emote.glb', dur: 1.33 },
  land:     { id: 'assets/asset-packs/land_native/Land_Native_emote.glb', dur: 0.26 },
  run:      { id: 'assets/asset-packs/run_native/Run_Native_emote.glb', dur: 3.28 },
  runpunch: { id: 'assets/asset-packs/run_punch/Run_Punch_emote.glb', dur: 0.82 },
  sit:      { id: 'sittingGround1', dur: Infinity },
  punch:    { id: 'punch', dur: 1.1 },
  throw:    { id: 'throw', dur: 1.3 }
} as const
type EmoteKey = keyof typeof EMOTES

let curEmote: EmoteKey | null = null
let emoteLeft = 0
const CHAIN_MARGIN = 0.15 // re-encadenar antes de que el clip actual muera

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

  chargeOrb = engine.addEntity()
  Transform.create(chargeOrb, { parent: avatarH, position: Vector3.create(0.25, 1.0, 0.55), scale: Vector3.Zero() })
  MeshRenderer.setSphere(chargeOrb)
  Material.setPbrMaterial(chargeOrb, {
    albedoColor: Color4.create(1, 0.3, 1, 0.8),
    emissiveColor: Color3.create(1, 0.4, 1),
    emissiveIntensity: 2.5
  })
  engine.addSystem(avatarCloneSystem)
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
    wearables: p.wearables ?? [],
    emotes: []
  })
  avatarReady = true
  engine.removeSystem(avatarCloneSystem)
}

/** Tween horizontal: carrera lineal; dir 0 = borrar tween (idle limpio del motor). */
function hTween(fromX: number, dir: number, speed: number) {
  if (dir !== 0) {
    const endX = dir > 0 ? MAX_X : MIN_X
    const dist = Math.abs(endX - fromX)
    Tween.createOrReplace(avatarH, {
      mode: Tween.Mode.Move({ start: Vector3.create(fromX, 0, 0), end: Vector3.create(endX, 0, 0) }),
      duration: Math.max(1, (dist / speed) * 1000),
      easingFunction: EasingFunction.EF_LINEAR
    })
  } else {
    Tween.deleteFrom(avatarH)
    Transform.getMutable(avatarH).position.x = fromX
  }
  runDir = dir
  runSpeed = speed
}

function vTweenUp(fromY: number, vy: number) {
  const t = vy / HERO.gravity
  apexY = fromY + (vy * vy) / (2 * HERO.gravity)
  Tween.createOrReplace(rootV, {
    mode: Tween.Mode.Move({ start: Vector3.create(0, fromY, LANE_Z), end: Vector3.create(0, apexY, LANE_Z) }),
    duration: Math.max(1, t * 1000),
    easingFunction: EasingFunction.EF_EASEOUTQUAD
  })
  airPhase = 'up'
}

function vTweenDown(fromY: number) {
  const t = Math.sqrt((2 * Math.max(0.01, fromY)) / HERO.gravity)
  Tween.createOrReplace(rootV, {
    mode: Tween.Mode.Move({ start: Vector3.create(0, fromY, LANE_Z), end: Vector3.create(0, 0, LANE_Z) }),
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

export function heroPos(): Vector3 {
  return Vector3.create(hero.x, hero.y, LANE_Z)
}

export function resetHero() {
  hero.x = 6
  hero.y = 0
  hero.vy = 0
  hero.grounded = true
  gs.facing = 1
  airPhase = 'none'
  squatT = 0
  hPendingT = 0
  curEmote = null
  emoteLeft = 0
  Tween.deleteFrom(rootV)
  Transform.getMutable(rootV).position.y = 0
  teleportH(hero.x)
  if (gs.crouching) gs.crouching = false
  // sin emote aquí: con el avatar llegando, el intent quedaría aparcado y saltaría tarde
}

/**
 * Teletransporte instantáneo del AvatarShape.
 * Escribir el Transform sin tween hace que el motor lo lleve CORRIENDO al
 * destino (SDKAvatarShapesMotionSystem, 4-10 m/s). Un tween activo cede el
 * control, así que un micro-tween con inicio = fin = destino lo planta ahí
 * en el acto; al completarse se queda quieto (el motor no vuelve a
 * interpolar un tween terminado).
 */
function teleportH(x: number) {
  Tween.createOrReplace(avatarH, {
    mode: Tween.Mode.Move({ start: Vector3.create(x, 0, 0), end: Vector3.create(x, 0, 0) }),
    duration: 1,
    easingFunction: EasingFunction.EF_LINEAR
  })
  runDir = 0
  runSpeed = 0
}

export function heroSystem(dt: number) {
  if (gs.phase !== 'playing') return

  // ── input ──
  const left = inputSystem.isPressed(InputAction.IA_LEFT)
  const right = inputSystem.isPressed(InputAction.IA_RIGHT)
  const jumpPressed =
    inputSystem.isTriggered(InputAction.IA_JUMP, PointerEventType.PET_DOWN) ||
    inputSystem.isTriggered(InputAction.IA_FORWARD, PointerEventType.PET_DOWN) // W también salta
  const jumpHeld = inputSystem.isPressed(InputAction.IA_JUMP) || inputSystem.isPressed(InputAction.IA_FORWARD)

  // ── agacharse: quieto + emote sentado mantenido ──
  const wantCrouch = inputSystem.isPressed(InputAction.IA_BACKWARD) && hero.grounded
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
  const wasMoving = hero.moving
  hero.moving = dir !== 0
  const speed = inputSystem.isPressed(InputAction.IA_MODIFIER) ? HERO.walkSpeed : HERO.speed
  hero.x = Math.min(MAX_X, Math.max(MIN_X, hero.x + dir * speed * dt))

  // arrancar a correr desde parado: emote RUN ya, tween 3 frames después
  // (así el intent entra con blend 0 antes de que el avatar se mueva)
  if (!wasMoving && hero.moving && hero.grounded && !curEmote) {
    play('run')
    hPendingT = 0.05
    hPendingDir = dir
    hPendingSpeed = speed
  }

  // ── salto ──
  if (hero.grounded) {
    hero.coyote = HERO.coyote
    jumpsLeft = 2
  } else hero.coyote -= dt
  if (jumpPressed && !gs.crouching && squatT <= 0) {
    if (hero.grounded && hero.coyote > 0) {
      if (curEmote) {
        // con un emote sonando (p.ej. RUN) el salto encadena al instante
        jumpsLeft = 1
        jumpCut = false
        play('jump')
        launch()
      } else {
        // desde parado: mini-squat para que el intent entre con blend 0
        squatT = 0.09
        jumpsLeft = 1
        play('jump')
        hTween(hero.x, 0, 0)
      }
    } else if (!hero.grounded && jumpsLeft === 1) {
      hero.vy = HERO.jumpVy * 0.92
      jumpsLeft = 0
      jumpCut = false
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
    if (!jumpHeld && hero.vy > 3 && !jumpCut) {
      hero.vy = 0
      jumpCut = true
      play('fall')
      vTweenDown(hero.y)
    }
    const prevVy = hero.vy
    hero.vy -= HERO.gravity * dt
    hero.y += hero.vy * dt
    if (prevVy > 0 && hero.vy <= 0 && airPhase === 'up') {
      play('fall')
      vTweenDown(hero.y)
    }
    if (hero.y <= 0) {
      hero.y = 0
      hero.vy = 0
      hero.grounded = true
      if (airPhase !== 'none') {
        play('land')
        Tween.deleteFrom(rootV)
        Transform.getMutable(rootV).position.y = 0
        airPhase = 'none'
      }
    }
  }

  // tween de arranque retrasado
  if (hPendingT > 0) {
    hPendingT -= dt
    if (hPendingT <= 0) hTween(hero.x, hPendingDir, hPendingSpeed)
  } else if (dir !== runDir || (dir !== 0 && speed !== runSpeed)) {
    hTween(hero.x, dir, speed)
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
  }

  // facing: solo al cambiar
  if (gs.facing !== lastFacing) {
    lastFacing = gs.facing
    Transform.getMutable(avatarH).rotation = Quaternion.fromEulerDegrees(0, gs.facing > 0 ? 90 : -90, 0)
  }

  // orbe de carga
  const orb = Transform.getMutable(chargeOrb)
  const s = gs.charging ? (0.25 + 0.55 * Math.min(1, gs.charge / 1.2)) : 0
  orb.scale.x = orb.scale.y = orb.scale.z = s
}

function launch() {
  hero.vy = HERO.jumpVy
  hero.grounded = false
  hero.coyote = 0
  vTweenUp(hero.y, hero.vy)
}
