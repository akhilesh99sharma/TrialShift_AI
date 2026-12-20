"""Ingest layer: guards (cache, raw_guard, hidden_labels, validate) and source adapters."""
from __future__ import annotations

from .g2f import G2FAdapter
from .nass import NASSAdapter
from .projection import ProjectionAdapter
from .soil import SoilAdapter
from .weather import WeatherAdapter

# Fetch order matters only for readability: soil and weather read G2F files only if present.
ADAPTERS = {
    "g2f": G2FAdapter,
    "soil": SoilAdapter,
    "weather": WeatherAdapter,
    "projection": ProjectionAdapter,
    "nass": NASSAdapter,
}

__all__ = ["ADAPTERS", "G2FAdapter", "SoilAdapter", "WeatherAdapter", "ProjectionAdapter",
           "NASSAdapter"]
