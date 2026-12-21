// Cross-route usage check (Requirement 16.4, work unit W2.15).
// For each delete candidate, lists every importer in web/src and web/e2e.
// Named imports through the ui/index.ts barrel count as importers of the
// component's own file. Re-export lines inside the barrel are listed apart
// and never block (the barrel line is removed with the file).
// A candidate is "deletable" when every importer is itself in the delete set,
// otherwise "blocked by X, Y". The script deletes nothing.
// Usage: node scripts/usage-check.mjs [--json path]
import { readFileSync, readdirSync, statSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const WEB = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BARREL = "src/ui/index.ts";

// Delete set, from design.md "Files and components to delete only after a cross-route usage check".
// Footer parts are moved, not deleted, so Footer.tsx is not a candidate.
const CANDIDATES = [
  "src/pages/overview/OverviewHero.tsx",
  "src/pages/overview/sections.tsx",
  "src/pages/overview/derive.ts",
  "src/pages/overview/FaqAbout.tsx",
  "src/ui/ProblemCard.tsx",
  "src/ui/KpiStrip.tsx",
  "src/ui/PageHero.tsx",
  "src/ui/Hero.tsx",
  "src/ui/PhotoBanner.tsx",
  "src/ui/HowWeKnow.tsx",
  "src/ui/StatsBand.tsx",
  "src/ui/Timeline.tsx",
  "src/ui/StepFlow.tsx",
  "src/ui/FeatureGrid.tsx",
  "src/ui/StatCard.tsx",
  "src/ui/SectionCard.tsx",
];
const DELETE_SET = new Set(CANDIDATES);

const norm = (p) => p.split(sep).join("/");
const rel = (abs) => norm(relative(WEB, abs));

function walk(dir, out = []) {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    const st = statSync(full);
    if (st.isDirectory()) {
      if (name === "node_modules" || name.endsWith("-snapshots")) continue;
      walk(full, out);
    } else if (/\.(ts|tsx|mts|js|jsx|mjs)$/.test(name)) out.push(full);
  }
  return out;
}

const files = [...walk(join(WEB, "src")), ...walk(join(WEB, "e2e"))];
const fileSet = new Set(files.map(rel));

function resolveSpec(fromAbs, spec) {
  if (!spec.startsWith(".")) return null;
  const base = rel(resolve(dirname(fromAbs), spec));
  const tries = [base, ...[".ts", ".tsx", ".js", ".mjs"].map((e) => base + e),
    ...["/index.ts", "/index.tsx"].map((e) => base + e)];
  return tries.find((t) => fileSet.has(t)) ?? null;
}

const stripComments = (s) => s.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");

// Matches: import ... from "x", export ... from "x", import("x"), side-effect import "x".
const RE_FROM = /\b(import|export)\s+(type\s+)?([^;'"]*?)\s+from\s*["']([^"']+)["']/g;
const RE_DYN = /\bimport\s*\(\s*["']([^"']+)["']\s*\)/g;
const RE_SIDE = /\bimport\s*["']([^"']+)["']/g;

function namedList(clause) {
  const m = clause.match(/\{([\s\S]*)\}/);
  if (!m) return [];
  return m[1].split(",").map((x) => x.trim().replace(/^type\s+/, "").split(/\s+as\s+/)[0].trim()).filter(Boolean);
}

function parse(abs) {
  const src = stripComments(readFileSync(abs, "utf8"));
  const edges = [];
  for (const m of src.matchAll(RE_FROM)) {
    const clause = m[3].trim();
    const target = resolveSpec(abs, m[4]);
    if (!target) continue;
    const star = /^\*/.test(clause) && m[1] === "export";
    const ns = /\*\s+as\s+/.test(clause);
    edges.push({ kind: m[1], target, names: namedList(clause), star, ns, defaultImport: m[1] === "import" && /^[A-Za-z_$]/.test(clause) });
  }
  for (const m of src.matchAll(RE_DYN)) {
    const target = resolveSpec(abs, m[1]);
    if (target) edges.push({ kind: "dynamic", target, names: [], star: false, ns: true, defaultImport: false });
  }
  for (const m of src.matchAll(RE_SIDE)) {
    const target = resolveSpec(abs, m[1]);
    if (target) edges.push({ kind: "side-effect", target, names: [], star: false, ns: true, defaultImport: false });
  }
  return edges;
}

const edgesByFile = new Map(files.map((f) => [rel(f), parse(f)]));

// Barrel: exported name -> source file.
const barrelMap = new Map();
const barrelStars = [];
for (const e of edgesByFile.get(BARREL) ?? []) {
  if (e.kind !== "export") continue;
  if (e.star) barrelStars.push(e.target);
  for (const n of e.names) barrelMap.set(n, e.target);
}

const importers = new Map(CANDIDATES.map((c) => [c, new Map()]));
const barrelReexports = new Map(CANDIDATES.map((c) => [c, false]));
const add = (cand, importer, how) => {
  const m = importers.get(cand);
  if (!m.has(importer)) m.set(importer, new Set());
  m.get(importer).add(how);
};

for (const [from, edges] of edgesByFile) {
  for (const e of edges) {
    if (from === BARREL) {
      if (e.kind === "export" && importers.has(e.target)) barrelReexports.set(e.target, true);
      continue;
    }
    if (importers.has(e.target)) add(e.target, from, e.kind);
    if (e.target === BARREL) {
      // Named imports through the barrel resolve to the exporting file.
      const hit = new Set(e.names.map((n) => barrelMap.get(n)).filter(Boolean));
      if (e.ns || e.defaultImport) for (const t of barrelMap.values()) hit.add(t);
      for (const t of hit) if (importers.has(t)) add(t, from, "barrel");
    }
  }
}

const results = CANDIDATES.map((c) => {
  const list = [...importers.get(c)].map(([file, how]) => ({ file, via: [...how].sort(), inDeleteSet: DELETE_SET.has(file) }));
  list.sort((a, b) => a.file.localeCompare(b.file));
  const blockers = list.filter((i) => !i.inDeleteSet).map((i) => i.file);
  return {
    candidate: c,
    exists: fileSet.has(c),
    barrelReexport: barrelReexports.get(c),
    importers: list,
    verdict: !fileSet.has(c) ? "already deleted" : blockers.length ? `blocked by ${blockers.join(", ")}` : "deletable",
  };
});

const report = { generatedFrom: ["web/src", "web/e2e"], deleteSet: CANDIDATES, results };

const jsonArg = process.argv.indexOf("--json");
const jsonPath = jsonArg > 0 ? resolve(process.argv[jsonArg + 1]) : join(WEB, "usage-check-report.json");
mkdirSync(dirname(jsonPath), { recursive: true });
writeFileSync(jsonPath, JSON.stringify(report, null, 2) + "\n", "utf8");

const w = Math.max(...results.map((r) => r.candidate.length));
for (const r of results) console.log(`${r.candidate.padEnd(w)}  ${r.verdict}`);
console.log("");
for (const r of results) {
  console.log(`${r.candidate}${r.barrelReexport ? "  (re-exported by ui/index.ts)" : ""}`);
  if (!r.importers.length) console.log("  (no importers)");
  for (const i of r.importers) console.log(`  ${i.inDeleteSet ? "[del]" : "     "} ${i.file}  (${i.via.join("+")})`);
}
console.log(`\nJSON report: ${rel(jsonPath)}`);
