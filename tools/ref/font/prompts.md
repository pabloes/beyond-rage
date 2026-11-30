# Game font (AR-165): solid glyph sources

Generated with ai-studio, model `flux3-klein`, on 2026-11-30. Full-size originals in `src/`, saved with
`download_mcp_file`. Replaces the hollow neon font of AR-124 (kept in `neon/` with its prompts and script).
Reference: the admin's capture (the solid "CROUCH" label).

| File | ai-studio file id | Seed | Tool, inputs |
|---|---|---|---|
| `01_ABCDEF.png` | `f_rvgbQk11-J0L` | 3101 (1st of 2) | `generate_image` 1536x512, prompt A. Style anchor |
| `02_GHIJKL.png` | `f_CtpDZ5F_a3hV` | 3102 | `edit_image` 01, prompt B |
| `03_MNOPQR.png` | `f_PvoJvSH7JQOg` | 3103 | `edit_image` 01, prompt B + "The Q has a short clear diagonal tail." |
| `04_STUVWX.png` | `f_6PY0Ea6GBdGc` | 3104 | `edit_image` 01, prompt B |
| `05_YZ1234.png` | `f_OevDa0nR1Op4` | 3105 | `edit_image` 01, prompt B ("characters", "letters and digits") |
| `06_567890.png` | `f_WpK0FrsRkUkV` | 3106 | `edit_image` 01, prompt B ("digits") + "The zero is a narrow chamfered ring." |
| `07_punct.png` | `f_BUVRDVI1bBUR` | 3110 | `edit_image` [`f_z9ZRGNo_LrgM` (seed 3107, prompt C), 01], prompt D |
| `08_symbols.png` | `f_n9J0fZLyh69i` | 3112 (1st of 3) | `generate_image` 1536x512, prompt E |
| `09_marks.png` | `f_R8K9tPAZeLsA` | 3109 | `edit_image` 01, prompt F |

Rejected: `f_NXpL9RA2I33Q` (lighter anchor), `f_z9ZRGNo_LrgM` (round dots), `f_EdScW1OK5M1n` and
`f_oprJe4w3ZRua` (thin symbols).

**A** — Game UI font glyph sheet: the six capital letters "A B C D E F" in one single horizontal row, widely spaced with large black gaps between letters. Heavy extra-bold condensed arcade action typeface, slight forward italic slant, completely solid filled pure white letters, opaque flat white fill, sharp chamfered angular corners, small clean counters. Every letter same height and sitting on the same baseline. Flat pure black background. Flat 2D front view, crisp vector-like edges. No outline-only letters, no hollow strokes, no neon, no glow, no shadow, no gradient, no texture, no 3D, no other text.

**B** — Replace the letters with the six capital letters "G H I J K L" in exactly the same typeface: same heavy condensed solid filled white italic letters, same stroke weight, same chamfered corners, same letter height and baseline, one single horizontal row, widely spaced with large black gaps, flat pure black background. No other text.

**C** — Replace the letters with these six punctuation marks, in order from left to right: exclamation mark "!", question mark "?", period ".", comma ",", colon ":", semicolon ";". Same heavy solid filled white italic style, same stroke weight, chamfered angular corners. The exclamation and question marks are as tall as the original capitals; the period, comma, colon and semicolon are small and sit on the same baseline. One single horizontal row, widely spaced with large black gaps, flat pure black background. No letters.

**D** — Edit the first image: keep the same layout of "!" "?" "." "," ":" ";" in one row on flat pure black, but make every dot a big chunky slanted square block, identical in shape and size to the square dot under the exclamation mark (never round). The comma is that same square block with a short thick slanted tail below. Strokes as thick as the stems of the letters in the second image. Solid filled white, italic. No letters.

**E** — Game UI font glyph sheet in an ultra-black extra-heavy condensed arcade action typeface: six symbols in one single horizontal row, from left to right: "-", "/", "%", "(", ")", "×". Massive chunky strokes, very thick, each stroke as wide as one quarter of the symbol height divided by one, slight forward italic slant, completely solid filled pure white, sharp chamfered angular corners, straight faceted segments instead of curves, parentheses built from three straight thick segments, percent sign with two chunky solid chamfered rings. Widely spaced, flat pure black background, flat 2D front view. No thin lines, no round shapes, no glow, no shadow, no letters, no other text.

**F** — Replace the letters with five small typographic marks, in order from left to right: a single straight apostrophe "'", a double quotation mark made of two short strokes, an acute accent mark "´" (short thick slanted stroke rising to the right), a tilde "~" (short thick wave), a dieresis "¨" (two small chamfered dots side by side). Same heavy solid filled white italic style. All five marks in one single horizontal row in the upper half, widely spaced with large black gaps, flat pure black background. No letters.

Composed in `tools/gen_font_atlas.py` from those glyphs: `·` (raised period), `’` (apostrophe), `"` (two
apostrophes), `¡ ¿` (`! ?` rotated 180°), `Á É Í Ó Ú Ñ Ü` (base letter + mark at 75 %). The script also
tints the fill and adds the dark outline and drop shadow around the glyph mask.

Rebuild: `python3 tools/gen_font_atlas.py` → `assets/images/ui/font/neon_{white,cyan,magenta,red,gold}.png`
(1024×512), `src/neonFontMetrics.ts`, `tools/ref/font/specimen.png`.
