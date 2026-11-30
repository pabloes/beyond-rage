# Beyond Rage · Línea gráfica (norma)

Estado: propuesta AR-123, pendiente de aprobación del admin. Una vez aprobada, todo arte nuevo la sigue: modelos, texturas, UI, rótulos, FX, concept y vídeo.

**En una frase:** volúmenes low-poly de obsidiana negra pulida, recorridos por líneas de neón con halo, sobre fondo oscuro.

Referencias: `refs/` (hoja de contacto en `refs/contact_sheet.png`).

## 1. Formas

- Low-poly de facetas planas y aristas duras. Cada cara se lee como un plano. Nada de superficies orgánicas suavizadas ni subdivididas.
- Siluetas angulosas y en cuña: orejas, garras, dientes, espinas, picos de torre (`admin_wolx`, `wolx-heart_*`).
- Bloques y prismas apilados para la arquitectura (`admin_tower-iso`, `admin_cube-city`). Las ruinas del castillo pueden conservar arcos y almenas, pero resueltas en facetas.
- Lo orgánico del interior de Wolx (costillas, venas, raíces) también se resuelve en facetas y aristas (`wolx-interior_*`).
- Desde la cámara lateral, la silueta manda. El héroe y las amenazas tienen que recortarse contra el fondo. Si una forma no se lee en negro sobre negro, el neón dibuja su contorno.

## 2. Material

- **Obsidiana pulida.** Base negra casi pura con reflejos especulares nítidos en las aristas y las caras que miran a la luz. Las facetas se separan por el brillo, no por cambios de color.
- Nunca mate, gris, de plástico ni de piedra con textura realista. Si el resultado parece cartón negro, le falta brillo especular.
- En SDK7: PBR con `albedoColor` ≈ `#0A090C`, `metallic` 0.2–0.4 y `roughness` 0.08–0.2. El neón va en una malla o material aparte con `emissiveColor` del color de la paleta y `emissiveIntensity` alta. No hornees el halo en el albedo. Consulta la skill `advanced-rendering`.
- El negro reflejado puede recoger el color del neón cercano (rojo en el interior, cian o magenta junto al héroe). Es deseable.

## 3. Neón

- Líneas, franjas, anillos y contornos finos y continuos, siempre con halo (glow) que se desvanece hacia el negro.
- El neón sigue las aristas y articulaciones o marca puntos focales: ojos, anillo del hombro, núcleo del corazón, bordes de plataforma.
- Densidad contenida. La mayor parte de la superficie es negra y el neón es el dibujo, no el relleno. Como guía, ≤ 15 % del área visible encendida.
- Las plataformas alcanzables llevan una línea de neón en el borde superior (`rift_thorn_forest`): es la señal de «aquí se pisa».
- Las señales de ataque (telegraphs) suben de intensidad o parpadean en el color de su dueño. No introducen colores nuevos.

## 4. Paleta

| Uso | Nombre | Hex | Notas |
|---|---|---|---|
| Fondo | Vacío | `#000000` | Fondo de escena y UI |
| Base de volumen | Obsidiana | `#0A090C` | Albedo de modelos |
| Faceta media | Obsidiana luz | `#1A1820` | Caras en penumbra |
| Reflejo | Brillo especular | `#C8C6D0` | Solo filos y destellos, nunca en grandes áreas |
| Wolx, Otherside e interior | Rojo Wolx | `#FF1C34` | Neón principal del antagonista y su mundo |
| Rojo sombra | Rojo profundo | `#C00018` | Halo y degradado del rojo, niebla del interior |
| Héroe y UI | Cian | `#59E6FF` | `CYAN` de `src/controlsScreen.tsx` (0.35, 0.9, 1) |
| Héroe y UI | Magenta | `#FF4DFF` | `MAGENTA` de `src/hud.tsx` (1, 0.3, 1) |
| Acento | Verde ácido | `#7CFF3A` | Solo acento puntual (víboras, detalles) |
| Acento | Rosa neón | `#FF2E9A` | Solo acento puntual |
| Dientes y garras | Hueso | `#E8E6EA` | Pequeñas superficies claras de Wolx |

Reglas de color:
- **Rojo = Wolx.** El castillo tomado, el Otherside y el interior de Wolx son negro y rojo. Allí no hay cian ni magenta, salvo los del héroe y sus disparos.
- **Cian y magenta = héroe y UI.** El cian marca movimiento, información y estados neutros. El magenta marca ataque, carga y alertas del jugador.
- Verde y rosa son acentos: nunca dominan una escena ni un panel.
- Máximo dos colores de neón por objeto o pantalla, más el acento.
- No uses degradados arcoíris ni neón blanco puro. El halo toma el color de su línea.

## 5. UI y HUD

- Paneles negros (`#000000`–`#0A090C`, opacidad ≥ 0.85), facetados y con esquinas en chaflán, con un borde de neón de 1–2 px con halo. La imagen del panel se genera con ai-studio y se aplica como textura, con 9-slice si hace falta.
- Prohibido: cajas planas semitransparentes, esquinas redondeadas tipo web, fondos lilas o grises lavados, y el texto nativo del Explorer (`Label` con la fuente por defecto) en pantallas finales.
- El color del borde sigue la paleta: cian o magenta para el jugador y rojo para lo que pertenece a Wolx (barra de vida del jefe, avisos de fase).
- Las teclas y los iconos se dibujan con contorno de neón sobre negro, no con relleno pastel.
- El HUD nunca tapa al héroe ni las amenazas. Va en los bordes de la pantalla y deja libre la franja central donde se juega.
- El panel de controles actual (adjunto `c535b7e6…` de la tarea: caja lila, teclas rellenas y fuente nativa) es lo que esta norma sustituye. No está en `refs/`.

## 6. Tipografía

- **Una sola fuente en todo el juego:** la fuente neón definida en AR-124, con su componente `src/neonText.tsx` y su atlas en `assets/images/ui/font/`. Todo el texto de HUD, menús, rótulos y créditos pasa por ella.
- Hasta que AR-124 se integre, no se añaden otras fuentes (`.ttf`, `fontSrc` alternativos). El texto nativo que existe hoy es provisional.
- El logotipo «BEYOND RAGE» (`title-logo_*`) es una pieza gráfica, no una fuente. No se reutiliza para texto corriente.

## 7. Arte 2D, texturas y vídeo

- Se generan con el MCP **ai-studio** (`generate_image` con flux3-klein o z-image-turbo, `edit_image` con qwen-image-edit y `generate_video`). Nunca con gpt-image ni Codex, ni dibujados por código (Pillow, SVG, shaders, filtros de ffmpeg).
- El código solo recorta, escala, empaqueta, recolorea, compone o convierte archivos generados.
- El concept sigue `tools/skills/concept-art/SKILL.md`, con salida en `tools/ref/concepts/<tema>/`.

## 8. Qué no hacer

- Materiales mate, grises, de piedra realista o con texturas sucias y desgastadas.
- Superficies suaves y orgánicas sin facetar, o un detalle tan alto que rompa el low-poly.
- Neón sin halo (línea plana de color) o con un halo tan grande que funda las siluetas.
- Fondos claros, cielos azules o escenas de día. El fondo es siempre oscuro, como mucho con niebla roja o violeta profunda (`admin_wolx-moon`).
- Escenas saturadas de neón, sin negro que respire.
- Rojo en elementos del héroe, o cian y magenta en Wolx: rompe la lectura de bando.
- Cajas de UI semitransparentes, esquinas redondeadas o texto nativo.
- Más de una fuente.

## 9. Prompt base para ai-studio (Flux)

Pon el bloque base delante y añade el sujeto. Cambia el neón según el bando.

```
low-poly faceted 3D render, sharp flat facets and hard edges, polished black obsidian material with crisp specular highlights on the edges, thin glowing neon lines and rings tracing the edges and joints, soft neon bloom halo, pitch black background, high contrast, dark moody lighting, clean readable silhouette, side view, game art, {NEON} neon accents, {SUBJECT}
```

- `{NEON}`: `crimson red (#FF1C34)` para Wolx, el Otherside y el interior. `cyan (#59E6FF) and magenta (#FF4DFF)` para el héroe y la UI.
- Qué evitar (como prompt negativo o, si el modelo no lo admite, como `no …` al final): `matte, grey, plastic, smooth organic surfaces, realistic stone texture, daylight, bright background, rainbow gradient, white neon, text, watermark, blur`.
- Para UI, añade: `flat front view game UI panel, chamfered corners, black faceted glass panel with thin {NEON} neon border, centered, no text`.
- Para texturas tileables, añade: `seamless tileable texture, orthographic top-down, even lighting`.

## 10. Referencias (`refs/`)

| Archivo | Origen | Qué fija |
|---|---|---|
| `admin_wolx.png` | Adjunto del admin (AR-123) | Wolx canónico: facetas negras, franjas y anillo rojos, ojos de neón |
| `admin_wolx-moon.png` | Adjunto del admin | Wolx con brillo especular, luna roja y cielo oscuro |
| `admin_tower-iso.png` | Adjunto del admin | Arquitectura de bloques negros con líneas de neón por las aristas |
| `admin_cube-city.png` | Adjunto del admin | Prismas negros con contorno de neón y halo; muestrario de cian, verde y rosa |
| `wolx-heart_armored-core-symbol.png` | `tools/ref/concepts/wolx-heart/` (AR-49) | Obsidiana facetada con contorno rojo |
| `wolx-heart_orbital-gem.png` | `tools/ref/concepts/wolx-heart/` (AR-49) | Anillo de neón orbital y reflejos especulares |
| `wolx-interior_heart-chamber.png` | `tools/ref/concepts/wolx-interior/` (AR-50) | Interior de Wolx: negro y rojo, venas de neón |
| `wolx-interior_rib-corridor.png` | `tools/ref/concepts/wolx-interior/` (AR-50) | Pasillo de costillas facetadas con suelo reflectante |
| `rift_tear.png` | `tools/ref/concepts/rift/` | Paso del castillo al Otherside por una grieta roja |
| `rift_thorn_forest.png` | `tools/ref/concepts/rift/` | Plataformas marcadas con una línea de neón en vista lateral |
| `title-logo_heart-emblem.png` | `tools/ref/concepts/title-logo/` (AR-107) | Logotipo con emblema de corazón |
| `title-logo_wolf-silhouette.png` | `tools/ref/concepts/title-logo/` (AR-107) | Logotipo con silueta de lobo |

Son copias: los originales no se han modificado.
