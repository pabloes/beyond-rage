# Mapa de la intro de día · AR-144

Las tres propuestas parten directamente de `assets/images/intro/map_bg.png` (`f_1Kc2-nHyslk9`). Conservan el contorno de la isla, el río, el orden de los cinco hitos y el trazado general del camino. La luz natural y el rojo otoñal limitado al bosque diferencian el mapa de Otherside.

Modelo `flux3-klein` de ai-studio mediante `edit_image`. Los originales de 1360×768 se recortaron tres píxeles en altura para entregar PNG de 1360×765 (16:9). Los rótulos quedan fuera del arte para poder añadirlos con la fuente AR-124.

## A · Diorama facetado al mediodía

`intro-map_lowpoly-midday.png`

Diorama low-poly con luz solar nítida y un trazo cian que sigue el camino.

Semilla `144031`, job `j_4iGD0nZz-AoL`, original `f_P1r5ExZANBjP`.

> Restyle the supplied Beyond Rage campaign map as a clean full-bleed 16:9 daytime map illustration. Treat the input as a locked composition, using the exact same camera, coastline silhouette, island scale and position, northern mountain ridge, central river flowing to the south coast, forest clusters, and unobtrusive compass on the upper-left water. Keep the five existing landmark silhouettes near their exact source positions: the dock and small sailboat at lower left, the single broad autumn-red tree left of center, the stone arch bridge over the river in the lower middle, the standalone crenellated rampart gate right of center, and the tall pointed ruined castle in the upper right. Preserve the same single thin, unbranched S-shaped path, all the way from dock to red tree to bridge to rampart gate to castle gate, never over water except at the bridge. Keep the top margin visually quiet for a title overlay. Keep terrain and route clean and distinct when enlarged to 2.45x. Make the entire island clearly sunlit in the real world, with colored terrain and blue-teal water. Keep red confined to autumn leaves. Remove all letters and stage labels, painting the terrain or water underneath so that labels can be added in the game's typeface later. Use smooth high-resolution rendering with crisp edges instead of pixel art. No wolf, character, moon, black void, red fog, red neon, extra paths, extra landmarks, UI or watermark. Art direction: daytime low-poly faceted 3D render, clear late-morning sun from the upper left, sharp planar facets and hard edges, bright blue-teal sea with a few pale reflections, deep pine-green trees and warm ochre grass. Dark polished obsidian architectural accents on the gate and castle catch crisp silver sunlight. Keep the castle's small cyan portal, and pick out the original winding roadway with a single fine cyan accent and a restrained halo. Sunlight and terrain colors dominate the scene. Bold readable silhouettes, no gradients on the facets.

## B · Atlas pintado de día

`intro-map_painted-daylight.png`

Ilustración pintada con contorno de tinta y un camino ocre sobre un paisaje iluminado.

Semilla `144032`, job `j_jJxyXC1Zsk9b`, original `f_cyI-IDjFiB4X`.

> Restyle the supplied Beyond Rage campaign map as a clean full-bleed 16:9 daytime map illustration. Treat the input as a locked composition, using the exact same camera, coastline silhouette, island scale and position, northern mountain ridge, central river flowing to the south coast, forest clusters, and unobtrusive compass on the upper-left water. Keep the five existing landmark silhouettes near their exact source positions: the dock and small sailboat at lower left, the single broad autumn-red tree left of center, the stone arch bridge over the river in the lower middle, the standalone crenellated rampart gate right of center, and the tall pointed ruined castle in the upper right. Preserve the same single thin, unbranched S-shaped path, all the way from dock to red tree to bridge to rampart gate to castle gate, never over water except at the bridge. Keep the top margin visually quiet for a title overlay. Keep terrain and route clean and distinct when enlarged to 2.45x. Make the entire island clearly sunlit in the real world, with colored terrain and blue-teal water. Keep red confined to autumn leaves. Remove all letters and stage labels, painting the terrain or water underneath so that labels can be added in the game's typeface later. Use smooth high-resolution rendering with crisp edges instead of pixel art. No wolf, character, moon, black void, red fog, red neon, extra paths, extra landmarks, UI or watermark. Art direction: hand-painted illustrated fantasy atlas with precise ink contours, clean angular brush shapes and controlled gouache color. Golden afternoon daylight, clear mint and pine forests, pale blue river and sea, warm cream highlights and slate-blue mountains. Make the road one continuous pale ochre sunlit track, following the original exactly. Render ruined medieval architecture with broad angular shapes with a small polished dark doorway and a restrained cyan glint at the castle gate. No parchment frame, grain, ornate flourishes or aged-paper effect.

## C · Relieve cartográfico diurno

`intro-map_cartographic-daylight.png`

Relieve gráfico de formas escalonadas y un camino claro con señales cian puntuales.

Semilla `144033`, job `j_OiXJhKvYEJrS`, original `f_23QVLJHOmHVy`.

> Restyle the supplied Beyond Rage campaign map as a clean full-bleed 16:9 daytime map illustration. Treat the input as a locked composition, using the exact same camera, coastline silhouette, island scale and position, northern mountain ridge, central river flowing to the south coast, forest clusters, and unobtrusive compass on the upper-left water. Keep the five existing landmark silhouettes near their exact source positions: the dock and small sailboat at lower left, the single broad autumn-red tree left of center, the stone arch bridge over the river in the lower middle, the standalone crenellated rampart gate right of center, and the tall pointed ruined castle in the upper right. Preserve the same single thin, unbranched S-shaped path, all the way from dock to red tree to bridge to rampart gate to castle gate, never over water except at the bridge. Keep the top margin visually quiet for a title overlay. Keep terrain and route clean and distinct when enlarged to 2.45x. Make the entire island clearly sunlit in the real world, with colored terrain and blue-teal water. Keep red confined to autumn leaves. Remove all letters and stage labels, painting the terrain or water underneath so that labels can be added in the game's typeface later. Use smooth high-resolution rendering with crisp edges instead of pixel art. No wolf, character, moon, black void, red fog, red neon, extra paths, extra landmarks, UI or watermark. Art direction: graphic relief map of stacked angular cut-paper-like terrain shapes with beveled clean edges and precise contact shadows, crisp overhead spring sunlight. Layer turquoise coastal shallows and deep cobalt sea as simple tone bands, sage green across the ground, wedges of dark pine, and blue-violet ridges. Give the clearly separate bridge, gate, and castle dark polished angular silhouettes with bright sunlit facets. Trace the existing winding path with a clear warm ivory line and use tiny understated cyan marks at the five landmarks. Flat controlled colors, no paper texture, no grid, no diagram icons.

## Ronda R4 · Facetado, castillo sin pixel art

Modelo `flux3-klein`, 1360×768, recortado a 1360×765. D y E editan el original de A (`f_P1r5ExZANBjP`) con `edit_image`; F y G son `generate_image` desde cero. Los prompts proceden de los metadatos de cada PNG original.

### D · Edición de A, castillo de piedra

`intro-map_faceted-d.png`

No cumple: castillo de piedra en bloques, aún parece vóxel.

Semilla `144042`, job `j_yidm85-E8UAX`, original `f_AAQsviPr3hH4`.

> Edit this daytime low-poly faceted island map. Remove all five old landmark buildings and design five completely new ones as sculpted low-poly 3D miniatures, viewed from the same high three-quarter isometric camera as the mountains, with visible roofs and side walls, big flat triangular facets, hard bevelled edges and soft cast shadows. Materials: warm sandstone, slate blue roofs, honey wood. No tiny pixel windows, no flat front-facing facades, no pixel art. Lower left docks: an L-shaped faceted wooden harbour with a crane, stacked crates, a polygonal lighthouse and a boat with an angular sail. Left of center: one enormous red autumn tree with a canopy of large faceted crimson gems and thick angular roots. Lower middle: a heavy arched bridge of big cut stone wedges with two squat faceted pillars on each bank, spanning the river. Right of center: a walled rampart section with a hexagonal gate tower on each side, crenellations made of solid blocks, turned at an angle. Upper right: a grand ruined castle on a faceted rock mesa, a tall central keep, three broken hexagonal towers with slate wedge roofs, collapsed wall chunks, stone stairs up to a pointed gate glowing cyan. Keep the coastline, sea, river, mountains, forests, compass, camera and the single glowing cyan path exactly as they are, the path passing through each landmark at the same positions. No text, no characters, no watermark.

### E · Edición de A, castillo oscuro

`intro-map_faceted-e.png`

Castillo oscuro y camino claro. Árbol abstracto y muelle en bloques.

Semilla `144043`, job `j_-KAEdF4JRhg6`, original `f_Ubpv0lQxUTBv`.

> Edit this daytime low-poly faceted island map. Replace all five old landmark buildings with oversized, dramatic crystal-cut monuments, each about one and a half times larger than before, seen from the same high three-quarter isometric camera, built only from large flat polygonal planes with razor sharp edges and bright specular highlights. No small details, no windows grids, no flat sprite facades, no pixel art. Lower left docks: a wide angular pier of dark faceted wood, a prow-shaped boathouse and a sleek faceted ship with two triangular sails. Left of center: a colossal red low-poly tree, trunk like a twisted faceted crystal, canopy of a few huge ruby polyhedra. Lower middle: a bold single-span bridge of pale faceted stone with tall obelisk posts glowing cyan. Right of center: a fortress gate of two slanted wedge bastions in grey stone and black obsidian with a cyan lit pointed arch. Upper right: a towering ruined castle that dominates the map, cluster of jagged black obsidian crystal spires, some snapped, on a stepped faceted plateau, huge pointed gate glowing cyan, thin cyan neon edge lines. Keep the coastline, sea, river, mountains, forests, compass, camera and the single glowing cyan path exactly as they are, the path passing through each landmark at the same positions. No text, no characters, no watermark.

### F · Desde cero, isla limpia

`intro-map_faceted-f.png`

Castillo de obsidiana limpio. El camino no sale del muelle; puente y muralla en sillares.

Semilla `144041`, job `j_f2pQL5dXQftF`, original `f_RZIV8CoxVJ0Z`.

> Top-down three-quarter view daytime low-poly faceted 3D diorama map of a single island floating in a bright blue-teal faceted sea, wide 16:9 composition, island fills the frame with a calm empty strip of sea along the top for a title. Northern ridge of sharp grey faceted mountains, a blue river flowing from the mountains south to the coast in the middle. One single thin unbranched glowing cyan path winds in an S-curve from lower left to upper right linking exactly five landmarks in order: 1) lower-left: a small wooden pier with a sailboat, built from smooth angular low-poly planks; 2) left of center: one huge autumn red tree with faceted crystalline red leaf clusters; 3) lower middle: a single elegant stone arch bridge over the river made of clean bevelled polygon blocks; 4) right of center: a standalone ruined rampart gatehouse with two angular towers, sculpted as smooth low-poly faceted stone; 5) upper right: a tall gothic ruined castle with sharp spires, sculpted as a single smooth low-poly faceted mesh in polished glossy black obsidian with crisp specular highlights, a glowing cyan portal in its gate. All buildings have large flat triangular facets and hard edges like a modern stylized low-poly game render, NOT voxel, NOT pixel art, NOT minecraft cubes, no small square bricks, no tiny windows grid. Clear late-morning sunlight from the upper left, warm ochre grass, deep pine-green faceted conifer clusters, soft contact shadows. No text, no labels, no characters, no UI, no watermark.

### G · Desde cero, camino continuo

`intro-map_faceted-g.png`

Camino continuo y castillo de obsidiana. El árbol queda junto al camino; puente y muralla con algo de ladrillo.

Semilla `144042`, job `j_ZtPAYH--naw3`, original `f_7RZhXaclJpO4`.

> Stylized low-poly game world map, daytime, seen from a high three-quarter angle, 16:9. One island in a crisp turquoise sea rendered as large flat triangular facets, sage and golden faceted meadows, a jagged faceted grey mountain range along the north, a river cutting south through the middle to the sea. A single continuous thin cyan neon line traces the only road, an S-curve from the lower-left harbor to the upper-right castle, passing five landmarks left to right: a low-poly harbor jetty with a small sailboat; a giant crimson autumn tree with gem-like faceted foliage; a single arched bridge over the river made of chunky bevelled polygons; a broken rampart wall and gate with angular towers; and on a raised faceted plateau in the upper right a dramatic ruined castle of polished black obsidian with knife-sharp crystalline spires and hard planar faces catching bright white sun glints, cyan glow at the gate. Every structure is sculpted as smooth angular polygon geometry with big clean facets, like an indie low-poly 3D game asset, absolutely not voxel, not pixel art, not blocky cubes, not brick texture. Sunny clear sky light, crisp shadows, top band of the image is open sea for a title. No text, no letters, no characters, no UI, no watermark.

## Dirección elegida

**D** (`intro-map_faceted-d.png`), elegida por el admin el 29/11 (instrucción #884). La recomendación previa era G.

Para integrarlo (AR-160): usar `intro-map_final.png`, ajustar `ROAD` y `NODES` en `src/introMap.ts`, y validar en Explorer los rótulos, el zoom final y el fondo de controles.

## Máster final · AR-159

`intro-map_final.png`, 2560×1440. Modelo `flux3-klein` con `edit_image` en todos los pasos. La salida es de 1360×768, así que el detalle se rehace por teselas.

El trazo pasa por detrás de la copa del árbol y de la muralla (oclusión). Frente a D se quitan un pino y una roca pequeña bajo el castillo, por donde pasa el camino.

### 1 · Camino: árbol → puente y muralla → castillo

Entrada: D (`f_AAQsviPr3hH4`). Semilla `159001`, job `j_SgOZr8PCkInb`, salida `f_-VezwyNx9_rt`.

> Complete the single glowing cyan path on this map so that it is one unbroken continuous thin neon line from the lower-left harbour to the castle gate in the upper right. Connect the missing section beside the red tree: the line runs from the harbour up to the roots of the red tree, curves in front of the tree trunk and continues to the existing line segment right of the tree, then down to the stone bridge, crosses over the bridge deck, climbs to the rampart wall, passes through the rampart gate, and then continues as a new segment across the sandy ground up the stairs into the glowing cyan castle gate. Same thin cyan line, same width and soft glow as the existing one. Change nothing else: keep every building, castle, tree, mountain, forest, river, coastline, compass, colour, lighting and camera exactly as they are. No text, no characters, no watermark.

Sobre D se componen solo los dos tramos nuevos (salida recortada 1360×765+0+1), con máscara desenfocada 4 px: líneas de 34 px por `470,316 480,332 498,352 515,370 527,392 540,408 558,425 580,438 600,446` y `994,357 1012,356 1040,349 1070,338 1095,325 1110,312 1120,301`, línea de 28 px por `548,382 549,402 556,420 570,433` y círculos en `1064,342` (r 17) y `1040,346` (r 15).

### 2 · Cruce del puente

Entrada: recorte 320×180+510+360 del paso 1, ampliado a 1360×765 (`f_SBHuLYXgPxFW`). Semilla `159004`, job `j_SEjDoMHJt2Lf`, salida `f_49Stn_0jJh6Y`.

> Extend the existing glowing cyan neon path so it continues over the bridge: exactly ONE single thin cyan line, a single stroke, runs along the middle of the top deck of the stone arch bridge, smoothly joining the path end on the left bank to the path start on the right bank. Not two lines, no edge outlines on the bridge. Same thickness, colour and soft glow as the existing path. Keep everything else exactly unchanged.

Se devuelve a 320×180 y se compone con una línea de 13 px (desenfoque 2,5 px) por `597,447 605,449 613,450 632,451 647,447 666,445 685,447 704,449 716,447 724,443`.

### 3 · Ampliación por teselas

El resultado se amplía con Lanczos a 2560×1440 y se corta en cuatro teselas de 1360×768 en `0,0`, `1200,0`, `0,672` y `1200,672`.

| Tesela | Semilla | Job | Entrada | Salida | Corrección x,y (px) |
|---|---|---|---|---|---|
| 0 | `159020` | `j_X8I1OomfAvT5` | `f_XMMuJykZsQcz` | `f_cABciN6Z7KFp` | 0,0 |
| 1 | `159021` | `j_hMGUkG3hN0G9` | `f_ri3o96mFtfpo` | `f_fgmiM2Zdsdug` | 0,0 |
| 2 | `159022` | `j_DCiHtn-kf06B` | `f_Zp2Alsv7t_B2` | `f_NfjezchKCqCJ` | 3,1 |
| 3 | `159023` | `j_a7y_xdZsb22V` | `f_w-u9aFmWImbZ` | `f_kr60BmSIbcG-` | 1,0 |

> Sharpen and restore this low-poly faceted map render at full resolution: crisp hard edges, clean flat facets, fine clean detail. Do not change anything else: identical framing, camera, colours, lighting, every object and the glowing cyan lines exactly where they are. No new objects, no text.

Unión: cada tesela recupera el color de baja frecuencia de su entrada (`tesela + gauss24(entrada) − gauss24(tesela)`) y se funde en 80 px sobre las costuras x=1280 e y=720.
