import { getImage, imageAlt, imageSrc, imageSrcSet, IMAGE_SIZES, type ImageId } from "./images";
/**
 * The image shape an image carries (used by `Picture`). It matches an entry of `web/public/img/credits.json` once the
 * image pipeline (task 18.1) lands; pages pass `{src, srcSet, alt, credit}` directly.
 * Use `alt=""` for a purely decorative photograph.
 */
export interface ImageSpec {
  src: string;
  srcSet?: string;
  sizes?: string;
  alt: string;
  /** Short credit line, for example "Author, licence". Shown as a small caption chip. */
  credit?: string;
  width?: number;
  height?: number;
}

/** Short credit line for an image, for example "Erwin Cole, USDA Natural Resources Conservation Service". */
export function imageCredit(id: ImageId): string {
  const c = getImage(id);
  return c.note ? `${c.author}. ${c.note}` : c.author;
}

/** An `ImageSpec` (for hero images) for a manifest image: srcset, intrinsic size, alt and credit. */
export function imageSpecOf(id: ImageId, sizes: string = IMAGE_SIZES): ImageSpec {
  const meta = getImage(id);
  return {
    src: imageSrc(id),
    srcSet: imageSrcSet(id),
    sizes,
    alt: imageAlt(id),
    credit: imageCredit(id),
    width: meta.width,
    height: meta.height,
  };
}

/**
 * Usage: `<Picture id="aerial-contour-farms" sizes="(min-width: 1024px) 50vw, 100vw" className="h-64 w-full" showCredit />`
 * A local photograph with `srcset`, `sizes`, intrinsic width and height (no layout shift) and the alt text
 * from the credits manifest. Lazy-loaded unless `priority` (use only for the first screen). `className`
 * styles the `<img>`; it is `object-cover` by default, so give it a height to crop. `showCredit` adds a
 * small credit chip over the lower-right corner, so wrap the image in a `relative` parent only when you
 * need the chip somewhere else: by default the component renders its own wrapper (`<span class="relative block">`).
 * Pass `alt=""` for a purely decorative use.
 */
export function Picture({
  id,
  sizes = IMAGE_SIZES,
  className = "",
  priority = false,
  showCredit = false,
  alt,
}: {
  id: ImageId;
  sizes?: string;
  className?: string;
  priority?: boolean;
  showCredit?: boolean;
  alt?: string;
}) {
  const meta = getImage(id);
  const img = (
    <img
      src={imageSrc(id)}
      srcSet={imageSrcSet(id)}
      sizes={sizes}
      alt={alt ?? imageAlt(id)}
      aria-hidden={alt === "" ? true : undefined}
      width={meta.width}
      height={meta.height}
      loading={priority ? "eager" : "lazy"}
      decoding="async"
      fetchPriority={priority ? "high" : undefined}
      className={`object-cover ${className}`}
    />
  );
  if (!showCredit) return img;
  return (
    <span className="relative block">
      {img}
      <span className="absolute bottom-2 right-2 max-w-[calc(100%-1rem)] rounded-md bg-black/60 px-2 py-1 text-[0.7rem] leading-tight text-white">
        Photo: {imageCredit(id)}
      </span>
    </span>
  );
}
