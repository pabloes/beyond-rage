# Credits & asset licensing

**Beyond Rage — Final Stage** · GAME OVER 2026 Decentraland Game Jam
Author: Pablo Estornut

Source code is MIT licensed (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). The assets below are **not**
covered by that license; each group keeps the terms listed here.

## Code

| What | Author | License |
|---|---|---|
| Scene code (`src/`) and asset pipeline (`tools/`) | Pablo Estornut | MIT |
| Decentraland SDK7 (`@dcl/sdk`) | Decentraland Foundation | Apache-2.0 |

Written with AI assistance (Claude Code and Codex). All code in `src/` and `tools/`
was produced for this project.

## Art, audio and 3D

| What | Origin | Terms |
|---|---|---|
| Wolx (`assets/Models/wolx.glb`) — design and model | Beyond Rage (own project) | All rights reserved |
| Castle, throne room, portal and campaign models (`assets/Models/castle`, `campaign`) | Built procedurally in Blender by `tools/build_castle.py`, `gen_throne_gate.py`, `gen_campaign_models.py`, `build_wolx_interior.py` | All rights reserved |
| Textures (`assets/images/`) | Generated with the ai-studio MCP (Flux: `flux3-klein`, `z-image-turbo`, `qwen-image-edit`) following `tools/ref/style/STYLE.md`, plus procedural maps from `tools/gen_castle_textures.py`. Prompts, models and seeds are logged in `tools/ref/**/prompts.md` | All rights reserved |
| Game font atlas (AR-165, `src/neonText.tsx`) | Glyph sheets generated with ai-studio (`flux3-klein`), assembled by `tools/gen_font_atlas.py` | All rights reserved |
| Sound effects and ambience (`assets/audio/fx/`) | Synthesised from scratch with numpy by `tools/gen_sfx.py` — no external samples | All rights reserved |
| Ending videos (`assets/video/ending_*.mp4`) | Rendered by `tools/gen_ending_video.py` from stills generated with gpt-image and the project's own audio masters | All rights reserved |
| Ending songs and vocals (`assets/audio/end_es.mp3`, `end_en.mp3`) | AI-generated for Beyond Rage; see the AI disclosure below | All rights reserved |
| Avatar emotes (`assets/asset-packs/*_native`, `run_punch`) | Converted by `tools/anim2glb.py` from the native avatar animation clips of [decentraland/unity-explorer](https://github.com/decentraland/unity-explorer) | Apache-2.0 (Decentraland Foundation) |
| Custom emotes (`assets/asset-packs/hurt`, `knockdown`, `fly`) | Authored with `tools/gen_hurt_emote.py` and `gen_knockdown_emote.py` on the official Decentraland avatar rig | All rights reserved |
| Wolx animation clips inside `wolx.glb` | Retargeted by `tools/retarget_ual_wolx.py` from the Universal Animation Library (Standard) | Used under the library's own license; the source library is **not** redistributed in this repository |
| Background music (`assets/audio/intro_map.mp3`, `assets/audio/music/*.ogg`) | AI-generated for Beyond Rage; see the AI disclosure below | All rights reserved |

Third-party animation libraries under `assets/animation-packs/` are excluded from
this repository and from the deployed scene (see `.gitignore` and `.dclignore`).

## AI disclosure

Generative AI was used for part of this project:

- **Graphics** — 2D art and textures (Flux via the ai-studio MCP), the font glyph
  sheets (Flux) and the stills behind the ending cinematics (gpt-image).
- **Audio** — the background music, the two ending songs and their Spanish and
  English vocals. The
  in-game sound effects and ambience are **not** AI-generated: they are
  synthesised procedurally with numpy by `tools/gen_sfx.py`.
- **Code** — written with AI assistance (Claude Code, Codex).

Prompts, models and seeds are recorded in `tools/ref/**/prompts.md`. The same
disclosure is published on the itch.io project page.
