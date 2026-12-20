import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import {
  DEFAULT_RAMP,
  MIN_DELTA_E,
  MIN_OUTLINE_CONTRAST,
  MIN_RAMP_CONTRAST,
  NODATA_FILL,
  NODATA_STROKE,
  NO_VALUE,
  STEP_RAMP_COLOURS,
  contrast,
  deltaE2000,
  lab,
} from "../src/ui/map/colours";

// Req 27.1, 27.2: the no-data white, the ramp start (also the zero colour) and the "no published value" tan stay apart.
// Pure checks on the colour constants; no browser page is used.
const ZERO = DEFAULT_RAMP[0];

test.describe("map colour separation", () => {
  test("CIEDE2000 helper is symmetric, zero for equal colours and large for black vs white", () => {
    expect(deltaE2000("#336699", "#336699")).toBeCloseTo(0, 6);
    expect(deltaE2000("#336699", "#cc9966")).toBeCloseTo(deltaE2000("#cc9966", "#336699"), 6);
    expect(deltaE2000("#000000", "#ffffff")).toBeGreaterThan(90);
  });
  test("no-data fill is near white and its outline reaches 3:1", () => {
    expect(lab(NODATA_FILL)[0]).toBeGreaterThanOrEqual(97);
    expect(contrast(NODATA_STROKE, NODATA_FILL)).toBeGreaterThanOrEqual(MIN_OUTLINE_CONTRAST);
  });
  test("ramp start and zero colour differ from the no-data fill", () => {
    expect(deltaE2000(ZERO, NODATA_FILL)).toBeGreaterThanOrEqual(MIN_DELTA_E);
    expect(contrast(ZERO, NODATA_FILL)).toBeGreaterThanOrEqual(MIN_RAMP_CONTRAST);
  });
  test("no published value differs from the no-data fill and from zero", () => {
    expect(deltaE2000(NO_VALUE, NODATA_FILL)).toBeGreaterThanOrEqual(MIN_DELTA_E);
    expect(deltaE2000(NO_VALUE, ZERO)).toBeGreaterThanOrEqual(MIN_DELTA_E);
  });
  test("the Planner step ramp stays at least 15 from the no-data white and the no-value tan", () => {
    for (const c of STEP_RAMP_COLOURS) {
      expect(deltaE2000(c, NODATA_FILL)).toBeGreaterThanOrEqual(MIN_DELTA_E);
      expect(deltaE2000(c, NO_VALUE)).toBeGreaterThanOrEqual(MIN_DELTA_E);
    }
  });
  test("the ramp stays sequential (lightness falls at every step)", () => {
    const L = DEFAULT_RAMP.map((c) => lab(c)[0]);
    for (let i = 1; i < L.length; i++) expect(L[i]).toBeLessThan(L[i - 1]);
  });
  test("index.css mirrors the tokens and no grey-county token remains in the source", () => {
    const css = readFileSync("src/index.css", "utf8");
    expect(css).toContain(`--map-nodata-fill: ${NODATA_FILL}`);
    expect(css).toContain(`--map-nodata-stroke: ${NODATA_STROKE}`);
    expect(css).not.toMatch(/grey-county|e3e6e4/i);
    expect(readFileSync("src/ui/MapPanel.tsx", "utf8")).not.toMatch(/GREY_COUNTY|grey-county|e3e6e4/i);
  });
});
