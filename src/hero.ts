import { engine, Entity, Transform, inputSystem, InputAction, PointerEventType, AvatarShape, Tween, EasingFunction, MeshRenderer, Material } from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { getPlayer } from '@dcl/sdk/players'
import { gs } from './gameState'
import { spawnPop } from './projectiles'
import { HERO, LANE_Z, MIN_X, MAX_X } from './config'

/**
 * Héroe AvatarShape con locomoción nativa.
 *
 * Del código del unity-explorer (SDKAvatarShapesMotionSystem):
 * - Sin Tween, el engine interpola el avatar a 4-10 m/s con rubber-banding.
 * - Con un Tween Move activo cede el control: el avatar (parentado al
 *   transform de la entidad) sigue la posición 1:1, y las animaciones
 *   walk/jog/run se blendan por la velocidad real medida (>4 jog, >9.5 run).
 * - Por eso el AvatarShape lleva SIEMPRE un tween: el de carrera (lineal,
 *   8 m/s = jog nativo) o un "micro-tween" estacionario de 60s.
 * - El salto va en la entidad padre: una parábola física es cuadrática
 *   exacta, así que EASEOUTQUAD (subida) + EASEINQUAD (caída) reproducen
 *   el arco idéntico al integrador.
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
let avatarH: Entity      // hijo: AvatarShape + tween horizontal siempre activo
let avatarReady = false
export let chargeOrb: Entity

let runDir = 0                                  // dirección del tween de carrera activo
let runSpeed = 0
let jumpsLeft = 2                               // doble salto
let squatT = 0                                  // jump squat: ventana de blend 0 para que el emote entre
let airPhase: 'none' | 'up' | 'down' = 'none'
let apexY = 0
let jumpCut = false
let lastFacing = 1
let emoteTs = 1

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

/**
 * Tween horizontal: carrera lineal hacia el límite del pasillo.
 * Parado se BORRA el tween: el motor entra en su rama de snap
 * (distancia < épsilon → blend 0 = idle real + nuestro facing).
 */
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

// Clip de salto NATIVO: extraído de los .anim del unity-explorer
// (Jump_Start + Jump_Fall_Loop, convertidos a _emote.glb — sin root motion).
const JUMP_EMOTE = 'assets/asset-packs/jump_native/Jump_Native_emote.glb'
const FALL_EMOTE = 'assets/asset-packs/fall_native/Fall_Native_emote.glb'
const LAND_EMOTE = 'assets/asset-packs/land_native/Land_Native_emote.glb'

/**
 * Emote sobre el AvatarShape. Verificado in-world: en los AvatarShape los
 * emotes SOBREVIVEN al movimiento (la query de cancelación del explorer
 * exige componentes de input que solo tiene el jugador real), así que
 * también se ven corriendo. En el aire no (pisarían el emote de salto),
 * ni agachado (romperían la pose sentada).
 */
export function heroEmote(id: string) {
  if (!avatarReady || !hero.grounded || gs.crouching || hero.moving) return
  const a = AvatarShape.getMutable(avatarH)
  a.expressionTriggerId = id
  a.expressionTriggerTimestamp = emoteTs++
}

/**
 * REGLA REAL (ConsumeEmoteIntent del explorer): un emote de cuerpo entero
 * solo ARRANCA con el avatar quieto (MOVEMENT_BLEND ≤ 0.1, grounded) — si no,
 * el intent queda aparcado. PERO si ya hay un emote sonando, la puerta se
 * salta y el siguiente entra al instante (encadenado). Y el blend de los
 * AvatarShape no tiene amortiguación: cae a 0 al primer frame parado.
 *
 * Por eso: el salto abre con un "jump squat" de ~90ms (visual congelado →
 * blend 0 → el emote de salto entra seguro) y las demás fases (caída,
 * aterrizaje, doble salto) encadenan sin puerta.
 */
function jumpEmote() { triggerHero(JUMP_EMOTE) }
function fallEmote() { triggerHero(FALL_EMOTE) }
function triggerHero(id: string) {
  if (!avatarReady) return
  const a = AvatarShape.getMutable(avatarH)
  a.expressionTriggerId = id
  a.expressionTriggerTimestamp = emoteTs++
}

/**
 * "Parar" un emote en un AvatarShape: nunca con expressionTriggerId = ''
 * (deja el sistema de emotes en mal estado y los siguientes disparos no
 * suenan). En su lugar se reproduce el clip nativo de aterrizaje (0.27s),
 * que al terminar devuelve la locomoción solo.
 */
function stopHeroEmote() {
  if (!avatarReady) return
  const a = AvatarShape.getMutable(avatarH)
  a.expressionTriggerId = LAND_EMOTE
  a.expressionTriggerTimestamp = emoteTs++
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
  Tween.deleteFrom(rootV)
  const t = Transform.getMutable(rootV)
  t.position.y = 0
  Transform.getMutable(avatarH).position.x = hero.x
  hTween(hero.x, 0, 0)
  if (gs.crouching) { gs.crouching = false; stopHeroEmote() }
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

  // ── agacharse: quieto + emote mantenido ──
  const wantCrouch = inputSystem.isPressed(InputAction.IA_BACKWARD) && hero.grounded
  if (wantCrouch && !gs.crouching) {
    gs.crouching = true
    hero.moving = false
    heroEmote('sittingGround1')
  } else if (!wantCrouch && gs.crouching) {
    gs.crouching = false
    stopHeroEmote()
  }

  // ── horizontal (Shift = andar lento, velocidad intermedia real) ──
  let dir = 0
  if (!gs.crouching && squatT <= 0) {
    if (right) dir += 1
    if (left) dir -= 1
  }
  if (dir !== 0) gs.facing = dir
  hero.moving = dir !== 0
  const speed = inputSystem.isPressed(InputAction.IA_MODIFIER) ? HERO.walkSpeed : HERO.speed
  hero.x = Math.min(MAX_X, Math.max(MIN_X, hero.x + dir * speed * dt))

  // ── salto / gravedad (lógica) + tweens (visual) ──
  if (hero.grounded) {
    hero.coyote = HERO.coyote
    jumpsLeft = 2
  } else hero.coyote -= dt
  if (jumpPressed && !gs.crouching && squatT <= 0) {
    if (hero.grounded && hero.coyote > 0) {
      // jump squat: visual congelado unos frames para que el intent entre con blend 0
      squatT = 0.09
      jumpsLeft = 1
      jumpEmote()
      hTween(hero.x, 0, 0) // parar el tween de carrera: el avatar se planta
    } else if (!hero.grounded && jumpsLeft === 1) {
      // doble salto: encadena sobre el emote en curso, sin squat
      hero.vy = HERO.jumpVy * 0.92
      jumpsLeft = 0
      jumpCut = false
      jumpEmote()
      vTweenUp(hero.y, hero.vy)
      spawnPop(hero.x, hero.y + 0.3, Color3.create(0.5, 0.9, 1), 0.7)
    }
  }
  if (squatT > 0) {
    squatT -= dt
    if (squatT <= 0) {
      // despegue real al salir del squat
      hero.vy = HERO.jumpVy
      hero.grounded = false
      hero.coyote = 0
      jumpCut = false
      vTweenUp(hero.y, hero.vy)
    }
  }
  if (!hero.grounded) {
    if (!jumpHeld && hero.vy > 3 && !jumpCut) {
      // corte seco: pasamos ya a fase de caída (re-disparar el mismo emote
      // de salto en frames seguidos lo rompe; la caída usa otro id)
      hero.vy = 0
      jumpCut = true
      fallEmote()
      vTweenDown(hero.y)
    }
    const prevVy = hero.vy
    hero.vy -= HERO.gravity * dt
    hero.y += hero.vy * dt
    if (prevVy > 0 && hero.vy <= 0 && airPhase === 'up') {
      fallEmote()
      vTweenDown(hero.y)
    }
    if (hero.y <= 0) {
      hero.y = 0
      hero.vy = 0
      hero.grounded = true
      if (airPhase !== 'none') {
        Tween.deleteFrom(rootV)
        Transform.getMutable(rootV).position.y = 0
        airPhase = 'none'
        stopHeroEmote()
      }
    }
  }

  // reemitir tween horizontal solo al cambiar dirección o velocidad
  if (dir !== runDir || (dir !== 0 && speed !== runSpeed)) hTween(hero.x, dir, speed)

  // facing: solo al cambiar (escrituras por frame cancelarían emotes)
  if (gs.facing !== lastFacing) {
    lastFacing = gs.facing
    Transform.getMutable(avatarH).rotation = Quaternion.fromEulerDegrees(0, gs.facing > 0 ? 90 : -90, 0)
  }

  // orbe de carga
  const orb = Transform.getMutable(chargeOrb)
  const s = gs.charging ? (0.25 + 0.55 * Math.min(1, gs.charge / 1.2)) : 0
  orb.scale.x = orb.scale.y = orb.scale.z = s
}
