import {
  engine,
  Entity,
  Transform,
  MeshRenderer,
  Material,
  MaterialTransparencyMode,
  VirtualCamera,
  MainCamera,
  EngineInfo,
  AudioSource,
  AssetLoad,
  UiCanvasInformation
} from '@dcl/sdk/ecs'
import { Color3, Color4, Quaternion, Vector3 } from '@dcl/sdk/math'
import { getPlayer } from '@dcl/sdk/players'
import { INTRO } from './config'
import { DEFERRED_TEXTURES } from './preloadTextures'
import { NEON_FONT, NEON_GLYPHS } from './neonFontMetrics'

/**
 * Cinemática de apertura montada en el motor (antes era intro_map.mp4).
 *
 * Mismo guion que tools/gen_intro_video.py: mapa de campaña, el héroe salta de
 * fase en fase, zoom al castillo y rótulo FINAL STAGE. La diferencia es que el
 * héroe lleva la imagen de cuerpo entero del avatar del jugador y todo el
 * movimiento va al compás de la música (132,5 BPM, medido sobre la pista).
 *
 * El mapa y los sprites son planos hijos de `world`; la "cámara" del mapa es
 * mover y escalar `world` delante de una VirtualCamera fija. Los rótulos y
 * fundidos van por la UI (hud.tsx lee `introUi`).
 */

const PROFILE_URL = 'https://peer.decentraland.org/lambdas/profiles'
const SCREEN = Vector3.create(32, 12, 16)
const DIST = 5
const FOV = 60
const VIEW_H = 2 * DIST * Math.tan(((FOV / 2) * Math.PI) / 180)
const VIEW_W = (VIEW_H * 16) / 9

// lienzo del arte (px). ROAD calca el trazo cian de map_bg.png (oculto tras el árbol
// y la muralla, ahí va interpolado); NODES: muelle, árbol, puente, muralla, puerta.
const SW = 1920
const SH = 1080
const NODES = [
  { x: 280, y: 652 }, { x: 590, y: 422 }, { x: 940, y: 627 }, { x: 1290, y: 488 }, { x: 1628, y: 428 }
]
// rótulo de cada nodo (centro, px del arte): junto a su lugar, libre de sello, halo y héroe
const LABELS = [
  { text: 'THE DOCKS', x: 370, y: 805 },
  // a la derecha del tronco: a la izquierda lo tapa el héroe en el muelle; más abajo se sale del encuadre del viaje
  { text: 'RED WOODS', x: 765, y: 598 },
  { text: 'THE BRIDGE', x: 940, y: 775 },
  { text: 'THE RAMPARTS', x: 1290, y: 612 },
  { text: 'THE CASTLE', x: 1710, y: 514 }
]
const LABEL_CAP = 26 // altura de mayúscula en px del arte
const LABEL_FONT = 'assets/images/ui/font/neon_white.png' // la de los diálogos (NeonText)
const ROAD: [number, number][] = [[280,652],[300,649],[325,645],[350,639],[374,628],[394,617],[413,603],[426,586],[435,565],[443,545],[453,525],[466,508],[479,494],[493,482],[503,462],[508,445],[525,432],[550,424],[590,422],[625,430],[650,445],[673,461],[684,476],[699,497],[718,514],[743,533],[763,550],[773,570],[785,592],[805,610],[829,622],[854,631],[880,635],[905,632],[925,629],[940,627],[960,628],[985,632],[1005,633],[1025,628],[1044,617],[1057,601],[1063,580],[1061,560],[1066,534],[1076,514],[1093,495],[1114,478],[1139,464],[1170,454],[1200,457],[1230,464],[1260,477],[1290,488],[1325,498],[1360,505],[1410,500],[1435,496],[1465,490],[1494,481],[1524,471],[1549,461],[1568,449],[1578,435],[1600,431],[1628,428]]
// zoom final: encuadre con el castillo entero y sitio del héroe sin tapar la puerta
const CASTLE_FOCUS = { x: 1628, y: 300 }
const HERO_END = { x: 1522, y: 480 }
// el Explorer oscurece los planos emisivos: ganancia para que el mapa se vea de día
const MAP_GLOW = 2.4
const MAP_GLOW_FINAL = 1.2 // se atenúa bajo el rótulo FINAL STAGE
const STAMP_GLOW = 1.6 // por debajo del mapa para que el rojo no se lave
const STAMP_PX = 124
const BODY_PAD = 0.17 // margen transparente bajo los pies de body.png (fracción del alto)

// guion en pulsos de la música
const BEAT = 60 / 132.5
const T_WIDE = 4 * BEAT
const PAUSE = 1 * BEAT
const LEG = 2 * BEAT // dos saltos por tramo
const LEGS = NODES.length - 1
const T_TRAVEL = LEGS * (PAUSE + LEG)
const T_ZOOM = 3 * BEAT
const T_FINAL = 6 * BEAT
const T_OUT = 1.5 * BEAT
const T0_TRAVEL = T_WIDE
const T0_ZOOM = T0_TRAVEL + T_TRAVEL
const T0_FINAL = T0_ZOOM + T_ZOOM
const T0_OUT = T0_FINAL + T_FINAL
const DUR = T0_OUT + T_OUT

/** Estado de los rótulos para hud.tsx (0..1). */
export const introUi = { title: 0, final: 0, flash: 0, black: 1 }

const clamp = (v: number, a = 0, b = 1) => (v < a ? a : v > b ? b : v)
const lerp = (a: number, b: number, t: number) => a + (b - a) * t
const ease = (t: number) => 0.5 - 0.5 * Math.cos(Math.PI * clamp(t))
function smooth(a: number, b: number, t: number) {
  const u = clamp((t - a) / (b - a))
  return u * u * (3 - 2 * u)
}

// recorrido parametrizado por longitud
const cum = [0]
for (let i = 1; i < ROAD.length; i++) {
  cum.push(cum[i - 1] + Math.hypot(ROAD[i][0] - ROAD[i - 1][0], ROAD[i][1] - ROAD[i - 1][1]))
}
const TOTAL = cum[cum.length - 1]
function roadAt(u: number): [number, number] {
  const d = clamp(u) * TOTAL
  let i = 1
  while (i < cum.length - 1 && cum[i] < d) i++
  const f = (d - cum[i - 1]) / (cum[i] - cum[i - 1] || 1)
  return [lerp(ROAD[i - 1][0], ROAD[i][0], f), lerp(ROAD[i - 1][1], ROAD[i][1], f)]
}
const NODE_U = NODES.map((n) => {
  let best = 0
  ROAD.forEach((p, i) => {
    if (Math.hypot(p[0] - n.x, p[1] - n.y) < Math.hypot(ROAD[best][0] - n.x, ROAD[best][1] - n.y)) best = i
  })
  return cum[best] / TOTAL
})

// px del arte → metros locales de `world`
const mx = (px: number) => (px / SW - 0.5) * VIEW_W
const my = (py: number) => (0.5 - py / SH) * VIEW_H
const mpx = (px: number) => (px / SW) * VIEW_W

// cutout = alpha test (bordes duros, escribe profundidad); si no, alpha blend.
function spriteMaterial(e: Entity, tex: ReturnType<typeof Material.Texture.Common>, cutout: boolean, tint = Color3.White()) {
  Material.setPbrMaterial(e, {
    texture: tex,
    emissiveTexture: tex,
    albedoColor: Color4.create(tint.r, tint.g, tint.b, 1),
    emissiveColor: tint,
    emissiveIntensity: 1,
    transparencyMode: cutout ? MaterialTransparencyMode.MTM_ALPHA_TEST : MaterialTransparencyMode.MTM_ALPHA_BLEND,
    alphaTest: 0.5,
    castShadows: false
  })
}

function sprite(parent: Entity, src: string, z: number, tint = Color3.White()): Entity {
  const e = engine.addEntity()
  Transform.create(e, { parent, position: Vector3.create(0, 0, z), scale: Vector3.Zero() })
  MeshRenderer.setPlane(e)
  spriteMaterial(e, Material.Texture.Common({ src }), false, tint)
  return e
}

function place(e: Entity, x: number, y: number, size: number, rotZ = 0) {
  const t = Transform.getMutable(e)
  t.position = Vector3.create(x, y, t.position.z)
  t.scale = Vector3.create(size, size, 1)
  t.rotation = Quaternion.fromEulerDegrees(0, 0, rotZ)
}

/**
 * Rótulo del mapa con la fuente de los diálogos (atlas de NeonText), en negro: un plano por letra
 * recortado por UV. El material básico usa el propio atlas como alphaTexture, que se lee por brillo:
 * queda solo el relleno blanco de la letra; el contorno y la sombra pintados se vuelven transparentes.
 */
function mapLabel(parent: Entity, text: string, x: number, y: number): Entity {
  const root = engine.addEntity()
  Transform.create(root, { parent, position: Vector3.create(mx(x), my(y), -0.005) })
  const { atlasW, atlasH, cellH, ascent, cap, space, track } = NEON_FONT
  const k = mpx(LABEL_CAP) / cap // metros por px del atlas
  const tex = Material.Texture.Common({ src: LABEL_FONT })
  let pen = 0
  for (const c of text) pen += NEON_GLYPHS[c]?.[4] ?? space
  pen = -(pen - track) / 2
  const cy = (ascent - cellH / 2 - cap / 2) * k // mayúscula centrada en (x, y)
  for (const c of text) {
    const g = NEON_GLYPHS[c]
    if (g) {
      const [gx, gy, w, bearing] = g
      const u0 = gx / atlasW
      const u1 = (gx + w) / atlasW
      const v0 = 1 - (gy + cellH) / atlasH
      const v1 = 1 - gy / atlasH
      // Comprobado en el Explorer: rc.159 usaba [u1,v1,u1,v0,u0,v0,u0,v1] y cada letra salía girada 180°
      // (E→Ǝ, la S seguía siendo S y la cursiva seguía inclinada a la derecha). Esto es su opuesto exacto.
      const quad = [u0, v0, u0, v1, u1, v1, u1, v0]
      const e = engine.addEntity()
      Transform.create(e, {
        parent: root,
        position: Vector3.create((pen + bearing + w / 2) * k, cy, 0),
        scale: Vector3.create(w * k, cellH * k, 1)
      })
      MeshRenderer.setPlane(e, [...quad, ...quad])
      Material.setBasicMaterial(e, { texture: tex, alphaTexture: tex, diffuseColor: Color4.Black(), castShadows: false })
    }
    pen += g?.[4] ?? space
  }
  return root
}

export function playIntroMap(done: () => void) {
  let started = false
  let finished = false
  let waited = 0
  let t = 0
  let faceSet = false
  let cam = { x: SW / 2, y: SH / 2, z: 1 }
  Object.assign(introUi, { title: 0, final: 0, flash: 0, black: 1 })

  const camEntity = engine.addEntity()
  Transform.create(camEntity, { position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z - DIST) })
  VirtualCamera.create(camEntity, {
    defaultTransition: { transitionMode: VirtualCamera.Transition.Time(0) },
    fov: FOV
  })
  MainCamera.createOrReplace(engine.CameraEntity, { virtualCameraEntity: camEntity })

  const backdrop = engine.addEntity()
  Transform.create(backdrop, {
    position: Vector3.create(SCREEN.x, SCREEN.y, SCREEN.z + 0.4),
    scale: Vector3.create(VIEW_W * 3, VIEW_H * 3, 0.1)
  })
  MeshRenderer.setBox(backdrop)
  Material.setBasicMaterial(backdrop, { diffuseColor: Color4.Black(), castShadows: false })

  const world = engine.addEntity()
  Transform.create(world, { position: SCREEN })
  const map = engine.addEntity()
  Transform.create(map, { parent: world, scale: Vector3.create(VIEW_W, VIEW_H, 1) })
  MeshRenderer.setPlane(map)
  // solo emisivo: el material básico oscurece el arte de día en el Explorer
  const mapTex = Material.Texture.Common({ src: 'assets/images/intro/map_bg.png' })
  Material.setPbrMaterial(map, {
    texture: mapTex,
    emissiveTexture: mapTex,
    albedoColor: Color4.Black(),
    emissiveColor: Color3.White(),
    emissiveIntensity: MAP_GLOW,
    metallic: 0,
    roughness: 1,
    specularIntensity: 0,
    castShadows: false
  })

  const stamps = NODES.slice(0, -1).map(() => sprite(world, 'assets/images/intro/stamp_cleared.png', -0.01))
  const ring = sprite(world, 'assets/images/fx/fractured-ring.png', -0.02, Color3.create(0.35, 0.9, 1))
  // marcador del jugador: imagen de su avatar, achatada; se activa cuando hay userId
  const face = engine.addEntity()
  Transform.create(face, { parent: world, position: Vector3.create(0, 0, -0.03), scale: Vector3.Zero() })
  MeshRenderer.setPlane(face)

  // solo emisivo y sin reflejos: la luz de la escena no aclara el rojo
  for (const e of stamps) {
    const m = Material.getMutable(e)
    if (m.material?.$case !== 'pbr') continue
    Object.assign(m.material.pbr, {
      albedoColor: Color4.Black(),
      emissiveIntensity: STAMP_GLOW,
      metallic: 0,
      roughness: 1,
      specularIntensity: 0
    })
  }

  const labels = LABELS.map((l) => mapLabel(world, l.text, l.x, l.y))
  const castleLabel = labels[labels.length - 1]

  const music = engine.addEntity()
  Transform.create(music, { position: SCREEN })
  AudioSource.create(music, { audioClipUrl: INTRO.music, playing: false, global: true, volume: INTRO.volume })

  // texturas pesadas del final: descarga en segundo plano, sin esperar ni leer su estado
  AssetLoad.create(engine.addEntity(), { assets: DEFERRED_TEXTURES })

  const stampAlpha: number[] = stamps.map(() => -1)
  function setAlpha(e: Entity, i: number, a: number) {
    if (Math.abs(stampAlpha[i] - a) < 0.02) return
    stampAlpha[i] = a
    const m = Material.getMutable(e)
    if (m.material?.$case === 'pbr') m.material.pbr.albedoColor = Color4.create(0, 0, 0, a)
  }

  // empieza con la cara de AvatarTexture; si el perfil publicado trae
  // snapshots.body (los invitados no tienen), cambia a cuerpo entero al llegar
  let fullBody = false
  function trySetFace() {
    const player = getPlayer()
    if (!player?.userId) return
    spriteMaterial(face, Material.Texture.Avatar({ userId: player.userId }), true)
    faceSet = true
    if (!player.isGuest) void loadBody(player.userId.toLowerCase())
  }
  async function loadBody(address: string) {
    try {
      const res = await fetch(`${PROFILE_URL}/${address}`)
      const data = await res.json()
      const src: unknown = data?.avatars?.[0]?.avatar?.snapshots?.body
      if (finished || typeof src !== 'string' || !src) return
      spriteMaterial(face, Material.Texture.Common({ src }), true)
      fullBody = true
    } catch (_e) {
      // se queda la cara
    }
  }

  engine.addSystem(introSystem)

  function introSystem(dt: number) {
    if (finished) return
    if (!faceSet) trySetFace()
    if (!started) {
      waited += dt
      const info = EngineInfo.getOrNull(engine.RootEntity)
      if ((!info || info.sceneHidden) && waited < 8) return
      AudioSource.playSound(music, INTRO.music, true)
      started = true
      return
    }
    t += dt
    if (t >= DUR) return finish()

    // ── héroe sobre el camino ──
    let u = NODE_U[0]
    let leg = 0
    let legF = 0
    if (t >= T0_ZOOM) {
      u = NODE_U[LEGS]
      leg = LEGS - 1
      legF = 1
    } else if (t >= T0_TRAVEL) {
      const tt = t - T0_TRAVEL
      leg = Math.min(LEGS - 1, Math.floor(tt / (PAUSE + LEG)))
      const lt = tt - leg * (PAUSE + LEG)
      legF = lt < PAUSE ? 0 : clamp((lt - PAUSE) / LEG)
      u = lerp(NODE_U[leg], NODE_U[leg + 1], ease(legF))
    }
    let [hx, hy] = roadAt(u)
    const arrive = t >= T0_ZOOM ? 1 : leg === LEGS - 1 ? smooth(0.72, 1, legF) : 0
    hx = lerp(hx, HERO_END.x, arrive)
    hy = lerp(hy, HERO_END.y, arrive)
    const moving = t >= T0_TRAVEL && t < T0_ZOOM && legF > 0 && legF < 1
    const atNode = !moving

    // ── baile al compás ──
    const beat = t / BEAT
    const ph = beat % 1
    const hop = Math.sin(Math.PI * ph) // un salto por pulso
    const lift = moving ? hop * 26 : hop * 5
    const stretch = moving ? 1 + 0.1 * hop - 0.12 * Math.pow(1 - hop, 6) : 1 - 0.05 * Math.pow(1 - ph, 4)
    const sway = Math.sin(Math.PI * beat) * (moving ? 6 : 12) // izquierda/derecha en pulsos alternos
    const thump = 1 + 0.1 * Math.pow(1 - ph, 3)

    // ── cámara del mapa ──
    let tx: number, ty: number, tz: number
    if (t < T0_TRAVEL) {
      tx = SW / 2
      ty = SH / 2
      tz = lerp(1, 1.12, smooth(0, T_WIDE, t))
    } else if (t < T0_ZOOM) {
      const k = smooth(T0_TRAVEL, T0_TRAVEL + 0.8, t)
      tz = lerp(1.12, 1.95, k)
      tx = lerp(SW / 2, hx, k)
      ty = lerp(SH / 2, hy - 0.06 * SH, k)
    } else {
      const k = smooth(T0_ZOOM, T0_ZOOM + T_ZOOM, t)
      tz = lerp(1.95, 2.45, k)
      tx = lerp(hx, CASTLE_FOCUS.x, k)
      ty = lerp(hy - 0.06 * SH, CASTLE_FOCUS.y, k)
    }
    const a = 1 - Math.exp(-4.5 * dt)
    cam = { x: cam.x + (tx - cam.x) * a, y: cam.y + (ty - cam.y) * a, z: cam.z + (tz - cam.z) * a }
    const sh = t >= T0_FINAL && t < T0_FINAL + 0.45 ? (1 - (t - T0_FINAL) / 0.45) * 16 : 0
    const cw = SW / cam.z
    const ch = SH / cam.z
    // pantallas más anchas que 16:9: el encuadre no debe asomarse fuera del arte
    const canvas = UiCanvasInformation.getOrNull(engine.RootEntity)
    const aspect = canvas && canvas.height > 0 ? canvas.width / canvas.height : SW / SH
    const halfW = Math.min(SW, Math.max(cw, ch * aspect)) / 2
    const cx = clamp(cam.x + Math.sin(t * 71) * sh, halfW, SW - halfW)
    const cy = clamp(cam.y + Math.cos(t * 59) * sh, ch / 2, SH - ch / 2)
    const w = Transform.getMutable(world)
    w.position = Vector3.create(SCREEN.x - mx(cx) * cam.z, SCREEN.y - my(cy) * cam.z, SCREEN.z)
    w.scale = Vector3.create(cam.z, cam.z, 1)

    // ── sellos, halo, héroe ──
    stamps.forEach((e, k) => {
      const ts = t < T0_TRAVEL ? 0.55 + 0.28 * k : 0
      const al = smooth(ts, ts + 0.22, t)
      place(e, mx(NODES[k].x + 30), my(NODES[k].y + 18), al > 0 ? mpx(STAMP_PX) : 0)
      setAlpha(e, k, al)
    })

    if (atNode) {
      const idx = Math.min(LEGS, t >= T0_ZOOM || legF >= 1 ? leg + 1 : leg)
      const pulse = 0.5 + 0.5 * Math.cos(2 * Math.PI * beat) // late con el pulso
      place(ring, mx(NODES[idx].x), my(NODES[idx].y), mpx(230) * (0.9 + 0.12 * pulse))
      Transform.getMutable(ring).scale.y *= 0.55
    } else {
      place(ring, 0, 0, 0)
    }

    if (faceSet) {
      const aw = mpx(fullBody ? 150 : 170) * thump
      const ah = aw * (fullBody ? 2 : 0.62) * stretch // body.png es 1:2; la cara va achatada
      const ft = Transform.getMutable(face)
      const pad = fullBody ? ah * BODY_PAD : 0
      ft.position = Vector3.create(mx(hx), my(hy + 18 - lift) + ah / 2 - pad, ft.position.z)
      ft.scale = Vector3.create(aw / stretch, ah, 1)
      ft.rotation = Quaternion.fromEulerDegrees(0, 0, sway * 0.5)
    }

    // ── rótulos (UI) ──
    introUi.title = smooth(0.25, 0.9, t) * (1 - smooth(T0_TRAVEL - 0.2, T0_TRAVEL + 0.3, t))
    introUi.final = smooth(T0_FINAL, T0_FINAL + 0.3, t)
    introUi.flash = t >= T0_FINAL ? 1 - smooth(T0_FINAL, T0_FINAL + 0.22, t) : 0
    introUi.black = 1 - Math.min(smooth(0, 0.55, t), 1 - smooth(T0_OUT, DUR, t))
    if (introUi.final > 0) {
      // el castillo lo rotula la UI (FINAL STAGE)
      Transform.getMutable(castleLabel).scale = Vector3.Zero()
      const m = Material.getMutable(map)
      if (m.material?.$case === 'pbr') m.material.pbr.emissiveIntensity = lerp(MAP_GLOW, MAP_GLOW_FINAL, introUi.final)
    }
  }

  function finish() {
    if (finished) return
    finished = true
    engine.removeSystem(introSystem)
    introUi.black = 0
    done()
    for (const e of [camEntity, backdrop, music]) engine.removeEntity(e)
    engine.removeEntityWithChildren(world)
  }
}
