"""CLI-level smoke: ``scripts/run_*.py --smoke`` exits 0 and writes DEMO outputs (task 12.3)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
pytestmark = [pytest.mark.smoke, pytest.mark.integration]


@pytest.mark.parametrize("script", ["run_climate_gap.py", "run_allocation.py"])
def test_cli_smoke_exits_zero_with_demo_manifests(script, tmp_path):
    out = tmp_path / "out"
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--smoke", "--out-dir", str(out)],
                          cwd=ROOT, capture_output=True, text=True, timeout=900)
    assert proc.returncode == 0, proc.stderr[-2000:]
    manifests = list(out.rglob("*.manifest.json"))
    assert manifests, "no manifests written"
    for m in manifests:
        assert m.name.startswith("DEMO_")
        assert json.loads(m.read_text(encoding="utf-8"))["evidence_type"] == "ILLUSTRATIVE"
