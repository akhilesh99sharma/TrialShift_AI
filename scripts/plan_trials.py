"""Offline private trial-planning CLI (task 21.5, Requirements 47 and 48).

Inputs and outputs live under TRIALSHIFT_PRIVATE_DIR (default %USERPROFILE%\\TrialShift_private), never in the
repository. Nothing is sent over the network. Commands:

  init                      copy the CSV template and the FICTIONAL example into <private>/templates
  demo                      run the FICTIONAL example end to end (inputs and outputs under <private>)
  plan --input NAME ...     plan from <private>/NAME/sites.csv
  decide --input NAME --site ID --decision accept|reject --reason TEXT   record a decision with its reason
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trialshift.siteselect import private_tool as pt  # noqa: E402


def _request(a: argparse.Namespace) -> pt.PlanRequest:
    return pt.PlanRequest(
        season=a.season, target=a.target, budget=a.budget, planning_date=a.planning_date,
        water_treatment=a.water, maturity_zones=[m for m in (a.maturity or "").split(",") if m],
        planting_window=tuple(int(x) for x in a.window.split("-")), min_area_ha=a.min_area,
        lock=[s for s in (a.lock or "").split(",") if s], lock_returning=a.lock_returning,
        revoke=[s for s in (a.revoke or "").split(",") if s], backup_for=a.backup_for, reason=a.reason or "")


def _run(a: argparse.Namespace, folder_name: str) -> int:
    priv = pt.private_dir()
    folder = pt.resolve_input(folder_name, priv)
    res = pt.run_plan(pt.load_inputs(folder, a.season), _request(a))
    paths = pt.write_outputs(res, priv, a.name or folder_name)
    print(f"[{res.status}] {res.message}")
    if res.status == pt.OK:
        print("Proposed:", ", ".join(res.plans["Proposed plan"]["sites"]))
        if res.plans.get("Backup"):
            print("Backup if", res.plans["Backup"]["if_unavailable"], "is lost:", ", ".join(res.plans["Backup"]["sites"]))
    print("Brief:", paths["brief"].name, "| CSV:", paths["csv"].name, "| outputs are in the private directory")
    return 0 if res.status == pt.OK else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--season", type=int, required=True)
        p.add_argument("--target", choices=["current", "heat", "future"], default="current",
                       help="current market, heat near flowering, or a future scenario")
        p.add_argument("--budget", type=float, default=None, help="hypothetical cost units; omit = no-budget message")
        p.add_argument("--planning-date", dest="planning_date", required=True, help="ISO date; later information is not read")
        p.add_argument("--water", choices=["rainfed", "irrigated"], default="rainfed")
        p.add_argument("--maturity", default="", help="comma list of maturity ranges, e.g. 100-105")
        p.add_argument("--window", default="110-150", help="planting window as first-last day of year")
        p.add_argument("--min-area", dest="min_area", type=float, default=2.0)
        p.add_argument("--lock", default="", help="comma list of site IDs to lock")
        p.add_argument("--lock-returning", dest="lock_returning", action="store_true")
        p.add_argument("--revoke", default="", help="comma list of site IDs whose access was revoked")
        p.add_argument("--backup-for", dest="backup_for", default=None)
        p.add_argument("--reason", default="")
        p.add_argument("--name", default=None, help="output folder name")

    pp = sub.add_parser("plan")
    pp.add_argument("--input", required=True, help="folder name inside the private directory")
    common(pp)
    pd_ = sub.add_parser("demo")
    pd_.add_argument("--season", type=int, default=2027)
    pd_.add_argument("--target", choices=["current", "heat", "future"], default="current")
    pd_.add_argument("--budget", type=float, default=14.0)
    pd_.add_argument("--planning-date", dest="planning_date", default="2026-12-31")
    pd_.add_argument("--water", default="rainfed")
    pd_.add_argument("--maturity", default="100-105")
    pd_.add_argument("--window", default="110-150")
    pd_.add_argument("--min-area", dest="min_area", type=float, default=2.0)
    pd_.add_argument("--lock", default="")
    pd_.add_argument("--lock-returning", dest="lock_returning", action="store_true")
    pd_.add_argument("--revoke", default="")
    pd_.add_argument("--backup-for", dest="backup_for", default=None)
    pd_.add_argument("--reason", default="demo on the FICTIONAL example")
    pd_.add_argument("--name", default="fictional_demo")
    dd = sub.add_parser("decide")
    dd.add_argument("--input", required=True)
    common(dd)
    dd.add_argument("--site", required=True)
    dd.add_argument("--decision", choices=["accept", "reject"], required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "init":
            made = pt.init_private(pt.private_dir())
            print(f"Copied {len(made)} template file(s) into the private directory (templates/).")
            return 0
        if a.cmd == "demo":
            priv = pt.private_dir()
            dest = priv / "fictional_example"
            pt._safe_write(dest / ".keep", "", priv)
            for f in (pt.TEMPLATE_DIR / "fictional_example").glob("*.csv"):
                shutil.copyfile(f, dest / f.name)
            return _run(a, "fictional_example")
        if a.cmd == "decide":
            priv = pt.private_dir()
            res = pt.run_plan(pt.load_inputs(pt.resolve_input(a.input, priv), a.season), _request(a))
            pt.record_decision(priv, res, a.site, a.decision, a.reason)
            print("Decision recorded in the private decision log.")
            return 0
        return _run(a, a.input)
    except (pt.ValidationError, pt.PrivacyError) as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
