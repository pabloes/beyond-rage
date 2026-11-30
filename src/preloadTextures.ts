/**
 * Texturas sueltas que el código usa de assets/images (AR-182), en dos grupos.
 * Críticas: se ven al empezar o en combate; entran en el AssetLoad de la pantalla de carga.
 * Diferidas: salen tarde; se precargan en segundo plano al mostrar el mapa (introMap.ts).
 * Toda imagen que use la UI debe estar aquí: textureWarmer.tsx monta ambos grupos (AR-191).
 */
const img = (dir: string, names: string[], ext = 'png') => names.map((n) => `assets/images/${dir}/${n}.${ext}`)

export const CRITICAL_TEXTURES: string[] = [
  'assets/images/title-logo.png',
  ...img('intro', ['map_bg', 'stamp_cleared']),
  ...img('ui/font', ['white', 'cyan', 'magenta', 'red', 'gold'].map((c) => `neon_${c}`)),
  ...img('portraits', ['hero', 'princess', 'wolx', 'child']),
  ...img('ui', ['arrow-left', 'coin-icon', 'controls-frame', 'health-frame', 'heart', 'life-heart', 'power-icon', 'zeroxwork-badge']),
  ...img('ui/howto', ['panel', 'portrait'], 'jpg'),
  'assets/images/ui/howto/keycap.png',
  ...img('pickups', ['coin', 'health', 'power', 'shield', 'triple', 'bubble', 'buff-frame']),
  ...img('fx', [
    'meter-frame', 'fractured-ring', 'fractured-beam', 'charge-crystal', 'combat-burst', 'mouth-marker', 'viper_laser',
    'fist_cannon_L', 'fist_cannon_R', 'fist_pulse_L', 'fist_pulse_R',
    'beam_core', 'beam_flash', 'beam_orb', 'beam_ring',
    'spore_core', 'spore_flash', 'spore_halo', 'spore_motes', 'spore_ring', 'spore_splash', 'spore_trail',
    'shock_crack', 'shock_crest', 'shock_ring', 'shock_splash', 'shock_swirl', 'shock_trail_L', 'shock_trail_R'
  ])
]

export const DEFERRED_TEXTURES: string[] = [
  'assets/images/ending/victory_story.jpg',
  'assets/images/ending/wolx_heart.png',
  'assets/images/ui/final_stage_shadow.png',
  'assets/images/ui/wolx_enraged.png',
  ...img('fx', ['rift_core', 'rift_flash', 'rift_ground', 'rift_halo', 'rift_portal', 'rift_rim_a', 'rift_rim_b', 'rift_spark'])
]
