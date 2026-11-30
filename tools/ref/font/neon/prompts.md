# Neon font (AR-124): glyph sources

Generated with ai-studio (Flux, `flux3-klein`) by worker #602 on 2026-11-29. Full-size originals
saved with `download_mcp_file` in `src/`. The worker's run was cut off before it wrote this file,
so the exact prompt texts were not kept. What is on record:

| File | ai-studio file id | Glyphs | How it was made |
|---|---|---|---|
| `01_ABCDEF.png` | `f_vKdXTJgfrL4c` | A B C D E F | `generate_image`, seed 1201: bold angular geometric capitals, hollow white neon-tube outline with glow halo, flat black background (style base: `tools/ref/style/STYLE.md`) |
| `02_GHIJKL.png` | `f_TTyq6cQrSgRb` | G–L | `edit_image` from 01 (same weight, height, style) |
| `03_MNOPQR.png` | `f_vvbFaapzCUpZ` | M–R | `edit_image` from 01 |
| `04_STUVWX.png` | `f_eKW39DIYCu3O` | S–X | `edit_image` from 01 |
| `05_YZ0123.png` | `f_ouStXUEQGbRP` | Y Z (0) 1 2 3 | `edit_image` from 01; its 0 matched the O, so it is skipped |
| `06_456789.png` | `f_qg8HBJ15lqLm` | 4–9 | `edit_image` from 01 |
| `07_102030.png` | `f_XkvWy8WyD77k` | 0 (narrow octagon) | redo, seed 2007; only the first 0 is used |
| `08_punct1.png` | `f_zxtU3K7f8uAB` | ! ? . , : (;) | redo in angular style, seed 2010; its ; was malformed and is skipped |
| `09_punct2.png` | `f_ChzcgGofTPSK` | - / % ( ) × | seed 2011 |
| `10_marks.png` | `f_Jhch6-va4q25` | ' ’ " ´ ˜ ¨ | seed 2012 |

Composed in `tools/gen_font_atlas.py` from those glyphs (no drawing): `;` (period over comma),
`·` (raised period), `¡ ¿` (`! ?` rotated 180°), `Á É Í Ó Ú Ñ Ü` (base letter + mark at 70 %).

Rebuild: `python3 tools/gen_font_atlas.py` → `assets/images/ui/font/neon_{white,cyan,magenta,red,gold}.png`
(1024×1024), `src/neonFontMetrics.ts`, `tools/ref/font/specimen.png`.
