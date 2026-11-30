---
name: concept-art
description: Generate 2D concept art illustrations for Beyond Rage with the ai-studio MCP (Flux). Use when asked for concept art, mood boards, or visual proposals for a stage, character, enemy or cinematic. Output goes to tools/ref/concepts/<topic>/ only; never touches game code or assets.
---

# Concept art

Concept art is for exploring ideas before anyone builds them. It is never part of the game.

## Rules

1. **2D illustrations only.** No 3D models, Blender scenes, glTF, game assets or changes to game code.
2. **ai-studio MCP, not Codex.** Generate every image with the `ai-studio` MCP: `generate_image` with `flux3-klein` (default) or `z-image-turbo` (quick sketches); `edit_image` with `qwen-image-edit` to vary or touch up an approved image. Check `list_models` if unsure what is installed and `job_status` for long jobs. Don't use gpt-image or Codex. If ai-studio isn't available, say so and stop. Don't substitute procedural scripts (PIL, Blender, SVG, etc.).
3. **Files through Roadmap.** Save full-size images with `download_mcp_file` and attach proposals to the task with `attach_mcp_file`. Never download through the shell or ask for the MCP key.
4. **Art direction.** The design department directs all graphics and approves the proposals.
5. **Don't touch** `src/`, `assets/`, `main.crdt`, `scene.json` or any other project file outside the output folder.

## Output

Write everything to `tools/ref/concepts/<topic>/` (`<topic>` in kebab-case, e.g. `throne-room`):

- 3–6 proposals as PNG, 16:9 (e.g. 1600×900), with descriptive names: `<topic>_<idea>.png`.
- `contact_sheet.png`: every proposal on one sheet, each labelled with its file name.
- `prompts.md`: one section per image with the file name, the exact prompt used, the model and seed, and one line on what idea it explores.

## Look

- Black or near-black background. Black silhouettes stay readable against a dim red haze.
- Thin, sharp red lines in the Wolx style (≈ `#FF1C34`) with a neon glow. Hot pink/white only for highlights.
- High contrast and little detail beyond the line work. No photorealism and no full-colour palettes unless the request asks for one.
- Existing reference: `tools/ref/rift_concepts/` (made by `tools/gen_rift_concepts.py`, procedural; use it only as a style reference). Look at it before writing prompts and match its palette and mood.

## Steps

1. Read the request and the reference images. Pick 3–6 distinct ideas, not variations of one.
2. Write a prompt per idea that includes the look above. Generate with ai-studio and save with `download_mcp_file`.
3. Save the PNGs, build `contact_sheet.png` and write `prompts.md`.
4. Attach the proposals with `attach_mcp_file`. Report the folder, the file list and one line per proposal. Make no other changes.
