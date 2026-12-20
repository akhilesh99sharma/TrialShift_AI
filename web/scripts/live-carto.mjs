// Opt-in live CARTO check (Req 26.8): sets LIVE_CARTO=1 and runs only e2e/live-carto.spec.ts, so the same command
// works in PowerShell, cmd and bash. Needs internet access to the two approved CARTO hosts and a built `dist/`
// (run `npm run build` first). The default `npm run check` never runs this file's tests.
import { spawnSync } from "node:child_process";
const r = spawnSync("npx", ["playwright", "test", "e2e/live-carto.spec.ts", ...process.argv.slice(2)], {
  stdio: "inherit",
  shell: true,
  env: { ...process.env, LIVE_CARTO: "1" },
});
process.exit(r.status ?? 1);
