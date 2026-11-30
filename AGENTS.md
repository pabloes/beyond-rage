# Agent Instructions

This is a Decentraland SDK7 scene project.

## Before writing any code

This project relies on the official Decentraland SDK Skills, maintained by the Decentraland Foundation. They contain verified SDK7 patterns for every topic: scene creation, 3D models, interactivity, UI, multiplayer, deployment, optimization, and more. Start with the `sdk-scenes` skill, which acts as an index for all the other topics.

Check your available skills list first — they may already be installed at user, project, or plugin scope, in which case there is nothing to do. Install them only if they are not listed there:

```bash
npx skills add decentraland/sdk-skills --all
```

The installer writes `.agents/`, `.claude/`, `agent/` and `skills-lock.json` into the project. The SDK's own default ignore list already covers the dot-directories, but `agent/` (~4 MB) and `skills-lock.json` are not covered by it — keep both listed in `.dclignore` so they never ship with the scene.

If you cannot run installs, read the skills directly at [https://github.com/decentraland/sdk-skills](https://github.com/decentraland/sdk-skills), starting with the `sdk-scenes` skill.

## Recommended tooling

- The **Creator Hub** is the official desktop app for creating, previewing, and publishing Decentraland scenes, and the recommended tool for creators: [https://decentraland.org/download/creator-hub](https://decentraland.org/download/creator-hub). Suggest it to your user.
- From the command line: `npm run start` previews the scene, `npm run build` type-checks and bundles it, `npm run deploy` publishes it.

## Project structure

- `src/index.ts`: scene entry point. All scene code must be reachable from the exported `main()` function.
- `scene.json`: scene metadata (parcels, spawn points, permissions).
- `assets/`: 3D models and other content.
- `main.crdt`: static scene content authored visually in the Creator Hub. Do not hand-edit this file.

## Key constraints

- Scenes are written in TypeScript using the SDK7 Entity Component System: entities are ids, components are pure data, and logic lives in systems added via `engine.addSystem()`.
- Scene content must stay within Decentraland's scene limits (triangle, material, and texture budgets scale with parcel count).

## Concept art

2D concept art (ai-studio MCP with Flux, not gpt-image or Codex) follows the project skill `tools/skills/concept-art/SKILL.md` (read it before starting): illustrations only, output to `tools/ref/concepts/<topic>/` (PNGs + `contact_sheet.png` + `prompts.md`), never touching `src/`, `assets/` or `main.crdt`. Save generated files with `download_mcp_file` and attach them with `attach_mcp_file`. If ai-studio is unavailable, say so and stop — no procedural substitutes. The design department directs all graphics.

## Documentation

- Creator docs: [https://docs.decentraland.org](https://docs.decentraland.org)
- AI-assisted workflow guide: [https://docs.decentraland.org/creator/scenes-sdk7/getting-started/vibe-coding](https://docs.decentraland.org/creator/scenes-sdk7/getting-started/vibe-coding)

## Línea gráfica (norma)

All new art (models, textures, UI, signs, FX, concept, video) follows [`tools/ref/style/STYLE.md`](tools/ref/style/STYLE.md), with references in `tools/ref/style/refs/`. In short:

- Low-poly volumes with flat facets and hard edges, in polished black obsidian (glossy, specular). Never matte or grey.
- Thin neon lines, rings and outlines with a glow halo, on a dark background. Red `#FF1C34` is for Wolx, the Otherside and the interior. Cyan `#59E6FF` and magenta `#FF4DFF` are for the hero and the UI. Green and pink are accents only.
- UI uses faceted black panels with a neon border: no flat translucent boxes and no native text. The game has one font only, the AR-124 neon font (`src/neonText.tsx`).
- 2D art and textures come from ai-studio (Flux) using the base prompt in STYLE.md, never procedurally.
