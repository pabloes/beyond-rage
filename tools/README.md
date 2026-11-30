# Pipeline de assets (no se despliega)

| Script | Qué hace |
|---|---|
| `anim2glb.py` | Convierte clips `.anim` nativos del unity-explorer (`Explorer/Assets/DCL/AvatarRendering/AvatarShape/Assets/Animations/`) a `_emote.glb`, usando un emote oficial como plantilla de esqueleto. `EMOTE_MODE=jump\|fall\|land\|run\|runpunch` (runpunch fusiona piernas de Jog + brazos de `Punch.glb`, 5º argumento). |
| `render_fist.py` | Render headless en Blender de un Galactic Gauntlet (wearable `Space_Arms.glb`) con el puño hacia +X y fondo transparente. `blender -b --factory-startup -P render_fist.py -- Space_Arms.glb out.png pulse\|cannon` |
| `compose_fx.py` | Compone el sprite final del proyectil (puño + aura + estela + líneas de velocidad) y genera las variantes `_R`/`_L`. `python3 compose_fx.py <dir con fist_*.png> <dir salida> <preview.png>` |
| `gen_sfx.py` | Sintetiza con numpy los 38 efectos y las 2 camas de ambiente en bucle de `assets/audio/fx/` (sin samples externos: osciladores, barridos, formantes para los rugidos de Wolx, saturación y eco). Normaliza cada clip a una sonoridad RMS objetivo, así que la mezcla sale cuadrada. Las camas van en `.ogg` con la cola fundida con la cabeza: en `.mp3` se oiría la junta del bucle. `python3 tools/gen_sfx.py assets/audio/fx tools/ref/sfx_preview.mp3` — el segundo argumento escribe una tira con todos seguidos (4 s de cada bucle) para repasarlos. El volumen fino de cada efecto se retoca en `src/sfx.ts` sin regenerar nada. |

Tras añadir un `_emote.glb` nuevo: reiniciar el dev server **y** relanzar el Explorer (cachea los fallos de carga de emotes toda la sesión).

## Escenario de castillo (fase 1)

| Script | Qué hace |
|---|---|
| `gen_castle_textures.py` | Genera las 13 texturas del castillo en `assets/images/castle/` (piedra, suelo, madera, pizarra, hiedra, hojas, estandarte, los 4 paneles del telón de fondo, llama y brasas) y la hoja de contacto `ref/castle_tex_preview.png`. Escrito por Codex a partir de `ref/castle_ref.png`. `python3 tools/gen_castle_textures.py assets/images/castle` |
| `build_castle.py` | Construye los 12 módulos del escenario en Blender headless y los exporta a `assets/Models/castle/` como `.gltf` + `.bin` con las texturas compartidas en `castle/tex/` (en `.glb` cada modelo embebía su copia y la escena se iba a 25 de 31 texturas; así son 14). `blender -b --factory-startup -P tools/build_castle.py -- assets/images/castle assets/Models/castle` |
| `castle_layout.py` | Dónde va cada módulo. Fuente única: la usan el render de preview y el generador del composite, así que no pueden descuadrarse. |
| `gen_castle_composite.py` | Reescribe `assets/scene/main.composite` con los colliders del pasillo + los GltfContainer del layout. `python3 tools/gen_castle_composite.py` |
| `preview_castle.py` | Render headless del escenario montado desde la cámara real del juego, para revisar sin abrir el Explorer. `blender -b --factory-startup -P tools/preview_castle.py -- assets/Models/castle /tmp/preview 12,32,50` |

Orden al tocar algo: texturas → `build_castle.py` → `gen_castle_composite.py`. El dev server
recompila `main.crdt` desde el composite solo.
