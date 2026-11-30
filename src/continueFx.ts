import { engine, Entity, Transform, MeshRenderer, Tween, TweenSequence, EasingFunction } from '@dcl/sdk/ecs'
import { Color3, Quaternion, Vector3 } from '@dcl/sdk/math'
import { setFxMaterial } from './fxSprite'

/**
 * Columna de luz vertical sobre el héroe al continuar (AR-205). Reutiliza las texturas del rayo
 * (beam_core es horizontal: el plano se gira 90° en Z) en el cian del héroe.
 */
const CYAN = Color3.create(0.35, 0.9, 1)
const HEIGHT = 7
const LIFE = 1.5
const UPRIGHT = Quaternion.fromEulerDegrees(0, 0, 90)
const FLAT = Quaternion.fromEulerDegrees(90, 0, 0)

function sprite(parent: Entity, tex: string, position: Vector3, rotation: Quaternion, from: Vector3, to: Vector3, alpha: number, glow: number) {
  const e = engine.addEntity()
  Transform.create(e, { parent, position, rotation, scale: from })
  MeshRenderer.setPlane(e)
  setFxMaterial(e, tex, CYAN, alpha, glow)
  const shrink = Vector3.create(to.x, 0, to.z)
  Tween.create(e, { mode: Tween.Mode.Scale({ start: from, end: to }), duration: 220, easingFunction: EasingFunction.EF_EASEOUTQUAD })
  TweenSequence.create(e, {
    sequence: [
      { mode: Tween.Mode.Scale({ start: to, end: to }), duration: (LIFE - 0.6) * 1000, easingFunction: EasingFunction.EF_LINEAR },
      { mode: Tween.Mode.Scale({ start: to, end: shrink }), duration: 350, easingFunction: EasingFunction.EF_EASEINQUAD }
    ]
  })
}

/** `hero` = heroPos() (y relativa al suelo del tramo); `floorY` = gs.floorY. */
export function continueFx(hero: Vector3, floorY: number) {
  const root = engine.addEntity()
  Transform.create(root, { position: Vector3.create(hero.x, floorY + hero.y, hero.z - 0.3) })
  // X local del plano girado = alto de la columna; Y local = grosor
  sprite(root, 'beam_core', Vector3.create(0, HEIGHT / 2, 0), UPRIGHT,
    Vector3.create(HEIGHT, 0.05, 1), Vector3.create(HEIGHT, 1.1, 1), 1, 2.2)
  sprite(root, 'beam_core', Vector3.create(0, HEIGHT / 2, 0.02), UPRIGHT,
    Vector3.create(HEIGHT, 0.2, 1), Vector3.create(HEIGHT, 2.6, 1), 0.4, 0.9)
  sprite(root, 'beam_ring', Vector3.create(0, 0.05, 0.3), FLAT,
    Vector3.create(0.3, 0.3, 1), Vector3.create(2.4, 2.4, 1), 0.9, 1.6)
  sprite(root, 'beam_flash', Vector3.create(0, 1, -0.05), Quaternion.Identity(),
    Vector3.create(0.4, 0.4, 1), Vector3.create(2, 2, 1), 0.8, 1.8)
  let t = 0
  const system = (dt: number) => {
    t += dt
    if (t < LIFE) return
    engine.removeSystem(system)
    engine.removeEntityWithChildren(root)
  }
  engine.addSystem(system)
}
