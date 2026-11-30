import { Billboard, BillboardMode, engine, Entity, Material, MaterialTransparencyMode, MeshRenderer, TextureWrapMode, Transform } from '@dcl/sdk/ecs'
import { Color3, Color4, Vector3 } from '@dcl/sdk/math'
import { BUFFS, BuffKind, COMBAT, DEV_BUFF_DROPS, LANE_Z, MAX_X, MIN_X, PICKUPS } from './config'
import { gs, onReset, Stage } from './gameState'
import { playerPos } from './player'
import { grantBuff } from './hero'
import { spawnPop } from './projectiles'
import { sfx } from './sfx'
import { coinMultiplier } from './runStats'

const COLORS = {
  coin: Color3.create(0.35, 0.9, 1), // #59E6FF
  power: Color3.create(1, 0.3, 1), // #FF4DFF
  health: Color3.create(0.49, 1, 0.23), // #7CFF3A
  shield: Color3.create(0.35, 0.9, 1),
  triple: Color3.create(1, 0.3, 1)
}
// Solo visual: la recogida y la caída usan Pickup.y.
const HOLO = { alpha: 0.85, lift: 0.18, bob: 0.1, bobSpeed: 3, glow: 1.3, pulse: 0.35, pulseSpeed: 5, pulseSteps: 4 }
type PickupKind = keyof typeof COLORS
type Pickup = {
  entity: Entity
  kind: PickupKind
  stage: Stage
  zone: number
  interiorLimit?: number
  fallSpeed: number
  y: number
  age: number
  glowStep?: number
}

const pickups: Pickup[] = []
const KINDS = Object.keys(COLORS) as PickupKind[]
const pool: Record<PickupKind, Entity[]> = { coin: [], power: [], health: [], shield: [], triple: [] }
/** Turno de la rotación de power-ups: así salen todos antes de repetir. */
let nextBuff = 0

const isBuff = (kind: PickupKind): kind is BuffKind => kind in BUFFS
const HALF_SIZE = PICKUPS.size / 2

function createPickupSprite(kind: PickupKind) {
  const entity = engine.addEntity()
  Transform.create(entity, { position: Vector3.create(MIN_X, HALF_SIZE, LANE_Z), scale: Vector3.Zero() })
  MeshRenderer.setPlane(entity)
  Billboard.create(entity, { billboardMode: BillboardMode.BM_Y })
  const texture = Material.Texture.Common({ src: `assets/images/pickups/${kind}.png`, wrapMode: TextureWrapMode.TWM_CLAMP })
  // Las texturas de los power-ups ya vienen en sus colores: no se tiñen.
  const tint = isBuff(kind) ? Color3.White() : COLORS[kind]
  Material.setPbrMaterial(entity, {
    texture,
    emissiveTexture: texture,
    albedoColor: Color4.create(tint.r, tint.g, tint.b, HOLO.alpha),
    emissiveColor: tint,
    emissiveIntensity: HOLO.glow,
    transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
    castShadows: false
  })
  return entity
}

function animateHologram(pickup: Pickup, dt: number) {
  pickup.age += dt
  Transform.getMutable(pickup.entity).position.y = pickup.y + HOLO.lift + HOLO.bob * Math.sin(pickup.age * HOLO.bobSpeed)
  // Pulso por escalones: el material solo cambia, y el renderer solo cachea, unos pocos valores.
  const step = Math.round(Math.sin(pickup.age * HOLO.pulseSpeed) * HOLO.pulseSteps)
  if (step === pickup.glowStep) return
  pickup.glowStep = step
  const material = Material.getMutable(pickup.entity).material
  if (material?.$case === 'pbr') material.pbr.emissiveIntensity = HOLO.glow + HOLO.pulse * step / HOLO.pulseSteps
}

export function setupPickups() {
  for (const kind of KINDS) pool[kind].push(createPickupSprite(kind))
}

function rollKind(): PickupKind {
  const { coinChance, powerChance, buffChance, buffDrops } = PICKUPS
  const roll = DEV_BUFF_DROPS ? coinChance + powerChance : Math.random()
  if (roll < coinChance) return 'coin'
  if (roll < coinChance + powerChance) return 'power'
  if (roll < coinChance + powerChance + buffChance) return buffDrops[nextBuff++ % buffDrops.length]
  return 'health'
}

export function spawnPickup(x: number, y: number, enemyHomeX: number) {
  const kind = rollKind()
  const { stage, zone, floorY } = gs
  let min = MIN_X
  let max = MAX_X
  let interiorLimit: number | undefined
  if (stage === 'rift') [min, max] = PICKUPS.riftBounds
  if (stage === 'interior') {
    const { min: interiorMin, firstGate, secondGate } = PICKUPS.interiorBounds
    min = interiorMin
    interiorLimit = max = enemyHomeX < firstGate ? firstGate : secondGate
  }
  const entity = pool[kind].pop() ?? createPickupSprite(kind)
  const safeX = Math.min(max - HALF_SIZE, Math.max(min + HALF_SIZE, x))
  const spawnY = floorY + Math.max(HALF_SIZE, y)
  Transform.createOrReplace(entity, {
    position: Vector3.create(safeX, spawnY + HOLO.lift, LANE_Z - 0.3),
    scale: Vector3.create(PICKUPS.size, PICKUPS.size, 1)
  })
  pickups.push({ entity, kind, stage, zone, interiorLimit, fallSpeed: 0, y: spawnY, age: 0 })
}

function releasePickup(index: number) {
  const { entity, kind } = pickups[index]
  Transform.getMutable(entity).scale = Vector3.Zero()
  pool[kind].push(entity)
  pickups.splice(index, 1)
}

export function pickupSystem(dt: number) {
  if (pickups.length === 0) return
  const pp = gs.phase === 'playing' ? playerPos() : null
  const ground = gs.floorY + HALF_SIZE
  for (let i = pickups.length - 1; i >= 0; i--) {
    const p = pickups[i]
    if (p.stage !== gs.stage || p.zone !== gs.zone || (gs.stage === 'castle' && gs.bossActive) ||
      (p.interiorLimit !== undefined && pp && pp.x > p.interiorLimit)) {
      releasePickup(i)
      continue
    }
    if (pp && p.y > ground) {
      p.y = Math.max(ground, p.y - (p.fallSpeed + PICKUPS.gravity * dt / 2) * dt)
      p.fallSpeed += PICKUPS.gravity * dt
    }
    animateHologram(p, dt)
    if (!pp) continue
    const position = Transform.get(p.entity).position
    const relativeY = p.y - gs.floorY
    const heroHeight = gs.crouching ? PICKUPS.crouchHeight : PICKUPS.heroHeight
    if (Math.abs(pp.x - position.x) > PICKUPS.reachX ||
      pp.y > relativeY + HALF_SIZE || pp.y + heroHeight < relativeY - HALF_SIZE) continue

    if (p.kind === 'coin') gs.coins += coinMultiplier()
    else if (p.kind === 'power') gs.powerLevel = Math.min(COMBAT.powerScales.length - 1, gs.powerLevel + 1)
    else if (p.kind === 'health') gs.hp = Math.min(gs.maxHp, gs.hp + 1)
    else grantBuff(p.kind)
    sfx(p.kind === 'coin' ? 'click' : 'ready')
    spawnPop(position.x, relativeY, COLORS[p.kind], 0.6)
    releasePickup(i)
  }
}

onReset(() => {
  nextBuff = 0
  for (let i = pickups.length - 1; i >= 0; i--) releasePickup(i)
})
