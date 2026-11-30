# Texturas de Otherside

## Primera entrega · v1.0-rc.93

Originales de referencia generados con el MCP ai-studio, modelo `flux3-klein`, dos imágenes por encargo. Referencias `tools/ref/concepts/rift/rift_thorn_forest.png` y `rift_wolx_trail.png`.

### bark-original.png / bark-alt.png · 1024 × 1024, semilla 1211

Seamless tileable game texture, flat front-on orthographic view filling the whole frame: charred black obsidian tree bark, deep vertical fibrous grooves and cracked plates of burnt wood turned to glossy black volcanic glass, thin branching glowing crimson red veins of light running inside the cracks like embers, everything else near-black charcoal and dark gray. Only black, dark gray and saturated pure red. No orange, no yellow, no blue, no purple. Even lighting, no shadows from outside, no perspective, no objects, no text. High detail PBR albedo texture for a professional video game.

### ground-original.png / ground-alt.png · 1024 × 1024, semilla 1212

Seamless tileable game texture, straight top-down orthographic view filling the whole frame: black volcanic obsidian ground, cracked dry black stone slabs and fine black ash, a network of thin jagged fissures glowing saturated crimson red from inside, sparse and irregular, most of the surface very dark charcoal with subtle glossy glints. Only black, dark gray and pure red. No orange, no yellow, no lava pools, no blue, no purple. Even lighting, no perspective, no objects, no text. High detail ground texture for a professional video game.

(Se eligió la segunda imagen: la primera tenía puntos calientes anaranjados.)

### backdrop-original.png + backdrop-alt.png · 2048 × 512, semilla 1213

Ultra wide panoramic painted background for a dark 2D side-scrolling video game, side-on view, a dead thorn forest in another dimension: several layers of leafless black tree silhouettes with jagged spiky thorny branches receding into thick blood red mist, nearest layer pure black, farther layers fading into deep crimson haze, a large soft crimson glow in the center of the sky, dark red low fog over flat ground at the bottom, a thin bright red horizon line, sky above fading to pure black at the top. Only black and shades of red. No sun disk, no moon, no characters, no buildings, no text, no orange, no blue, no purple. Professional game art matte painting, cinematic, atmospheric depth.

(Se usan las dos imágenes del lote, unidas con un fundido de 256 px.)

### Posproceso de la primera entrega

- Corteza y suelo: repetibles sin costura (mezcla con copia desplazada media baldosa), 512 × 512; cuerpo gris neutro oscurecido + vetas rojas aisladas del canal rojo como mapa emisivo (`bark-emissive`, `ground-emissive`).
- Telón: panorama 4096 × 512 convertido a rampa solo roja (sin rosas), halo rojo suave detrás del sol negro 3D (x 46, y 8), fundido a negro arriba; partido en cuatro paneles 1024 × 512 (`backdrop-0..3`), cada uno 23,25 × 11,625 m en x 1,5–94,5, z 29,235, línea de suelo pintada en y ≈ 0.
- Todo en JPEG calidad 90, potencias de dos, ≤ 1024 px. Hoja de contacto: `contact_sheet.png`.

## Repintado angular de Otherside

Originales generados con `ai-studio.generate_image`, modelo `flux3-klein`, una imagen por encargo. Referencias de dirección artística `rift_thorn_forest.png` y `rift_wolx_trail.png` bajo `tools/ref/concepts/rift/`.

### angular-bark-original.png, 1024 × 1024, semilla 12141

Square seamless PBR albedo texture for a stylized action game, flat orthographic scan filling every pixel. Charred black obsidian wood, long vertical strips of faceted burnt bark like broken slate, broad planar dark charcoal facets and hard beveled edges, occasional very fine pure saturated red lit seams made only of straight line segments meeting at sharp angles. Sparse seams with large dark quiet regions. Clean art-directed graphic game material, black on charcoal, no raised rounded organic forms, no pink, orange, purple or blue, no white, no vignette, no external light, no perspective, no typography.

### angular-ground-original.png, 1024 × 1024, semilla 12142

Square seamless stylized video game terrain albedo, true orthographic top-down close-up of matte black volcanic stone, filling every pixel. Large shallow irregular polygonal slabs of flat faceted charcoal obsidian. A very sparse network of extremely fine dark saturated crimson fissures formed by straight diagonal segments and crisp angular forks. Near-black overall, subdued details that leave room for combat effects, graphic sharp edges, no bright magma, no round cracks, no pink, orange or cool color, no white, no objects, no shadows, no perspective, no text.

### angular-backdrop-original.png, 2048 × 768, semilla 12143

Ultra-wide hand-painted background for a premium 2.5D side-scrolling action game, perfectly side-on with flat horizon low at about 85 percent from top. A distant dead forest made of sharp geometrical black silhouettes: sparse trunks that kink in just a few straight segments and fork into long needle-point triangular thorn branches at acute angles, like black obsidian shards. Staggered size and multiple low-contrast silhouettes receding into restrained deep blood-red haze. Vast dark negative space in the upper half fading to pure black at the top and edges. Dim deep crimson fog behind the trees, sparse soft crimson diffusion in the sky, only neutral black and pure deep red. No eclipse or sun, no foreground, no ground perspective, no glowing outlines, no round or gnarled organic branches, no blue, purple, pink, orange, stars, characters, or typography.

Ejecutar `python3 tools/ref/textures/otherside/process.py` y `python3 tools/gen_campaign_models.py dimension` desde la raíz. El posproceso ajusta los niveles, une los bordes de las baldosas de 512 × 512, extrae su emisivo del rojo generado y gradúa el telón para el eclipse. Los cuatro paneles de 1024 × 512 cubren 93 × 24 m a z = 29,23. Se prolongan en negro por encima del encuadre del duelo gigante. El extremo izquierdo reutiliza el borde del primer panel para cubrir el límite de la cámara cercana. La hoja de contacto muestra los originales y los mapas embebidos.
