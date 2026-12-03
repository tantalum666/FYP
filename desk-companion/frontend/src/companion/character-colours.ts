import { Color, Source, type Texture } from "three";
import { MToonMaterial } from "@pixiv/three-vrm";
import { EYES, HAIR, type Appearance } from "./appearance";

type Original = {
  color: Color;
  shade: Color;
  map: Texture | null;
  shadeMap: Texture | null;
};

/** Recolour the material without mixing the author’s original hue into the chosen hue. */
export class CharacterColours {
  private originals = new Map<MToonMaterial, Original>();
  private neutral = new Map<Texture, Texture>();

  remember(material: MToonMaterial) {
    this.originals.set(material, {
      color: material.color.clone(),
      shade: material.shadeColorFactor.clone(),
      map: material.map,
      shadeMap: material.shadeMultiplyTexture,
    });
  }
  private luminance(source: Texture | null): Texture | null {
    if (!source) return null;
    const cached = this.neutral.get(source);
    if (cached) return cached;
    const image = source.image as HTMLImageElement | ImageBitmap | undefined;
    if (!image?.width || !image.height) return source;
    const canvas = document.createElement("canvas");
    canvas.width = image.width;
    canvas.height = image.height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return source;
    ctx.drawImage(image, 0, 0);
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
    for (let i = 0; i < pixels.data.length; i += 4) {
      const y =
        (0.2126 * pixels.data[i] +
          0.7152 * pixels.data[i + 1] +
          0.0722 * pixels.data[i + 2]) /
        255;
      const light = Math.round(255 * Math.sqrt(y));
      pixels.data[i] = light;
      pixels.data[i + 1] = light;
      pixels.data[i + 2] = light;
    }
    ctx.putImageData(pixels, 0, 0);
    const texture = source.clone();
    texture.source = new Source(canvas);
    texture.needsUpdate = true;
    this.neutral.set(source, texture);
    return texture;
  }
  apply(value: Appearance) {
    for (const [mat, source] of this.originals) {
      const tint = /hair|brow/i.test(mat.name)
        ? HAIR[value.palette]
        : /eyeiris/i.test(mat.name)
          ? EYES[value.iris]
          : null;
      mat.map = tint ? this.luminance(source.map) : source.map;
      mat.shadeMultiplyTexture = tint
        ? this.luminance(source.shadeMap)
        : source.shadeMap;
      mat.color.copy(source.color);
      mat.shadeColorFactor.copy(source.shade);
      if (tint) {
        mat.color.set(tint[0]);
        mat.shadeColorFactor.set(tint[1]);
      }
    }
  }
  dispose() {
    for (const [mat, source] of this.originals) {
      mat.map = source.map;
      mat.shadeMultiplyTexture = source.shadeMap;
    }
    for (const texture of this.neutral.values()) texture.dispose();
    this.originals.clear();
    this.neutral.clear();
  }
}
