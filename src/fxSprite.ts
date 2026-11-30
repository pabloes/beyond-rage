import { Entity, Material, MaterialTransparencyMode, TextureWrapMode } from '@dcl/sdk/ecs'
import { Color3, Color4 } from '@dcl/sdk/math'

export function setFxMaterial(e: Entity, name: string, color: Color3, alpha = 1, glow = 1, wrapMode = TextureWrapMode.TWM_CLAMP) {
  const texture = Material.Texture.Common({ src: `assets/images/fx/${name}.png`, wrapMode })
  Material.setPbrMaterial(e, {
    texture,
    emissiveTexture: texture,
    albedoColor: Color4.create(color.r, color.g, color.b, alpha),
    emissiveColor: color,
    emissiveIntensity: glow,
    transparencyMode: MaterialTransparencyMode.MTM_ALPHA_BLEND,
    castShadows: false
  })
}
