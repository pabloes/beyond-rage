# Pipeline de assets (no se despliega)

| Script | Qué hace |
|---|---|
| `anim2glb.py` | Convierte clips `.anim` nativos del unity-explorer (`Explorer/Assets/DCL/AvatarRendering/AvatarShape/Assets/Animations/`) a `_emote.glb`, usando un emote oficial como plantilla de esqueleto. `EMOTE_MODE=jump\|fall\|land\|run\|runpunch` (runpunch fusiona piernas de Jog + brazos de `Punch.glb`, 5º argumento). |
| `render_fist.py` | Render headless en Blender de un Galactic Gauntlet (wearable `Space_Arms.glb`) con el puño hacia +X y fondo transparente. `blender -b --factory-startup -P render_fist.py -- Space_Arms.glb out.png pulse\|cannon` |
| `compose_fx.py` | Compone el sprite final del proyectil (puño + aura + estela + líneas de velocidad) y genera las variantes `_R`/`_L`. `python3 compose_fx.py <dir con fist_*.png> <dir salida> <preview.png>` |

Tras añadir un `_emote.glb` nuevo: reiniciar el dev server **y** relanzar el Explorer (cachea los fallos de carga de emotes toda la sesión).
