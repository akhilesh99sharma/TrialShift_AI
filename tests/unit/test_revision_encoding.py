"""Encoding checks for the web sources (Requirement 2.10, C5)."""
from __future__ import annotations

from pathlib import Path

WEB_SRC = Path(__file__).resolve().parents[2] / "web" / "src"
MAP_PANEL = WEB_SRC / "ui" / "MapPanel.tsx"
# Typical UTF-8-read-as-cp1252 sequences: \u00c2 or \u00c3 followed by a symbol or letter,
# and the replacement character.
MOJIBAKE = ("\u00c2\u00a9", "\u00c2\u00b0", "\u00c2\u00b1", "\u00c3\u00a9", "\u00c3\u00a8",
            "\u00e2\u20ac", "\u00ef\u00bf\u00bd", "\ufffd")


def _files():
    return [p for p in WEB_SRC.rglob("*") if p.is_file() and p.suffix in (".ts", ".tsx", ".css", ".json", ".html")]


def test_web_src_is_strict_utf8():
    bad = []
    for p in _files():
        try:
            p.read_bytes().decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            bad.append(f"{p}: {exc}")
    assert not bad, bad


def test_web_src_has_no_mojibake():
    bad = []
    for p in _files():
        text = p.read_bytes().decode("utf-8", errors="replace")
        for token in MOJIBAKE:
            if token in text:
                bad.append(f"{p.relative_to(WEB_SRC)}: {token!r}")
    assert not bad, bad


def test_map_panel_keeps_copyright_sign():
    text = MAP_PANEL.read_bytes().decode("utf-8", errors="strict")
    assert "\u00a9 OpenStreetMap contributors \u00a9 CARTO" in text
    assert "\u00c2\u00a9" not in text
