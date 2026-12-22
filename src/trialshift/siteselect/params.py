"""Phase 5 parameters from ``configs/revision.yaml`` (section ``phase5``)."""
from __future__ import annotations
from pathlib import Path
from typing import Any
import yaml
CONFIG = Path(__file__).resolve().parents[3] / "configs" / "revision.yaml"
def phase5_param(*keys: str) -> Any:
    node = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["phase5"]
    for k in keys:
        node = node[k]
    return node
