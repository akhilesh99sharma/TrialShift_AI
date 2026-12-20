// Builds responsive WebP images from web/img-src/ into web/public/img/ and writes credits.json.
// Metadata (EXIF, ICC, XMP) is dropped; credit data lives in credits.json only.
// Fails with a non-zero exit code if any output cannot fit its size limit.
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const srcDir = path.join(root, 'img-src');
const outDir = path.join(root, 'public', 'img');
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'scripts', 'images.manifest.json'), 'utf8'));

const WIDTHS = [640, 1024, 1280, 1600];
const MIN_QUALITY = 50; // below this a width is skipped when it cannot fit its limit (the smaller widths remain)
const KB = 1024;
// Per-width byte limits. Hero 1600 px: 250 KB; every other width at or above 1280 px: 150 KB.
const limit = (role, w) => (w === 640 ? 80 : w === 1024 ? 130 : role === 'hero' && w === 1600 ? 250 : 150) * KB;

fs.mkdirSync(outDir, { recursive: true });
let failed = false;
const entries = [];

for (const img of manifest.images) {
  const input = path.join(srcDir, img.original);
  if (!fs.existsSync(input)) {
    console.error(`MISSING original: ${img.original}`);
    failed = true;
    continue;
  }
  for (const key of ['alt', 'author', 'licence', 'licence_url', 'source_url']) {
    if (!img[key]) {
      console.error(`${img.id}: manifest field "${key}" is empty`);
      failed = true;
    }
  }
  // Optional crop_pct trims scanned-slide borders from every edge before resizing.
  const full = await sharp(input).rotate().metadata();
  const t = img.crop_pct ? img.crop_pct / 100 : 0;
  const region = { left: Math.round(full.width * t), top: Math.round(full.height * t), width: Math.round(full.width * (1 - 2 * t)), height: Math.round(full.height * (1 - 2 * t)) };
  const prep = () => sharp(input).rotate().extract(region);
  const meta = { width: region.width, height: region.height };
  const aspect = meta.height / meta.width;
  const files = [];
  for (const w of WIDTHS) {
    if (w > meta.width) continue;
    const max = limit(img.role, w);
    let buf = null;
    let used = 0;
    for (let q = 80; q >= (w >= 1280 ? MIN_QUALITY : 30); q -= 4) {
      buf = await prep().resize({ width: w }).webp({ quality: q, effort: 6 }).toBuffer();
      used = q;
      if (buf.length <= max) break;
    }
    const name = `${img.id}-${w}.webp`;
    const ok = buf.length <= max;
    if (!ok && w >= 1280) {
      console.log(`skip ${name}: ${(buf.length / KB).toFixed(1)} KB at q${used} exceeds ${max / KB} KB`);
      continue;
    }
    if (!ok) failed = true;
    fs.writeFileSync(path.join(outDir, name), buf);
    const h = Math.round(w * aspect);
    files.push({ file: name, width: w, height: h, bytes: buf.length });
    console.log(`${ok ? 'ok  ' : 'FAIL'} ${name} q${used} ${(buf.length / KB).toFixed(1)} KB (limit ${max / KB} KB)`);
  }
  const largest = files[files.length - 1];
  entries.push({
    id: img.id,
    src: `/img/${largest.file}`,
    files,
    alt: img.alt,
    author: img.author,
    licence: img.licence,
    licence_url: img.licence_url,
    source_url: img.source_url,
    ...(img.note ? { note: img.note } : {}),
    retrieved: manifest.retrieved,
    width: largest.width,
    height: largest.height,
  });
}

const creditsJson = JSON.stringify({ retrieved: manifest.retrieved, images: entries }, null, 2) + '\n';
fs.writeFileSync(path.join(outDir, 'credits.json'), creditsJson);
// Vite cannot import from public/, so a copy lives next to src/ui/images.ts for the typed helpers.
fs.writeFileSync(path.join(root, 'src', 'ui', 'credits.json'), creditsJson);
console.log(`credits.json: ${entries.length} images`);
if (failed) {
  console.error('Image build failed (missing file, empty credit field or size limit exceeded).');
  process.exit(1);
}



