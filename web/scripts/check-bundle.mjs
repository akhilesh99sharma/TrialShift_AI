// Fails when the static import closure of the Landing/Overview entry contains a chunk it must not load (Req 16.2).
// Reads dist/.vite/manifest.json, so run `vite build` first. Only `imports` are followed; `dynamicImports` are lazy.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const dist = path.resolve(here, "..", "dist");
const manifestPath = path.join(dist, ".vite", "manifest.json");
if (!fs.existsSync(manifestPath)) {
  console.error(`check-bundle: ${manifestPath} not found. Run the build first.`);
  process.exit(1);
}
const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));

const FORBIDDEN =
  /vendor-maplibre|vendor-echarts|MapPanel|ChartPanel|WhereToTest|VarietyPrediction|WhatToTestNext|ClimateMapPage|PlannerPage|BenchmarkPage/;

const indexKey = Object.keys(manifest).find((k) => manifest[k].isEntry);
const landingKeys = Object.keys(manifest).filter((k) =>
  /(^|[\\/_])(Landing|Overview)(\.tsx|-[\w-]+\.js)$/.test(k),
);
if (!indexKey || landingKeys.length === 0) {
  console.error("check-bundle: the index entry or the Landing/Overview chunk is missing from the manifest.");
  process.exit(1);
}

const seen = new Set();
const walk = (key) => {
  if (seen.has(key) || !manifest[key]) return;
  seen.add(key);
  for (const k of manifest[key].imports ?? []) walk(k);
};
[indexKey, ...landingKeys].forEach(walk);

let bytes = 0;
for (const k of seen) {
  const f = path.join(dist, manifest[k].file);
  if (fs.existsSync(f)) bytes += fs.statSync(f).size;
}
console.log(`check-bundle: closure ${[...seen].map((k) => manifest[k].file).join(", ")} (${bytes} bytes)`);

const bad = [...seen].filter((k) => [k, manifest[k].file, manifest[k].src ?? ""].some((s) => FORBIDDEN.test(s)));
if (bad.length) {
  console.error(`check-bundle: forbidden chunk in the Landing closure: ${bad.join(", ")}`);
  process.exit(1);
}
console.log("check-bundle: ok");
