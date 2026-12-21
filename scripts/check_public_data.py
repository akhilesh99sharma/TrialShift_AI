"""Public data privacy check (C4, W1.05, Requirement 3.7).

Fails on (a) a denylisted field name in a CSV header or GeoJSON/JSON key under
web/public/data/, (b) a coordinate within 1e-4 degrees of a Fictional_Fixture
site from tests/fixtures/pilot/ (once that folder has a fixture), and (c) any
Manifest with ``private: true``. Read-only: it never changes data.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PUBLIC_DIR = REPO / "web" / "public" / "data"
FIXTURE_DIR = REPO / "tests" / "fixtures" / "pilot"
DENYLIST = re.compile(
    r"partner|host|farm|grower|cooperator|contact|email|phone|owner|parcel|address|field_boundary",
    re.IGNORECASE,
)
TOLERANCE = 1e-4


def load_fixture_sites(fixture_dir: Path = FIXTURE_DIR) -> list[tuple[float, float]]:
    """Return (lat, lon) pairs from any JSON/GeoJSON/CSV file in the fixture folder."""
    sites: list[tuple[float, float]] = []
    if not fixture_dir.is_dir():
        return sites
    for p in sorted(fixture_dir.rglob("*")):
        if p.suffix.lower() in (".json", ".geojson"):
            try:
                sites.extend(_coords_in(json.loads(p.read_text(encoding="utf-8"))))
            except (ValueError, OSError):
                continue
        elif p.suffix.lower() == ".csv":
            sites.extend(_csv_coords(p))
    return sites


def _csv_coords(p: Path) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    with open(p, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            low = {k.lower(): v for k, v in row.items() if k}
            lat = low.get("lat") or low.get("latitude")
            lon = low.get("lon") or low.get("lng") or low.get("longitude")
            try:
                out.append((float(lat), float(lon)))
            except (TypeError, ValueError):
                pass
    return out


def _coords_in(node, out=None) -> list[tuple[float, float]]:
    """Collect (lat, lon) from GeoJSON coordinates or lat/lon keys in any JSON tree."""
    out = [] if out is None else out
    if isinstance(node, dict):
        low = {str(k).lower(): v for k, v in node.items()}
        lat = low.get("lat", low.get("latitude"))
        lon = low.get("lon", low.get("lng", low.get("longitude")))
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            out.append((float(lat), float(lon)))
        coords = node.get("coordinates")
        if coords is not None:
            _walk_coordinates(coords, out)
        for k, v in node.items():
            if k != "coordinates":
                _coords_in(v, out)
    elif isinstance(node, list):
        for v in node:
            _coords_in(v, out)
    return out


def _walk_coordinates(c, out) -> None:
    if (isinstance(c, list) and len(c) >= 2 and all(isinstance(x, (int, float)) for x in c[:2])):
        out.append((float(c[1]), float(c[0])))  # GeoJSON is [lon, lat]
    elif isinstance(c, list):
        for v in c:
            _walk_coordinates(v, out)


def _keys(node, out: set[str]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            out.add(str(k))
            _keys(v, out)
    elif isinstance(node, list):
        for v in node:
            _keys(v, out)


def _has_private_flag(node) -> bool:
    if isinstance(node, dict):
        if node.get("private") is True:
            return True
        return any(_has_private_flag(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_private_flag(v) for v in node)
    return False


def _near(pt: tuple[float, float], sites: list[tuple[float, float]]) -> bool:
    return any(abs(pt[0] - s[0]) <= TOLERANCE and abs(pt[1] - s[1]) <= TOLERANCE for s in sites)


def check_file(path: Path, sites: list[tuple[float, float]], root: Path) -> list[str]:
    """Return violation strings, each naming the file and the field."""
    rel = path.relative_to(root).as_posix() if root in path.parents else path.name
    found: list[str] = []
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader, [])
            rows = [dict(zip(header, r)) for r in reader] if sites else []
        for name in header:
            if DENYLIST.search(name):
                found.append(f"{rel}: denylisted field name '{name}'")
        if sites:
            for r in rows:
                low = {k.lower(): v for k, v in r.items()}
                lat = low.get("lat") or low.get("latitude")
                lon = low.get("lon") or low.get("lng") or low.get("longitude")
                try:
                    if _near((float(lat), float(lon)), sites):
                        found.append(f"{rel}: Fictional_Fixture coordinate {lat},{lon}")
                except (TypeError, ValueError):
                    pass
    elif suffix in (".json", ".geojson"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return [f"{rel}: not valid JSON"]
        keys: set[str] = set()
        _keys(data, keys)
        for k in sorted(keys):
            if DENYLIST.search(k):
                found.append(f"{rel}: denylisted field name '{k}'")
        if _has_private_flag(data):
            found.append(f"{rel}: private: true")
        if sites:
            for pt in _coords_in(data):
                if _near(pt, sites):
                    found.append(f"{rel}: Fictional_Fixture coordinate {pt[0]},{pt[1]}")
                    break
    return found


def check_public_data(public_dir: Path = PUBLIC_DIR, fixture_dir: Path = FIXTURE_DIR) -> list[str]:
    """Return all violations under public_dir (empty list means pass)."""
    public_dir = Path(public_dir)
    sites = load_fixture_sites(Path(fixture_dir))
    violations: list[str] = []
    for p in sorted(public_dir.rglob("*")):
        if p.is_file():
            violations.extend(check_file(p, sites, public_dir))
    return violations


def main() -> int:
    violations = check_public_data()
    for v in violations:
        print(f"VIOLATION {v}")
    print(f"check_public_data: {len(violations)} violation(s)")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
