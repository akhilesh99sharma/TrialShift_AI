import { deflateSync } from "node:zlib";
import type { BrowserContext } from "@playwright/test";

/**
 * Offline stand-in for the approved CARTO Positron basemap (Req 26.8).
 *
 * `stubCarto` answers every request to the two approved CARTO hosts from this file, so the default browser run
 * sends nothing to the internet:
 *  - the style URL gets a minimal local style (one background layer and one raster tile source),
 *  - every tile, glyph or sprite URL gets the same blank 256 px PNG.
 * The responses are static, so runs are deterministic. The attribution text matches the real style.
 */
export const CARTO_HOSTS = ["basemaps.cartocdn.com", "tiles.basemaps.cartocdn.com"] as const;
export const STUB_ATTRIBUTION = "© OpenStreetMap contributors © CARTO";
const TILE_HOST = "https://tiles.basemaps.cartocdn.com";

function crc32(buf: Buffer): number {
  let c = ~0;
  for (const b of buf) {
    c ^= b;
    for (let k = 0; k < 8; k++) c = (c >>> 1) ^ (0xedb88320 & -(c & 1));
  }
  return ~c >>> 0;
}
function chunk(type: string, data: Buffer): Buffer {
  const len = Buffer.alloc(4);
  len.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([len, body, crc]);
}
/** A solid, fully opaque 256 by 256 PNG in the Positron land colour. */
function blankTile(): Buffer {
  const size = 256;
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const row = Buffer.concat([Buffer.from([0]), Buffer.alloc(size * 3, 0)]);
  for (let i = 0; i < size; i++) {
    row[1 + i * 3] = 0xee;
    row[2 + i * 3] = 0xf1;
    row[3 + i * 3] = 0xee;
  }
  const raw = Buffer.concat(Array.from({ length: size }, () => row));
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}
export const BLANK_TILE = blankTile();

export const STUB_STYLE = {
  version: 8,
  name: "trialshift-offline-stub",
  sources: {
    stub: {
      type: "raster",
      tiles: [`${TILE_HOST}/stub/{z}/{x}/{y}.png`],
      tileSize: 256,
      maxzoom: 4,
      attribution: STUB_ATTRIBUTION,
    },
  },
  layers: [
    { id: "background", type: "background", paint: { "background-color": "#eef2f0" } },
    { id: "stub-raster", type: "raster", source: "stub" },
  ],
};

const CORS = { "access-control-allow-origin": "*" };

/** Counts of stubbed requests, so a test can assert that the map asked for the basemap. */
export interface StubHits {
  style: number;
  tiles: number;
}

/** Install the stub on a browser context. Page-level routes added by a test (for example `route.abort()`) win over it. */
export async function stubCarto(context: BrowserContext, hits?: StubHits, onRequest?: (host: string) => void): Promise<void> {
  await context.route(
    (url) => (CARTO_HOSTS as readonly string[]).includes(url.hostname),
    (route) => {
      const url = new URL(route.request().url());
      onRequest?.(url.hostname);
      if (url.pathname.endsWith("style.json")) {
        if (hits) hits.style += 1;
        return route.fulfill({ status: 200, contentType: "application/json", headers: CORS, body: JSON.stringify(STUB_STYLE) });
      }
      if (hits) hits.tiles += 1;
      return route.fulfill({ status: 200, contentType: "image/png", headers: CORS, body: BLANK_TILE });
    },
  );
}
