"""Phase 5 data fetch: New York only, gated at 5 GB total (owner decision 2026-12-21).

Uses the project's raw guard and cache (no overwrite, .part files, sha256 up to 1 GB). Sizes are read from the
provider (HTTP Content-Length) BEFORE any download; the run stops if the sum exceeds the gate or a size is unknown.
Raw files go to data/raw/<source>/ (gitignored). Checksums are written to outputs/raw_checksums.json with the
same function the Data_Inventory uses.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from trialshift.ingest.cache import checksum_info  # noqa: E402
from trialshift.ingest.raw_guard import RawWriteConflictError, reserve_raw  # noqa: E402

GATE_BYTES = 5_000_000_000
UA = {"User-Agent": "Mozilla/5.0 (TrialShift data fetch)"}
NASS = "https://www.nass.usda.gov/sites/default/files/Research_and_Science"
CTY = {  # 15 NY study counties (data/processed/study_counties.parquet); SSURGO area NY664 holds Niagara (36063)
    "36011": "NY011", "36051": "NY051", "36069": "NY069", "36073": "NY073", "36117": "NY117",
    "36037": "NY037", "36063": "NY664", "36067": "NY067", "36099": "NY099", "36055": "NY055",
    "36065": "NY065", "36101": "NY101", "36121": "NY121", "36045": "NY045", "36053": "NY053"}
CDL_YEARS = (2022, 2023)


def plan() -> list[dict]:
    items = []
    for y in CDL_YEARS:
        r = requests.get("https://nassgeodata.gmu.edu/axis2/services/CDLService/GetCDLFile",
                         params={"year": y, "fips": 36}, timeout=60)
        url = re.search(r"<returnURL>(.*?)</returnURL>", r.text).group(1)
        items.append({"source": "nass_cdl", "url": url, "dest": f"nass_cdl/CDL_{y}_36.tif"})
    items.append({"source": "nass_csb",
                  "url": f"{NASS}/Crop-Sequence-Boundaries/datasets/NationalCSB_2016-2023_rev23.zip",
                  "dest": "nass_csb/NationalCSB_2016-2023_rev23.zip"})
    q = "SELECT areasymbol, saverest FROM sacatalog WHERE areasymbol IN (%s)" % ",".join(
        "'%s'" % c for c in CTY.values())
    rows = requests.post("https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest",
                         json={"query": q, "format": "JSON"}, timeout=60).json()["Table"]
    from datetime import datetime
    for area, d in sorted(rows):
        dt = datetime.strptime(d.split()[0], "%m/%d/%Y").strftime("%Y-%m-%d")
        name = f"wss_SSA_{area}_[{dt}].zip"
        items.append({"source": "ssurgo", "dest": f"ssurgo/{name}",
                      "url": f"https://websoilsurvey.sc.egov.usda.gov/DSD/Download/Cache/SSA/{name}"})
    items.append({"source": "census_places", "dest": "census/2026_gaz_place_36.txt", "size_ok_unknown": True,
                  "url": "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_gaz_place_36.txt"})
    for it in items:
        if it.get("size_ok_unknown"):
            it["size"] = 0
            continue
        r = requests.get(it["url"], headers=UA, stream=True, timeout=60)
        it["size"] = int(r.headers.get("Content-Length", -1))
        r.close()
    return items


def fetch(url: str, dest: Path, size: int, tries: int = 12) -> dict:
    """Raw-guarded download with resume. Never overwrites ``dest``; writes ``<dest>.part`` and renames on success.

    The provider closes long connections early (CropScape cut a 376 MB file at 310 MB), so a broken stream is
    resumed with an HTTP Range request. The final size must equal the provider's Content-Length (``size``) when known.
    """
    if dest.exists():
        raise RawWriteConflictError(dest)
    reserve_raw(dest)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(tries):
        have = part.stat().st_size if part.exists() else 0
        if size and have == size:
            break
        try:
            hdr = dict(UA)
            if have:
                hdr["Range"] = f"bytes={have}-"
            with requests.get(url, headers=hdr, stream=True, timeout=60) as r:
                if have and r.status_code != 206:
                    raise RuntimeError(f"server ignored Range ({r.status_code})")
                r.raise_for_status()
                with open(part, "ab") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            if not size:
                break
        except Exception as exc:  # noqa: BLE001 (resume on any network error)
            print(f"  retry {attempt + 1} for {dest.name}: {type(exc).__name__}", flush=True)
    got = part.stat().st_size
    if size and got != size:
        raise IOError(f"{dest.name}: got {got} of {size} bytes")
    if dest.exists():
        raise RawWriteConflictError(dest)
    part.replace(dest)
    return {"path": str(dest), **checksum_info(dest)}


def main() -> None:
    items = plan()
    unknown = [i["dest"] for i in items if i["size"] < 0]
    total = sum(max(i["size"], 0) for i in items)
    print(f"planned total {total} bytes ({total/1e9:.3f} GB); gate {GATE_BYTES}")
    if unknown or total > GATE_BYTES:
        print("STOP: gate not satisfied", unknown)
        raise SystemExit(2)
    raw = ROOT / "data" / "raw"
    done = []
    for it in items:
        info = fetch(it["url"], raw / it["dest"], it["size"])
        done.append({"dest": it["dest"], "url": it["url"], "provider_bytes": it["size"], **info})
        print(it["dest"], info["size_bytes"], info["sha256"][:12], flush=True)
    from build_data_inventory import raw_checksums, CHECKSUM_FILE
    files = raw_checksums()
    CHECKSUM_FILE.write_text(json.dumps({"files": files, "schema_version": 1}, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    out = ROOT / "outputs" / "phase5_fetch_log.json"
    out.write_text(json.dumps({"date": "2026-12-21", "gate_bytes": GATE_BYTES, "planned_bytes": total,
                               "files": done}, indent=1) + "\n", encoding="utf-8")
    print("downloaded bytes", sum(d["size_bytes"] for d in done))


if __name__ == "__main__":
    main()
