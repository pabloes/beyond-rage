# Intro map · ronda 2 (AR-144, instrucción #781)

Petición: que se parezca menos al Otherside. Se mantiene el mapa pixel art actual (`assets/images/intro/map_bg.png`) y se cambia el estilo.
Método: `edit_image` (qwen-image-edit) sobre `map_bg.png` (subido como `f_1Kc2-nHyslk9`), con la misma isla, los mismos hitos, el mismo camino y los mismos rótulos. Salida: 1392×752.

## A · intro-map_lowpoly-diorama.png (recomendada)
Diorama low-poly facetado en una noche de luna: mar azul marino, pinos verde azulado y montañas gris violeta. El rojo solo aparece en el árbol de Red Woods, el sendero lleva farolillos dorados y el castillo es violeta con luz magenta y puerta cian.
Modelo qwen-image-edit · seed 173349860945517 · job j_40hDUVnXlVV2 · file f__IyQ6RmS9Y9i

> Redraw this exact map in a different art style, keeping the identical composition: same island shape, same mountains, same river, same forests, same five landmarks in the same positions (docks with sailboat bottom-left, big red tree, stone bridge over the river, rampart gate, purple castle top-right), the same dotted path between them, the compass at top-left and all text labels exactly as they are. New style: stylized low-poly 3D diorama render with flat faceted shapes and hard edges, smooth clean geometry instead of pixels. Moonlit night palette: deep navy blue sea, dark blue-green pine forests, cold grey-violet faceted mountains, glossy dark river with soft reflections, the red woods tree in warm crimson autumn leaves, warm golden lantern glow along the path, the castle in dark violet stone with soft magenta window lights and a cyan glowing gate. Natural fantasy world colors, not a black void, no red neon lines.

## B · intro-map_painted-dusk.png
Mapa ilustrado a mano con pincel y contorno de tinta, al anochecer: mar verde azulado, montañas con nieve y un único camino ámbar.
Modelo qwen-image-edit · seed 153769712364549 · job j_doc-qh4Ct1nb · file f_jO3YBH8R4AgO

> Redraw this exact map in a different art style, keeping the identical composition: same island shape, same mountains, same river, same forests, same five landmarks in the same positions (docks with sailboat bottom-left, big red tree, stone bridge over the river, rampart gate, castle top-right), the compass at top-left and all text labels exactly as they are. Keep exactly one single path following the same dotted route from the docks to the red tree, down to the bridge, up to the ramparts and on to the castle, with no extra roads or branches. New style: hand-painted dark fantasy illustrated map, painterly brush strokes with crisp ink outlines, like a premium indie game world map. Dusk palette: dark teal sea, muted blue-green forests, slate blue mountains with pale moonlit highlights, the red woods tree in deep crimson, the single path as a glowing warm amber trail, the castle in dark purple stone with pink-magenta window glow and a cyan glowing gate. No pixels, no neon lines.

## C · intro-map_lowpoly-cyan-route.png
Variante de A con el camino convertido en ruta de neón cian (el color del héroe), contorno cian en la costa y brillo especular en las montañas. Es la que más se acerca a la línea gráfica sin usar el rojo del Otherside.
Modelo qwen-image-edit · seed 264541379404103 · job j_JufpzAIW4wyM · file f_7AuNpuqszZJi · editada desde A (f__IyQ6RmS9Y9i)

> Keep this exact image, composition, landmarks, colors and all text labels unchanged. Only replace the dotted lantern path with one single thin continuous glowing cyan neon line with a soft cyan glow halo, following exactly the same route from the docks to the red tree, down to the bridge, up to the ramparts and on to the castle gate, without gaps or branches. Add thin glowing cyan neon outlines to the five landmarks (docks, red tree, bridge, rampart gate, castle). Make the mountains slightly glossier with crisp specular edge highlights.

## Descartadas
- Primera versión de B (seed 124320278985262): el camino se ramificaba.
- Dos intentos de un mapa vectorial facetado (seeds 3709574565630 y 2284870220744): seguían en pixel art y al segundo le faltaba un tramo del camino.

## Para integrar la elegida
- Regenerar o escalar a 1920×1080, porque la salida es 1392×752 (1,85:1). Hay que encajarla en 16:9 sin deformar y comprobar que los hitos coinciden con `ROAD` y `NODES` de `src/introMap.ts`.
- Los rótulos «STAGE n · …» vienen dentro de la imagen, con la tipografía del original. Según STYLE.md §6 deberían ir en la fuente neón (AR-124). Hay que decidir si se quitan del arte y se dibujan desde el código.
- Hay que revisar el fondo atenuado de `src/controlsScreen.tsx`.
