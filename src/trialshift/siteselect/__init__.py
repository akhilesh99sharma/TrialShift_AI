"""Phase 5 site selection (task 21; Requirements 40 to 46).

Evidence levels (Requirement 44): ``county``, ``agricultural zone``, ``potential field`` and
``confirmed trial site``. Nothing in this package promotes an estimated field boundary or a known
station to a confirmed host. CSB fields are estimates; they establish neither ownership, permission
nor availability. Climate comes from Daymet (about 1 km) and LOCA2 (about 6 km) grids, so a fine
field boundary never makes a climate value field-specific.
"""
EVIDENCE_LEVELS = {
    "county": "existing aggregate analysis",
    "agricultural zone": "consistent crop, weather and soil evidence across enough usable land",
    "potential field": "partner-provided location or estimated field boundary, identified as such",
    "confirmed trial site": "host consent, field inspection, agronomic fit and operational sign-off",
}
NO_EVIDENCE_MESSAGE = "County analysis only. Local conditions have not been evaluated."
