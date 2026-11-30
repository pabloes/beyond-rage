import ReactEcs, { UiEntity, UiTransformProps } from '@dcl/sdk/react-ecs'
import { NEON_FONT, NEON_GLYPHS } from './neonFontMetrics'

/** The game's only font (AR-165): Flux-generated solid italic glyphs, one pre-tinted atlas per colour
 *  (mobile ignores tint on `uvs` crops), built by tools/gen_font_atlas.py. */
export type NeonColor = 'white' | 'cyan' | 'magenta' | 'red' | 'gold'
export type NeonAlign = 'left' | 'center' | 'right'

/** Cap height relative to `size`, so `size` matches a Label `fontSize` visually. */
const CAP_RATIO = 0.7
const LINE_RATIO = 1.7

const ALIASES: Record<string, string> = { '‘': '’', '“': '"', '”': '"', '–': '-', '—': '-', '•': '·' }

function normalize(text: string): string {
  let out = ''
  for (const ch of text.toUpperCase()) {
    const c = ALIASES[ch] ?? ch
    out += c === '\n' || NEON_GLYPHS[c] ? c : ' '
  }
  return out
}

function advance(c: string): number {
  return NEON_GLYPHS[c]?.[4] ?? NEON_FONT.space
}

/** Width in atlas px of an already normalized single line. */
function lineWidth(line: string): number {
  let w = 0
  for (const c of line) w += advance(c)
  return line.length > 0 ? w - NEON_FONT.track : 0
}

function scaleOf(size: number): number {
  return (size * CAP_RATIO) / NEON_FONT.cap
}

function layoutLines(text: string, maxWidth?: number): string[] {
  const lines: string[] = []
  for (const para of text.split('\n')) {
    let cur = ''
    for (const word of para.split(' ')) {
      const cand = cur ? cur + ' ' + word : word
      if (maxWidth !== undefined && cur && lineWidth(cand) > maxWidth) {
        lines.push(cur)
        cur = word
      } else {
        cur = cand
      }
    }
    lines.push(cur)
  }
  return lines
}

/** Width in screen px of `value` drawn on one line at `size`. */
export function measureNeonText(value: string, size: number): number {
  return Math.max(0, ...normalize(value).split('\n').map(lineWidth)) * scaleOf(size)
}

/** Height in screen px of one line of NeonText at `size`. */
export function neonLineHeight(size: number): number {
  return size * CAP_RATIO * LINE_RATIO
}

export type NeonTextProps = {
  value: string
  /** Same meaning as a Label's fontSize: the cap height is 0.7 × size. */
  size: number
  color?: NeonColor
  align?: NeonAlign
  /** Word-wrap at `maxWidth` (screen px). Explicit '\n' always breaks. */
  wrap?: boolean
  maxWidth?: number
  /** Extra layout for the container (margin, position, flexShrink…); width/height are computed. */
  uiTransform?: UiTransformProps
}

/** Image text: one UiEntity per glyph cropped with `uvs`. Lowercase is drawn as uppercase,
 *  characters missing from the font become spaces. Outline and shadow are in the art: no stacked copies. */
export function NeonText(props: NeonTextProps) {
  const k = scaleOf(props.size)
  const lineH = neonLineHeight(props.size)
  const cap = props.size * CAP_RATIO
  const baseline = (lineH + cap) / 2
  const text = normalize(props.value)
  const lines = layoutLines(text, props.wrap && props.maxWidth ? props.maxWidth / k : undefined)
  const widths = lines.map(lineWidth)
  const boxW = props.wrap && props.maxWidth ? props.maxWidth : Math.max(0, ...widths) * k
  const src = `assets/images/ui/font/neon_${props.color ?? 'white'}.png`
  const { atlasW, atlasH, cellH, ascent } = NEON_FONT
  const align = props.align ?? 'left'

  return (
    <UiEntity
      uiTransform={{
        ...props.uiTransform,
        width: boxW,
        height: lineH * lines.length,
        flexDirection: 'column',
        alignItems: align === 'center' ? 'center' : align === 'right' ? 'flex-end' : 'flex-start'
      }}
    >
      {lines.map((line, li) => {
        const glyphs = []
        let pen = 0
        for (const c of line) {
          const g = NEON_GLYPHS[c]
          if (g) {
            const [x, y, w, bearing] = g
            const u0 = x / atlasW
            const u1 = (x + w) / atlasW
            const vTop = 1 - y / atlasH
            const vBot = 1 - (y + cellH) / atlasH
            glyphs.push(
              <UiEntity
                key={`${li}-${pen}`}
                uiTransform={{
                  positionType: 'absolute',
                  position: { left: (pen + bearing) * k, top: baseline - ascent * k },
                  width: w * k,
                  height: cellH * k
                }}
                uiBackground={{ textureMode: 'stretch', texture: { src }, uvs: [u0, vBot, u0, vTop, u1, vTop, u1, vBot] }}
              />
            )
          }
          pen += advance(c)
        }
        return <UiEntity key={li} uiTransform={{ width: widths[li] * k, height: lineH, flexShrink: 0 }}>{glyphs}</UiEntity>
      })}
    </UiEntity>
  )
}
