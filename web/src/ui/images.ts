// Typed access to the photo manifest written by `npm run images` (web/public/img/credits.json, copied to src/ui/credits.json).
// Pages use imageSrcSet, IMAGE_SIZES and imageAlt; the Credits section lists IMAGES.
import credits from './credits.json';

export interface ImageFile {
  file: string;
  width: number;
  height: number;
  bytes: number;
}

export interface ImageCredit {
  id: string;
  /** Largest generated file, as a site-root path. */
  src: string;
  files: ImageFile[];
  alt: string;
  author: string;
  licence: string;
  licence_url: string;
  source_url: string;
  note?: string;
  retrieved: string;
  /** Pixel size of `src`. */
  width: number;
  height: number;
}

export const IMAGES: readonly ImageCredit[] = (credits as { images: ImageCredit[] }).images;

export type ImageId =
  | 'hero-maize-sunset'
  | 'field-plots'
  | 'corn-ears'
  | 'drought-cracked-field'
  | 'drought-soil-closeup'
  | 'storm-farmland'
  | 'aerial-contour-farms'
  | 'aerial-patchwork-fields'
  | 'midwest-waterway'
  | 'drone-corn-plots';

export const IMAGE_IDS: readonly ImageId[] = IMAGES.map((i) => i.id as ImageId);

/** Default `sizes` for a full-width banner. */
export const IMAGE_SIZES = '(min-width: 1280px) 1280px, 100vw';

/** Throws when an id has no manifest entry, so a missing credit fails the build or the page. */
export function getImage(id: ImageId): ImageCredit {
  const found = IMAGES.find((i) => i.id === id);
  if (!found) throw new Error(`Image "${id}" has no entry in credits.json`);
  return found;
}

/** URL of a generated file; honours the Vite base ("./" in this project) so the build runs from any folder. */
export function imageUrl(file: string): string {
  return `${import.meta.env.BASE_URL}img/${file}`;
}

/** URL of the largest file, for the plain `src` attribute. */
export function imageSrc(id: ImageId): string {
  const files = getImage(id).files;
  return imageUrl(files[files.length - 1].file);
}

/** `srcset` string such as "./img/x-640.webp 640w, ./img/x-1024.webp 1024w". */
export function imageSrcSet(id: ImageId): string {
  return getImage(id)
    .files.map((f) => `${imageUrl(f.file)} ${f.width}w`)
    .join(', ');
}

export function imageAlt(id: ImageId): string {
  return getImage(id).alt;
}
