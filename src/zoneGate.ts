import { engine, Entity, GltfContainer, Material, MeshRenderer, Transform } from '@dcl/sdk/ecs'
import { Vector3 } from '@dcl/sdk/math'
import { LANE_Z } from './config'

/** x del módulo throne_portal (tools/castle_layout.py): la reja va dentro de su vano. */
export const GATE_X = 64.35
/** Debe coincidir con LIFT de tools/gen_throne_gate.py: subida, la reja encaja en la ojiva. */
const GATE_LIFT = 4.4
const GATE_TIME = 0.5
const COLLIDER_Y = { closed: 2, open: -3 }

let gate: Entity | undefined
let open = false
let lift = 0

export function initializeZoneGate() {
  if (gate !== undefined) return
  const door = engine.getEntityOrNullByName('Boss Door')
  if (!door) return

  // «Boss Door» solo aporta el collider; lo visible es el rastrillo.
  MeshRenderer.deleteFrom(door)
  Material.deleteFrom(door)
  gate = engine.addEntity()
  GltfContainer.create(gate, {
    src: 'assets/Models/castle/throne_gate.gltf',
    visibleMeshesCollisionMask: 0,
    invisibleMeshesCollisionMask: 0
  })
  engine.addSystem(gateSystem)
  setZoneGateOpen(false, true)
}

/** Devuelve true si el estado cambia. `instant` salta la animación (reinicio). */
export function setZoneGateOpen(value: boolean, instant = false): boolean {
  if (gate === undefined) return false
  const changed = open !== value
  open = value
  if (instant) placeGate(open ? GATE_LIFT : 0)

  const door = engine.getEntityOrNullByName('Boss Door')
  if (door) {
    const position = Transform.getMutable(door).position
    position.x = GATE_X
    position.y = open ? COLLIDER_Y.open : COLLIDER_Y.closed
  }
  return changed
}

function placeGate(y: number) {
  lift = y
  Transform.createOrReplace(gate!, { position: Vector3.create(GATE_X, lift, LANE_Z) })
}

function gateSystem(dt: number) {
  const target = open ? GATE_LIFT : 0
  if (lift === target) return
  const step = GATE_LIFT / GATE_TIME * dt
  placeGate(lift < target ? Math.min(target, lift + step) : Math.max(target, lift - step))
}
