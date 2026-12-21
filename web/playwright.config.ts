import { cpus } from "node:os";
import { defineConfig } from "@playwright/test";

// Browser checks run against the production build served by `vite preview` (Req 18.9).
// The installed Microsoft Edge is used so no browser download is needed.
// Build first: `npm run check` does build and tests together.
const PORT = Number(process.env.SHOWCASE_PORT ?? 4173);
// Tests only read the static preview server and each test has its own browser context, so they run in parallel
// (Req 26.9). The worker count is about half of the CPU cores, capped at 6 because every worker runs a WebGL map.
// Override with SHOWCASE_WORKERS. Specs that must not overlap (visual baselines) call test.describe.configure serial.
const WORKERS = Number(process.env.SHOWCASE_WORKERS ?? Math.min(6, Math.max(2, Math.floor(cpus().length / 2))));

export default defineConfig({
  testDir: "./e2e",
  // Viewport, contrast and 200 percent text specs run five widths: `npm run test:viewports` (playwright.viewports.config.ts).
  testIgnore: ["**/viewports.spec.ts", "**/contrast.spec.ts", "**/text200.spec.ts"],
  timeout: 60_000,
  expect: {
    timeout: 10_000,
    // Visual regression (e2e/visual.spec.ts): a screenshot fails when more than 1 percent of its pixels differ.
    toHaveScreenshot: { maxDiffPixelRatio: 0.01, animations: "disabled", caret: "hide", scale: "css" },
  },
  fullyParallel: true,
  workers: WORKERS,
  retries: 0,
  reporter: [["list"]],
  outputDir: "test-results",
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    // CI sets SHOWCASE_BROWSER=chromium (Playwright Chromium on Linux). The Windows default stays Edge.
    channel: process.env.SHOWCASE_BROWSER ?? "msedge",
    headless: true,
    trace: "off",
    screenshot: "off",
    video: "off",
  },
  projects: [
    { name: "desktop-1280", use: { viewport: { width: 1280, height: 720 } } },
    { name: "mobile-375", use: { viewport: { width: 375, height: 812 } } },
  ],
  webServer: {
    command: `npm run preview -- --host 127.0.0.1 --port ${PORT} --strictPort`,
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
