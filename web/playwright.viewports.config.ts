import { defineConfig } from "@playwright/test";
import base from "./playwright.config";
// Task 15.2 (Req 24): the focused viewport, axe, contrast and 200 percent text specs at five widths.
// Kept out of the default `npm run check` run so no spec runs five times there. Run: `npm run test:viewports`.
const sizes = [
  { name: "w375", width: 375, height: 812 },
  { name: "w390", width: 390, height: 850 },
  { name: "w768", width: 768, height: 1024 },
  { name: "w1280", width: 1280, height: 800 },
  { name: "w1440", width: 1440, height: 900 },
];
export default defineConfig({
  ...base,
  testIgnore: [],
  testMatch: ["**/viewports.spec.ts", "**/contrast.spec.ts", "**/text200.spec.ts"],
  projects: sizes.map((s) => ({ name: s.name, use: { viewport: { width: s.width, height: s.height } } })),
});
