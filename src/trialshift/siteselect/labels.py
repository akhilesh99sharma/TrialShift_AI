"""Task 21.3: zone labels from Census places (Requirements 43.4 to 43.6).

A label is an orientation aid only. The reference used is documented on every label:

* distance: from the zone's representative point (a point inside the zone, from
  ``shapely.representative_point``) to the nearest Census place BOUNDARY
  (``cb_2021_36_place_500k``, 1:500,000, generalised), measured in EPSG:5070;
* direction: from the place's representative point (the Census ``INTPTLAT``/``INTPTLON`` point when
  supplied, else the boundary polygon's representative point) to the zone's representative point,
  as an 8-point compass bearing.

The output carries the place name, compass direction and a rounded distance. It never carries the place's
coordinates, so no pin is placed at a town centre. When the nearest boundary is farther than
``max_label_km`` the zone has no town name: "no useful nearby place".
"""
from __future__ import annotations

import math
from typing import Any, Dict, Optional

CRS = "EPSG:5070"
NO_PLACE = "no useful nearby place"
REFERENCE_TEXT = {
    "boundary": "distance to the nearest Census place boundary (cb_2021_36_place_500k, 1:500,000); "
                "direction from the place's representative point",
    "point": "distance and direction from the Census Gazetteer representative point (INTPTLAT, INTPTLONG); "
             "not a town centre or population centre",
}
FULL_TURN_DEG = 360.0
HALF_KM_BELOW_KM = 5
_COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def compass(dx: float, dy: float) -> str:
    """8-point compass direction of the vector (dx east, dy north)."""
    ang = (math.degrees(math.atan2(dx, dy)) + FULL_TURN_DEG) % FULL_TURN_DEG
    return _COMPASS[int((ang + 22.5) // 45) % 8]


def _round_km(km: float) -> float:
    return round(km) if km >= HALF_KM_BELOW_KM else round(km * 2) / 2  # approximate: whole km, or half km below 5 km


def label_zone(zone_geom, places, *, reference: Optional[str] = None, max_km: Optional[float] = None,
               name_col: str = "NAME", point_col: Optional[str] = "ref_point") -> Dict[str, Any]:
    """Label one zone (geometry in EPSG:5070) with its nearest useful Census place.

    ``places`` is a GeoDataFrame in EPSG:5070 with ``name_col`` and polygon geometry, optionally a
    ``point_col`` column of representative points. Returns name, direction, approximate distance, the
    reference used and the label text. Never returns place coordinates.
    """
    from trialshift.siteselect.params import phase5_param
    reference = reference or phase5_param("labels", "reference")
    max_km = float(max_km if max_km is not None else phase5_param("labels", "max_label_km"))
    if reference not in REFERENCE_TEXT:
        raise ValueError(f"reference must be one of {sorted(REFERENCE_TEXT)}")
    zp = zone_geom.representative_point()
    out: Dict[str, Any] = {"reference": reference, "reference_text": REFERENCE_TEXT[reference],
                           "max_label_km": max_km}
    if places is None or len(places) == 0:
        return {**out, "place": None, "direction": None, "distance_km": None, "label": NO_PLACE}
    pts = places[point_col] if point_col and point_col in places.columns else places.geometry.representative_point()
    if reference == "boundary":
        d = places.geometry.distance(zp)
    else:
        d = pts.distance(zp)
    i = d.idxmin()
    km = float(d.loc[i]) / 1000.0
    if km > max_km:
        return {**out, "place": None, "direction": None, "distance_km": None, "label": NO_PLACE}
    name = str(places.loc[i, name_col])
    inside = reference == "boundary" and km == 0.0
    p = pts.loc[i]
    direction = compass(zp.x - p.x, zp.y - p.y)
    if inside:
        text = f"within the {name} place boundary"
    else:
        text = f"about {_round_km(km):g} km {direction} of {name}"
    return {**out, "place": name, "direction": direction, "distance_km": _round_km(km), "label": text}
