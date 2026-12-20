"""Build the static HTML fallback of the Showcase (task 14.5; Requirements 21.6, 21.7; Decision_Log D-024).

Reads only ``web/public/data/`` (filled by ``scripts/build_showcase_data.py``): its ``showcase_index.json``
(cleared entries), the manifests and the exported figures, tables and JSON files. Writes a self-contained
folder with ``index.html``, ``styles.css`` and a copy of the cleared files under ``data/``. The page makes no
network request: no CDN, web font, map tile or remote image. Every figure shows its Evidence_Label, run_id,
generated_at and source from its manifest. A missing item, an unreadable or invalid manifest, a status other
than "computed" and an item of the expected set that was not exported all render "Not evaluated yet". No metric
value is written in this script: every number comes from a manifest or an export file.

Usage: python scripts/build_static_fallback.py [--data DIR] [--out DIR]
Default output: outputs/static_fallback/ (git-ignored; open index.html from disk).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "web" / "public" / "data"
OUT_DIR = ROOT / "outputs" / "static_fallback"
THEME_CSS = ROOT / "web" / "src" / "theme.css"

NOT_EVALUATED = "Not evaluated yet"
EVIDENCE_LABELS = {"OBSERVED", "PROJECTED", "PREDICTED", "SIMULATED", "ILLUSTRATIVE"}
MANIFEST_FIELDS = ("run_id", "generated_at", "source", "evidence_type", "status")
MAX_TABLE_ROWS = 20

# Never rendered or copied, whatever the index says (defence in depth; the index is already filtered).
BLOCKED_DIRS = {"restricted", "smoke", "raw", "raw_data", "hidden", "hidden_labels"}
BLOCKED_NAME_PARTS = ("record_level", "observed_values", "hidden_label", "7_testing", "env_level", "demo")

# name, objective key in the index, figure paths expected under the data folder.
SECTIONS = [
    ("where", "Where to test", "objective_1_climate_gap",
     "Objective 1: where the trial network leaves climate gaps, observed and projected.",
     ["climate_gap/figures/trial_map", "climate_gap/figures/gap_map_observed",
      "climate_gap/figures/gap_map_ssp245", "climate_gap/figures/gap_map_ssp585",
      "climate_gap/figures/climate_space_explanatory"]),
    ("select", "What to select", "objective_2_prediction",
     "Objective 2: how well models predict yield on held-out data. Model skill only; no hybrid is recommended.",
     ["prediction/figures/model_comparison", "prediction/figures/calibration"]),
    ("next", "What to test next", "objective_3_allocation",
     "Objective 3: which candidate counties add the most climate coverage under a budget. Costs are hypothetical.",
     ["allocation/figures/coverage_vs_budget", "allocation/figures/retrospective_mae_spearman",
      "allocation/figures/selected_counties_map"]),
    ("methods", "Methods and evidence", "integrated",
     "How the results were produced, which evidence type each one carries, and where the data files are.",
     []),
]
BLOCKED_MSG = "item is not cleared for display"
LIMITATIONS_FILE = "prediction/limitations.json"
METHODS_FILE = "exports/methods_descriptions.json"
ASSUMPTIONS_FILE = "allocation/assumptions.json"

LANDING_LIMITATIONS = [
    "Projections are scenarios, not forecasts or observations.",
    "Coverage and candidate counties describe climate suitability only. Whether a county can host a trial "
    "is not assessed.",
    "Cost values are hypothetical planning assumptions, not measured costs.",
    "Prediction results are retrospective model skill on past seasons and are not recommendations.",
    "The public G2F trial network does not represent all maize trials.",
]


def e(text: Any) -> str:
    return html.escape("" if text is None else str(text), quote=True)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _blocked(rel: str) -> bool:
    parts = [p.lower() for p in rel.replace("\\", "/").split("/")]
    if ".." in parts or any(d in BLOCKED_DIRS for d in parts[:-1]):
        return True
    return any(f in parts[-1] for f in BLOCKED_NAME_PARTS)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class Item:
    """One cleared export: its files plus its manifest, or the reason it cannot be shown."""

    def __init__(self, data: Path, entry: Dict[str, Any]):
        self.entry = entry
        self.key = str(entry.get("path", "")).replace("\\", "/")
        self.files: List[str] = [str(f).replace("\\", "/") for f in entry.get("files", [])]
        self.manifest_rel = str(entry.get("manifest", "")).replace("\\", "/")
        self.manifest: Optional[Dict[str, Any]] = None
        self.problem: Optional[str] = None
        self.stem = self.files[0].rsplit(".", 1)[0] if self.files else ""
        if not self.files or any(_blocked(f) for f in self.files + [self.manifest_rel]):
            self.problem = BLOCKED_MSG
            return
        m = _read_json(data / self.manifest_rel) if self.manifest_rel else None
        if not isinstance(m, dict):
            self.problem = "manifest missing or unreadable"
            return
        self.manifest = m
        if m.get("evidence_type") not in EVIDENCE_LABELS:
            self.problem = "evidence label missing"
        elif m.get("status") != "computed":
            self.problem = f"manifest status is {m.get('status')!r}"
        elif any(not (data / f).is_file() for f in self.files):
            self.problem = "file missing"

    @property
    def ok(self) -> bool:
        return self.problem is None

    def file(self, suffix: str) -> Optional[str]:
        return next((f for f in self.files if f.lower().endswith(suffix)), None)


def load_items(data: Path) -> List[Item]:
    index = _read_json(data / "showcase_index.json")
    entries = index.get("entries", []) if isinstance(index, dict) else []
    items = [Item(data, x) for x in entries if isinstance(x, dict)]
    return [i for i in items if i.problem != BLOCKED_MSG]  # blocked items are dropped, not shown


# ---------------------------------------------------------------- rendering helpers

def not_evaluated(what: str, reason: Optional[str] = None) -> str:
    extra = f" <span class=\"reason\">({e(reason)})</span>" if reason else ""
    return (f"<div class=\"not-evaluated\" role=\"status\"><strong>{NOT_EVALUATED}</strong>: "
            f"{e(what)}{extra}</div>")


def badge(label: str) -> str:
    return f"<span class=\"evidence-badge\">{e(label)}</span>"


def meta_list(m: Dict[str, Any]) -> str:
    rows = [("Evidence label", m.get("evidence_type")), ("run_id", m.get("run_id")),
            ("generated_at", m.get("generated_at")), ("Source", m.get("source")),
            ("Units", m.get("units")), ("Scenario", m.get("scenario")), ("Period", m.get("period")),
            ("Split", m.get("split")), ("Sample size", m.get("sample_size")),
            ("Data version", m.get("data_version"))]
    body = "".join(f"<dt>{k}</dt><dd>{e(v)}</dd>" for k, v in rows if v not in (None, ""))
    return f"<dl class=\"meta\">{body}</dl>"


def details(title: str, text: Any) -> str:
    if not text:
        return ""
    return f"<details><summary>{e(title)}</summary><p>{e(text)}</p></details>"


def title_of(item_or_stem: Any) -> str:
    stem = item_or_stem.stem if isinstance(item_or_stem, Item) else str(item_or_stem)
    return stem.rsplit("/", 1)[-1].replace("_", " ").capitalize()


def render_figure(item: Item) -> str:
    title = title_of(item)
    if not item.ok:
        return (f"<section class=\"card\" aria-labelledby=\"{_slug(item.stem)}\"><h3 id=\"{_slug(item.stem)}\">"
                f"{e(title)}</h3>{not_evaluated(title, item.problem)}</section>")
    m = item.manifest or {}
    png, svg = item.file(".png"), item.file(".svg")
    src = png or svg
    alt_bits = [title, f"Evidence label {m.get('evidence_type')}"]
    for k in ("scenario", "period"):
        if m.get(k):
            alt_bits.append(f"{k} {m[k]}")
    alt = ". ".join(alt_bits)
    img = f"<img src=\"data/{e(src)}\" alt=\"{e(alt)}\" loading=\"lazy\">" if src else not_evaluated(title, "no image")
    links = " ".join(f"<a href=\"data/{e(f)}\">{e(f.rsplit('.', 1)[-1].upper())}</a>" for f in item.files)
    return (f"<figure class=\"card\" aria-labelledby=\"{_slug(item.stem)}\">"
            f"<h3 id=\"{_slug(item.stem)}\">{e(title)} {badge(m['evidence_type'])}</h3>{img}"
            f"<figcaption>{meta_list(m)}<p>Downloads: {links} "
            f"<a href=\"data/{e(item.manifest_rel)}\">manifest (JSON)</a></p>"
            f"{details('Assumptions', m.get('assumptions'))}"
            f"{details('Limitations', m.get('limitations'))}</figcaption></figure>")


def read_csv(path: Path) -> List[List[str]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            return list(csv.reader(fh))
    except OSError:
        return []


def fmt_cell(v: str) -> str:
    try:
        f = float(v)
    except ValueError:
        return v
    return v if f.is_integer() or abs(f) >= 1000 else f"{f:.4g}"


def render_table(item: Item, data: Path) -> str:
    title = title_of(item)
    if not item.ok:
        return f"<div class=\"card\"><h3>{e(title)}</h3>{not_evaluated(title, item.problem)}</div>"
    m = item.manifest or {}
    rows = read_csv(data / item.files[0])
    if not rows:
        return f"<div class=\"card\"><h3>{e(title)}</h3>{not_evaluated(title, 'file is empty')}</div>"
    head, body = rows[0], rows[1:]
    shown = body[:MAX_TABLE_ROWS]
    th = "".join(f"<th scope=\"col\">{e(c)}</th>" for c in head)
    tr = "".join("<tr>" + "".join(f"<td>{e(fmt_cell(c))}</td>" for c in r) + "</tr>" for r in shown)
    more = (f"<p>First {len(shown)} of {len(body)} rows. The CSV holds all rows.</p>"
            if len(body) > len(shown) else "")
    return (f"<div class=\"card\"><h3>{e(title)} {badge(m['evidence_type'])}</h3>{meta_list(m)}"
            f"<div class=\"table-wrap\" tabindex=\"0\" role=\"region\" aria-label=\"{e(title)} table\">"
            f"<table><caption>{e(title)}. Evidence label {e(m['evidence_type'])}.</caption>"
            f"<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>{more}"
            f"<p>Download: <a href=\"data/{e(item.files[0])}\">CSV</a> "
            f"<a href=\"data/{e(item.manifest_rel)}\">manifest (JSON)</a></p>"
            f"{details('Limitations', m.get('limitations'))}</div>")


def render_downloads(items: List[Item]) -> str:
    if not items:
        return ""
    rows = []
    for it in items:
        if not it.ok:
            rows.append(f"<tr><th scope=\"row\">{e(title_of(it))}</th><td colspan=\"4\">{NOT_EVALUATED}"
                        f" ({e(it.problem)})</td></tr>")
            continue
        m = it.manifest or {}
        links = " ".join(f"<a href=\"data/{e(f)}\">{e(f.rsplit('.', 1)[-1].upper())}</a>" for f in it.files)
        rows.append(f"<tr><th scope=\"row\">{e(it.key.split('/', 1)[-1])}</th><td>{e(m['evidence_type'])}</td>"
                    f"<td>{e(m['run_id'])}</td><td>{e(m['generated_at'])}</td><td>{links} "
                    f"<a href=\"data/{e(it.manifest_rel)}\">manifest</a></td></tr>")
    return ("<div class=\"table-wrap\" tabindex=\"0\" role=\"region\" aria-label=\"Data files\"><table>"
            "<caption>Data files with their evidence label, run_id and generation time</caption><thead><tr>"
            "<th scope=\"col\">File</th><th scope=\"col\">Evidence label</th><th scope=\"col\">run_id</th>"
            "<th scope=\"col\">generated_at</th><th scope=\"col\">Downloads</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table></div>")


def render_json_list(item: Optional[Item], data: Path, heading: str) -> str:
    if item is None or not item.ok:
        return f"<h3>{e(heading)}</h3>{not_evaluated(heading, item.problem if item else 'not exported')}"
    value = _read_json(data / item.files[0])
    if not isinstance(value, list):
        return f"<h3>{e(heading)}</h3>{not_evaluated(heading, 'file unreadable')}"
    lis = "".join(f"<li>{e(x)}</li>" for x in value if isinstance(x, str))
    return (f"<h3>{e(heading)} {badge(item.manifest['evidence_type'])}</h3><ul>{lis}</ul>"
            f"<p class=\"small\">Source: <a href=\"data/{e(item.files[0])}\">{e(item.files[0])}</a>, "
            f"run_id {e(item.manifest.get('run_id'))}, generated_at {e(item.manifest.get('generated_at'))}.</p>")


def render_costs(item: Optional[Item], data: Path) -> str:
    heading = "Cost assumptions (hypothetical)"
    if item is None or not item.ok:
        return f"<h3>{heading}</h3>{not_evaluated(heading, item.problem if item else 'not exported')}"
    value = _read_json(data / item.files[0])
    costs = value.get("cost_assumptions") if isinstance(value, dict) else None
    if not isinstance(costs, dict) or not costs:
        return f"<h3>{heading}</h3>{not_evaluated(heading, 'no cost assumptions in the export')}"
    rows = "".join(f"<tr><th scope=\"row\">{e(k)}</th><td>{e(v.get('value'))}</td><td>{e(v.get('label'))}</td></tr>"
                   for k, v in costs.items() if isinstance(v, dict))
    m = item.manifest or {}
    return (f"<h3>{heading} {badge(m['evidence_type'])}</h3><table><caption>Relative cost units used by the "
            f"allocation study. Every value is a hypothetical planning assumption.</caption><thead><tr>"
            f"<th scope=\"col\">Assumption</th><th scope=\"col\">Relative cost per site-year</th>"
            f"<th scope=\"col\">Label</th></tr></thead><tbody>{rows}</tbody></table>"
            f"<p class=\"small\">Source: <a href=\"data/{e(item.files[0])}\">{e(item.files[0])}</a>, "
            f"run_id {e(m.get('run_id'))}, generated_at {e(m.get('generated_at'))}.</p>")


def render_section(sec, items: List[Item], data: Path) -> str:
    sid, title, objective, blurb, expected = sec
    mine = [i for i in items if i.entry.get("objective") == objective]
    by_stem = {i.stem: i for i in items}
    parts = [f"<section id=\"{sid}\" aria-labelledby=\"h-{sid}\"><h2 id=\"h-{sid}\">{e(title)}</h2><p>{e(blurb)}</p>"]
    figs = [i for i in mine if i.file(".png") or i.file(".svg")]
    shown = set()
    figure_html = []
    for stem in expected:  # expected figures first, a placeholder when absent
        it = by_stem.get(stem)
        if it is None:
            figure_html.append(f"<section class=\"card\"><h3>{e(title_of(stem))}</h3>"
                               f"{not_evaluated(title_of(stem), 'not exported')}</section>")
        else:
            figure_html.append(render_figure(it))
            shown.add(it.key)
    figure_html += [render_figure(i) for i in figs if i.key not in shown]
    shown |= {i.key for i in figs}
    if figure_html:
        parts.append("<div class=\"grid\">" + "".join(figure_html) + "</div>")
    tables = [i for i in mine if i.file(".csv") and i.key not in shown and i.key.startswith("outputs/exports/tables/")]
    if tables:
        parts.append("<h3>Summary tables</h3>" + "".join(render_table(t, data) for t in tables))
        shown |= {t.key for t in tables}
    if objective == "objective_3_allocation":
        parts.append(render_costs(by_stem.get(ASSUMPTIONS_FILE.rsplit(".", 1)[0]), data))
    if objective == "objective_2_prediction":
        parts.append(render_json_list(by_stem.get(LIMITATIONS_FILE.rsplit(".", 1)[0]), data, "Prediction limitations"))
    if objective == "integrated":
        parts.append(render_methods(by_stem.get(METHODS_FILE.rsplit(".", 1)[0]), data))
        parts.append("<h3>All cleared data files</h3>" + render_downloads(items))
    else:
        rest = [i for i in mine if i.key not in shown and not (i.file(".png") or i.file(".svg"))]
        if rest:
            parts.append("<h3>Data files</h3>" + render_downloads(rest))
    parts.append("</section>")
    return "".join(parts)


def render_methods(item: Optional[Item], data: Path) -> str:
    if item is None or not item.ok:
        return f"<h3>Methods description</h3>{not_evaluated('Methods description', item.problem if item else 'not exported')}"
    value = _read_json(data / item.files[0])
    m = item.manifest or {}
    desc = value.get("description") if isinstance(value, dict) else None
    sources = value.get("sources") if isinstance(value, dict) else None
    out = [f"<h3>Methods description {badge(m['evidence_type'])}</h3>"]
    out.append(f"<p>{e(desc)}</p>" if desc else not_evaluated("Methods description text", "not in the export"))
    if isinstance(sources, list) and sources:
        out.append("<p>Built from: " + ", ".join(e(s) for s in sources) + ".</p>")
    out.append(meta_list(m))
    out.append(f"<p><a href=\"data/{e(item.files[0])}\">Full methods description (JSON)</a>. "
               f"Assumptions and decisions are in the repository docs.</p>")
    out.append(details("Assumptions", m.get("assumptions")))
    out.append(details("Limitations", m.get("limitations")))
    return "".join(out)


def render_page(data: Path) -> str:
    items = load_items(data)
    if not items:
        body_sections = "".join(
            f"<section id=\"{s[0]}\" aria-labelledby=\"h-{s[0]}\"><h2 id=\"h-{s[0]}\">{e(s[1])}</h2>"
            f"{not_evaluated(s[1], 'no cleared exports found')}</section>" for s in SECTIONS)
    else:
        body_sections = "".join(render_section(s, items, data) for s in SECTIONS)
    nav = "".join(f"<li><a href=\"#{s[0]}\">{e(s[1])}</a></li>" for s in SECTIONS)
    lims = "".join(f"<li>{e(x)}</li>" for x in LANDING_LIMITATIONS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'self'">
<title>TrialShift AI: static Showcase fallback</title>
<link rel="stylesheet" href="styles.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header>
<p class="eyebrow">Research project | U.S. maize case study</p>
<h1>TrialShift AI</h1>
<p>Static copy of the Showcase. Every item shows its evidence label, run_id, generation time and source from
its export manifest. Anything not computed, or not exported, reads "{NOT_EVALUATED}".</p>
<nav aria-label="Sections"><ul>{nav}</ul></nav>
</header>
<main id="main">
<section id="limitations" aria-labelledby="h-limitations" class="limits"><h2 id="h-limitations">Limitations</h2>
<ul>{lims}</ul></section>
{body_sections}
</main>
<footer><p>Research project, U.S. maize case study. Static fallback built from <code>web/public/data/</code>;
no network requests are made by this page.</p></footer>
</body>
</html>
"""


PAGE_CSS = """
/* Layout and component styles for the static fallback. Colour tokens come from web/src/theme.css above. */
body { max-width: 72rem; margin: 0 auto; padding: 1rem; }
.skip { position: absolute; left: -999px; } .skip:focus { left: 0.5rem; top: 0.5rem; background: var(--color-ivory); padding: .5rem; }
.eyebrow { color: var(--color-forest); font-weight: 600; margin: 0; }
h1, h2, h3 { color: var(--color-forest); line-height: 1.25; }
nav ul { display: flex; flex-wrap: wrap; gap: 1rem; padding: 0; list-style: none; }
.limits { border-left: 4px solid var(--risk-4); background: var(--color-ivory-deep); padding: .5rem 1rem; border-radius: var(--radius); }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(22rem, 1fr)); gap: 1rem; }
.card { margin: 0; padding: 1rem; border: 1px solid var(--color-border); border-radius: var(--radius); background: #fff; min-width: 0; }
.card img { max-width: 100%; height: auto; }
.meta { display: grid; grid-template-columns: max-content 1fr; gap: .1rem .75rem; font-size: .85rem; }
.meta dt { font-weight: 600; } .meta dd { margin: 0; overflow-wrap: anywhere; }
.table-wrap { overflow-x: auto; } table { border-collapse: collapse; font-size: .85rem; }
th, td { border: 1px solid var(--color-border); padding: .25rem .5rem; text-align: left; }
caption { text-align: left; font-weight: 600; padding: .25rem 0; }
.small, .reason { font-size: .85rem; color: var(--color-charcoal-muted); }
details { margin: .5rem 0; } summary { cursor: pointer; color: var(--color-forest); font-weight: 600; }
footer { margin-top: 2rem; border-top: 1px solid var(--color-border); color: var(--color-charcoal-muted); }
"""


def _theme_tokens() -> str:
    """Reuse web/src/theme.css when present; otherwise fall back to a minimal token set."""
    try:
        return THEME_CSS.read_text(encoding="utf-8")
    except OSError:
        return (":root{--color-ivory:#faf7ef;--color-ivory-deep:#f1ecdd;--color-forest:#1f5a3a;--color-teal:#1b7f86;"
                "--color-charcoal:#2b2f2e;--color-charcoal-muted:#4a504e;--color-border:#d9d2bd;--risk-4:#a85a2a;"
                "--radius:6px;--font-body:system-ui,sans-serif}body{background:var(--color-ivory);"
                "color:var(--color-charcoal);font-family:var(--font-body)}")


def copy_cleared(data: Path, out: Path, items: List[Item]) -> int:
    n = 0
    dest_root = out / "data"
    if dest_root.exists():
        shutil.rmtree(dest_root)
    for it in items:
        if not it.ok:
            continue
        for rel in it.files + [it.manifest_rel]:
            dst = dest_root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(data / rel, dst)
            n += 1
    return n


def build(data: Path, out: Path) -> int:
    if not (data / "showcase_index.json").is_file():
        print(f"warning: {data.as_posix()}/showcase_index.json not found; every section will read "
              f"'{NOT_EVALUATED}'. Run scripts/build_showcase_data.py first.", file=sys.stderr)
    items = load_items(data)
    out.mkdir(parents=True, exist_ok=True)
    n = copy_cleared(data, out, items)
    (out / "index.html").write_text(render_page(data), encoding="utf-8")
    (out / "styles.css").write_text(_theme_tokens() + "\n" + PAGE_CSS, encoding="utf-8")
    not_ok = sum(1 for i in items if not i.ok)
    print(f"wrote {(out / 'index.html').as_posix()}: {len(items)} cleared entries, {n} files copied, "
          f"{not_ok} shown as '{NOT_EVALUATED}'")
    return 0


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=DATA_DIR)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    args = ap.parse_args(argv)
    return build(args.data.resolve(), args.out.resolve())


if __name__ == "__main__":
    sys.exit(main())
