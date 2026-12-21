import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";
// Unit and property tests for pure TypeScript modules. No browser and no web server are started.
// Run with `npm run test:unit`. Browser specs stay in ./e2e under playwright.config.ts.
export default defineConfig({
  testDir: "./unit",
  testMatch: /.*\.unit\.ts$/,
  timeout: 30_000,
  fullyParallel: true,
  retries: 0,
  reporter: [["list"]],
  outputDir: join(tmpdir(), "trialshift-unit-results"),
});
