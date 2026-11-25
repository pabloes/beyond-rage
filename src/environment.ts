import { engine, Skybox, SkyboxTime, Sun, EnvironmentFog } from '@dcl/sdk/ecs'
import { Color4, Vector3 } from '@dcl/sdk/math'

/** Gradiente de un solo color: el cielo queda clavado a esta hora. */
const flat = (c: Color4) => ({ keys: [{ time: 0, color: c }] })

/**
 * Atardecer violeta del castillo.
 *
 * Sin esto el muro sale casi negro: mira a -Z y a las 19:10 el sol del motor le da
 * por detras. Aqui se fija la direccion del sol para que entre de frente-izquierda
 * (como en la referencia) y se suben los colores del cielo, que en DCL SON la luz
 * ambiente (zenith/horizon/nadir), no un campo aparte.
 *
 * Skybox/Sun/EnvironmentFog solo los aplica el cliente de escritorio; en movil y en
 * Bevy se ve el cielo normal, asi que nada de esto es critico para jugar.
 */
export function setupEnvironment() {
  SkyboxTime.createOrReplace(engine.RootEntity, { fixedTime: 59000 }) // 16:23: NO es la hora que se ve (el cielo lo pintan
  // los skyColors de abajo) sino la que decide cuanta luz da el sol, porque Sun.intensity
  // multiplica la intensidad propia de la hora: pasadas las 19:00 el sol ya no ilumina nada.

  Skybox.createOrReplace(engine.RootEntity, {
    skyColors: {
      zenith:  flat(Color4.create(0.50, 0.44, 0.78, 1)),  // ambiente desde arriba: violeta
      horizon: flat(Color4.create(0.86, 0.74, 0.88, 1)),  // ambiente del ecuador: lila claro
      nadir:   flat(Color4.create(0.40, 0.33, 0.44, 1)),  // rebote del suelo
      rim:     flat(Color4.create(1.05, 0.74, 0.86, 1))   // brillo de horizonte, rosado
    },
    clouds: { opacity: 0.6, speed: 0.004, color: flat(Color4.create(1.0, 0.88, 0.92, 1)) },
    stars: { brightness: 1.2 }
  })

  Sun.createOrReplace(engine.RootEntity, {
    // casi blanco a proposito: si el sol tambien es naranja, la piedra rosa se vuelve
    // terracota y los pebeteros dejan de destacar como unico foco calido
    color: flat(Color4.create(1.0, 0.90, 0.84, 1)),
    visible: true,
    intensity: 1.25,
    // la luz viaja hacia +X/+Z y hacia abajo => sol delante-izquierda del jugador,
    // justo lo que hace falta para que ilumine la cara vista del muro
    direction: Vector3.create(0.42, -0.52, 0.74)
  })

  EnvironmentFog.createOrReplace(engine.RootEntity, {
    color: flat(Color4.create(0.64, 0.56, 0.76, 1)),
    density: 0.016   // bruma suave: separa el telon del fondo del muro
  })
}
