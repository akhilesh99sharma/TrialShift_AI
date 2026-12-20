"""Figure export: vector (SVG/PDF) plus PNG at >= 300 dpi (Requirements 15.6, 15.7)."""
from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any, Dict, Union

import matplotlib

matplotlib.use("Agg")

MIN_PUBLICATION_DPI = 300
VECTOR_FORMATS = ("svg", "pdf")


class FigureError(ValueError):
    pass


class FigureWriter:
    def __init__(self, vector_format: str = "svg", dpi: int = MIN_PUBLICATION_DPI):
        if vector_format not in VECTOR_FORMATS:
            raise FigureError(f"vector_format must be one of {VECTOR_FORMATS}")
        self.vector_format = vector_format
        self.dpi = int(dpi)

    def write(self, fig: Any, path_stub: Union[str, Path], publication: bool = True) -> Dict[str, Path]:
        """Write ``<stub>.<vector>`` and ``<stub>.png``; return both paths.

        Publication figures require dpi >= 300. Files are staged then renamed.
        """
        if publication and self.dpi < MIN_PUBLICATION_DPI:
            raise FigureError(f"publication figures need dpi >= {MIN_PUBLICATION_DPI}, got {self.dpi}")
        stub = Path(path_stub)
        stub.parent.mkdir(parents=True, exist_ok=True)
        targets = {
            self.vector_format: stub.with_name(f"{stub.name}.{self.vector_format}"),
            "png": stub.with_name(f"{stub.name}.png"),
        }
        token = uuid.uuid4().hex[:8]
        staged = {}
        try:
            for fmt, target in targets.items():
                tmp = target.with_name(f".{target.name}.{token}.tmp")
                fig.savefig(tmp, format=fmt, dpi=self.dpi, bbox_inches="tight")
                staged[fmt] = tmp
            for fmt, target in targets.items():
                os.replace(staged[fmt], target)
        finally:
            for tmp in staged.values():
                if tmp.exists():
                    tmp.unlink()
        return targets
