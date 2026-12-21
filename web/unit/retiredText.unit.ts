// Source checks for task 5.9: retired wording and the removed budgetCompare figure must not return to web/src.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { expect, test } from "@playwright/test";

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? sources(p) : /\.(ts|tsx|css|html)$/.test(n) ? [p] : [];
  });
}
const files = sources(join(process.cwd(), "src"));
const offenders = (needle: string) => files.filter((f) => readFileSync(f, "utf8").includes(needle));

test("web/src source files are found", () => {
  expect(files.length).toBeGreaterThan(20);
});

for (const needle of ["Every site counts the same", "50.3%", "budgetCompare"]) {
  test(`web/src does not contain "${needle}"`, () => {
    expect(offenders(needle)).toEqual([]);
  });
}
