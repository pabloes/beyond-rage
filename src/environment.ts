import { engine, Skybox, SkyboxTime, Sun, EnvironmentFog } from '@dcl/sdk/ecs'
import { Color4, Vector3 } from '@dcl/sdk/math'
import type { Stage } from './gameState'

/** Gradiente de un solo color: el cielo queda clavado a esta hora. */
const flat = (r: number, g: number, b: number) => ({ keys: [{ time: 0, color: Color4.create(r, g, b, 1) }] })

/**
 * Atardecer violeta del castillo y la grieta.
 *
 * Sin esto el muro sale casi negro: mira a -Z y a las 19:10 el sol del motor le da
 * por detras. Aqui se fija la direccion del sol para que entre de frente-izquierda
 * (como en la referencia) y se suben los colores del cielo, que en DCL SON la luz
 * ambiente (zenith/horizon/nadir), no un campo aparte.
 */
const SUNSET = {
  sky: {
    skyColors: {
      zenith: flat(0.50, 0.44, 0.78),   // ambiente desde arriba: violeta
      horizon: flat(0.86, 0.74, 0.88),  // ambiente del ecuador: lila claro
      nadir: flat(0.40, 0.33, 0.44),    // rebote del suelo
      rim: flat(1.05, 0.74, 0.86)       // brillo de horizonte, rosado
    },
    clouds: { opacity: 0.6, speed: 0.004, color: flat(1.0, 0.88, 0.92) },
    stars: { brightness: 1.2 }
  },
  // casi blanco a proposito: si el sol tambien es naranja, la piedra rosa se vuelve
  // terracota y los pebeteros dejan de destacar como unico foco calido
  sun: { color: flat(1.0, 0.90, 0.84), visible: true, intensity: 1.25 },
  fog: { color: flat(0.64, 0.56, 0.76), density: 0.016 } // bruma suave: separa el telon del fondo del muro
}

/** Interior de Wolx: casi negro con tinte rojo, para que manden los emisivos del escenario. */
const INSIDE_WOLX: typeof SUNSET = {
  sky: {
    skyColors: {
      zenith: flat(0.02, 0.005, 0.008),
      horizon: flat(0.06, 0.008, 0.012),
      nadir: flat(0.01, 0.002, 0.004),
      rim: flat(0.12, 0.01, 0.02)
    },
    clouds: { opacity: 0, speed: 0, color: flat(0, 0, 0) },
    stars: { brightness: 0 }
  },
  sun: { color: flat(1.0, 0.72, 0.7), visible: false, intensity: 2.2 },
  fog: { color: flat(0.05, 0.005, 0.01), density: 0.01 }
}

/**
 * Skybox/Sun/EnvironmentFog solo los aplica el cliente de escritorio; en movil y en
 * Bevy se ve el cielo normal, asi que nada de esto es critico para jugar.
 */
export function applyStageEnvironment(stage: Stage) {
  const look = stage === 'interior' ? INSIDE_WOLX : SUNSET
  Skybox.createOrReplace(engine.RootEntity, look.sky)
  Sun.createOrReplace(engine.RootEntity, {
    ...look.sun,
    // la luz viaja hacia +X/+Z y hacia abajo => sol delante-izquierda del jugador,
    // justo lo que hace falta para que ilumine la cara vista del muro
    direction: Vector3.create(0.42, -0.52, 0.74)
  })
  EnvironmentFog.createOrReplace(engine.RootEntity, look.fog)
}

export function setupEnvironment() {
  SkyboxTime.createOrReplace(engine.RootEntity, { fixedTime: 59000 }) // 16:23: NO es la hora que se ve (el cielo lo pintan
  // los skyColors) sino la que decide cuanta luz da el sol, porque Sun.intensity
  // multiplica la intensidad propia de la hora: pasadas las 19:00 el sol ya no ilumina nada.
  applyStageEnvironment('castle')
}
