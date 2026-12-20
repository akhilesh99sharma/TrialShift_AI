"""Soil adapter: the G2F-provided soil files (trial sites only; column names unverified).

Soil exists only for trial sites, so it cannot describe untested regions. The adapter
downloads the listed files from the G2F base URL, adds ``source_file`` and writes one
Parquet table. gSSURGO is a fallback that needs its own decision gate and is not fetched.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

import pandas as pd

from .sources import (SourceAdapter, SourceResult, STATUS_OK, SourceAccessError, fetch_to_raw,
                      hidden_filtered, ingest_settings, raw_file_info, read_csv_robust,
                      source_entry, write_parquet)


class SoilAdapter(SourceAdapter):
    name = "soil"
    config_key = "soil"
    description = "G2F soil sample tables for trial sites (training 2015-2023 and testing 2024)"

    def outputs(self) -> Sequence[str]:
        return ("data/processed/soil.parquet",)

    def _fetch(self, cfg: Mapping[str, Any], raw_dir: Path, run_record: Any, session: Any,
               out_dir: Path) -> SourceResult:
        ing = ingest_settings(cfg, "soil")
        base = ingest_settings(cfg, ing.get("base_url_from", "g2f"))["base_url"]
        base = base if base.endswith("/") else base + "/"
        timeout = float(ingest_settings(cfg).get("request_timeout_s", 60))  # noqa: param (fallback; value lives in configs/data_sources.yaml)
        files = hidden_filtered(ing.get("files", []), cfg, run_record, "soil",
                                source_entry(cfg, "soil"))
        if not files:
            raise SourceAccessError("no soil files configured")
        result = SourceResult(source="soil", status=STATUS_OK, subset={"files": list(files)})
        frames = []
        for rel in files:
            dest = raw_dir / "g2f" / Path(*PurePosixPath(rel).parts)
            info = fetch_to_raw(base + rel, dest, session, run_record, timeout)
            result.raw_files.append(raw_file_info(info))
            df = read_csv_robust(dest)
            df.insert(0, "source_file", PurePosixPath(rel).name)
            frames.append(df)
        soil = pd.concat(frames, ignore_index=True, sort=False)
        path = write_parquet(soil, out_dir / "soil.parquet", run_record)
        result.outputs["soil"] = str(path)
        result.rows["soil"] = len(soil)
        return result
