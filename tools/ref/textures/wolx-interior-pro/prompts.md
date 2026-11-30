# Texturas del interior de Wolx (AR-122)

Generadas con el MCP ai-studio. Regenerar los GLB desde la raíz:

```bash
python3 tools/ref/textures/wolx-interior-pro/process.py
python3 tools/gen_campaign_models.py interior
python3 tools/gen_campaign_models.py gate
```

## Fondos de pared (pase actual)

`qwen-image-edit` sobre los concept de AR-50 (`tools/ref/concepts/wolx-interior/`).

| Archivo | Referencia | Seed |
|---|---|---|
| `wall-throat-original.png` | `wolx-interior_throat.png` | 1301 |
| `wall-corridor-original.png` | `wolx-interior_rib-corridor.png` | 1302 |
| `wall-valve-original.png` (también la compuerta) | `wolx-interior_valve-gate.png` | 1303 |
| `wall-chamber-original.png` | `wolx-interior_heart-chamber.png` | 1304 |

Seed 1301:

> Turn this into an empty background wall for a side-scrolling game level, same art style. Remove all the white fangs, the jaw and the whole floor walkway. Straight flat side view of the inner cavern wall filling the whole frame: large low-poly faceted polished black obsidian planes and angled tendon ridges with crisp specular highlights, thin branching glowing crimson red veins, a bright red glow on the left side, soft red haze along the bottom edge, the top edge fading to pure black. Only black and crimson red. No teeth, no floor, no characters, no text.

Seed 1302:

> Turn this into an empty background wall for a side-scrolling game level, same art style. Remove the whole floor. Straight flat side view, parallel to the camera, with no vanishing point: a row of equally sized huge curved low-poly polished black obsidian rib arches with crisp specular highlights and glowing crimson red rim light, thick branching glowing red veins across the ceiling, soft red haze behind the ribs along the bottom edge, the ribs reaching down to the bottom edge, the top edge fading to pure black. Only black and crimson red. No floor, no characters, no text.

Seed 1303:

> Turn this into an empty background wall for a side-scrolling game level, same art style. Remove the central closed oval gate completely and remove the whole floor and the foreground rocks. Straight flat side view of the inner cavern wall filling the whole frame: large low-poly faceted polished black obsidian slabs and folds with crisp specular highlights, large branching glowing crimson red veins like trees, soft red haze along the bottom edge, the top edge fading to pure black. Only black and crimson red. No gate, no floor, no characters, no text.

Seed 1304:

> Turn this into an empty background wall for a side-scrolling game level, same art style. Remove the big heart and its hanging arteries, remove both people and the whole floor. Straight flat side view of the inner wall of a large round chamber filling the whole frame: large low-poly faceted polished black obsidian planes with crisp specular highlights, many thick branching glowing crimson red veins converging toward a point in the lower left third, soft red haze along the bottom edge, the top edge fading to pure black. Only black and crimson red. No heart, no floor, no people, no text.

## `rib-original.png`: luz de borde de las costillas

`flux3-klein`, 2048 × 512, seed 1305 (primera del lote):

> low-poly faceted 3D render texture filling the whole frame, flat front view of the surface of a giant curved bone made of polished black obsidian, long horizontal strip of sharp flat triangular facets with hard edges and crisp white-red specular glints, along the bottom edge a thin intense glowing crimson red (#FF1C34) neon rim light that fades smoothly upward into pure black, the top half almost completely black, horizontally continuous, seamless, no background, no objects, no text, only black and crimson red

## Texturas heredadas del primer pase

`flux3-klein`; se usan en mandíbulas, rocas y costillas (`obsidian`), colmillos (`bone`) y suelo (`floor`).

`floor-original.png`, seed 1222:

> Seamless tileable game texture, straight top-down orthographic view filling the whole frame: dark wet organic floor inside a monster's body made of black obsidian, flat worn polished plates with shallow grooves, fine grit, a few thin faint crimson red fissures glowing dimly, subtle glossy wet glints, very dark overall, mostly near-black charcoal. Only black, dark gray and deep pure red. No pink, no orange, no blue, no purple, no lava. Even lighting, no perspective, no objects, no text. High detail ground texture for a professional video game.

`obsidian-original.png`, seed 1221:

> Seamless tileable game texture, flat front-on orthographic view filling the whole frame: polished black obsidian volcanic glass broken into large sharp asymmetric triangular facets, chipped worn edges, fine scratches and micro fractures, subtle charcoal reflections on some facets, deep crevices between plates, a sparse network of thin branching glowing crimson red capillary veins running inside the cracks with varying brightness, brighter at junctions and fading thin at tips. Only black, dark gray and saturated pure red. No pink, no orange, no blue, no purple. Even lighting, no perspective, no objects, no text. High detail PBR albedo texture for a professional video game.

`bone-original.png`, seed 1223:

> Seamless tileable game texture, flat front-on orthographic view filling the whole frame: polished ivory bone surface of a giant monster fang, off-white enamel with fine longitudinal striations, tiny chips and hairline cracks, subtle pale gray worn grooves, slightly faceted broad planes, neutral ivory color. Only ivory, off-white and pale neutral gray. No yellow, no brown stains, no blue, no pink. Even lighting, no perspective, no objects, no text. High detail PBR albedo texture for a professional video game.

Los demás archivos de la carpeta (originales `*-original.png` / `*-alt.png` y sus derivados `.jpg` / `look.py` del primer pase) ya no se usan; solo cuentan los que lee `process.py`.

## Posproceso (`process.py`)

- Pared: cuatro paneles de 1024 × 512 (x 1.5–94.5, y 0–13.08), fundidos entre sí; paleta limitada a negro, rojo y brillo pálido; techo y extremos a negro.
- Reflejo: la misma pared volteada y emborronada en vertical, visible a través del suelo translúcido.
- Costilla (1024 × 256, repetible en horizontal), suelo (512², repetible) y compuerta (512 × 1024, recorte de las valvas de `wall-valve-original.png`).
- Los materiales llevan color base negro y todo el color en el emisivo, para que la luz del escenario no los aclare.
- JPEG calidad 90, potencias de dos, máx. 1024 px. Hoja de contacto: `contact_sheet.png`.

## Pase de modelado y bake (AR-122, #851/#853)

Los GLB ya no se generan con `process.py`/`gen_campaign_models.py`: `blender -b --factory-startup --python tools/build_wolx_interior.py` modela costillas, rocas, fauces, techo, suelo, compuerta y paneles de fondo, hornea luz, venas rojas y destellos especulares blancos en `baked/*.jpg` (1024 px máx.) y escribe `interior.glb` y `gate.glb`. `-- --export-only` reconstruye los GLB desde `baked/`.
Originales ai-studio usados como fuente de bake: `facets-original.png`, `fang-original.png`, `far-chamber-original.png`, `far-corridor-original.png` (más los fondos `wall-*-original.png`, `bone`, `floor`, `membrane`). Los prompts de estos cuatro no se registraron en la ejecución que los generó.
