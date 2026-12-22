"""Task 21.5: offline private planning tool (Requirements 47 and 48) on the FICTIONAL example."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from trialshift.siteselect import private_tool as pt

REPO = pt.REPO
EXAMPLE = pt.TEMPLATE_DIR / "fictional_example"
REQ = dict(season=2027, budget=14.0, planning_date="2026-12-31", maturity_zones=["100-105"])


@pytest.fixture()
def priv(tmp_path, monkeypatch):
    p = tmp_path / "private"
    p.mkdir()
    monkeypatch.setenv("TRIALSHIFT_PRIVATE_DIR", str(p))
    return p


@pytest.fixture()
def folder(priv):
    f = priv / "ex"
    shutil.copytree(EXAMPLE, f)
    return f


def _plan(folder, **kw):
    return pt.run_plan(pt.load_inputs(folder, 2027), pt.PlanRequest(**{**REQ, **kw}))


def _edit(folder, fn):
    df = pd.read_csv(folder / "sites.csv", dtype=str, keep_default_na=False)
    fn(df)
    df.to_csv(folder / "sites.csv", index=False)


def test_adjacent_fields_share_climate_signal(folder):
    def add(df):
        a = df[df.site_id == "FX-001"].iloc[0].copy()
        a["site_id"], a["location_ref"], a["gdd"], a["usable_area_ha"] = "ADJ-1", "latlon:1.0001,2.0001", "999", "3.0"
        df.loc[len(df)] = a
    _edit(folder, add)
    inp = pt.load_inputs(folder, 2027)
    cand, cz, *_ = pt._geometry(inp.sites, inp.targets[inp.targets.scenario == "current"], inp.existing)
    i, j = list(cand.site_id).index("FX-001"), list(cand.site_id).index("ADJ-1")
    assert (cz[i] == cz[j]).all()                                   # same cell, same climate signal
    s = inp.sites.set_index("site_id")
    assert s.loc["FX-001", "usable_area_ha"] != s.loc["ADJ-1", "usable_area_ha"]   # other attributes still differ


def test_known_station_never_confirmed_automatically(folder):
    def add(df):
        a = df[df.site_id == "FX-009"].iloc[0].copy()
        a["site_id"], a["data_source"], a["host_approval"] = "STATION-1", "known research station", ""
        a["field_inspected"] = a["ops_signoff"] = ""
        df.loc[len(df)] = a
        b = a.copy()
        b["site_id"], b["host_approval"] = "STATION-2", "yes"       # approved but not inspected or signed off
        df.loc[len(df)] = b
    _edit(folder, add)
    res = _plan(folder)
    ev = res.sites.set_index("site_id")["evidence_level"]
    assert ev["STATION-1"] == ev["STATION-2"] == "potential field"
    assert res.constraints.status.loc["STATION-1", "permission"] == "needs review"
    assert "STATION-1" not in res.plans["Proposed plan"]["sites"]    # unknown approval never enters the ranking
    assert ev["FX-001"] == "confirmed trial site"                    # all three records present


def test_locked_site_stays_locked(folder):
    res = _plan(folder, budget=4.0)
    assert res.status == "no budget" and "locked network is the plan" in res.message   # explicit, not silent
    assert res.plans["Proposed plan"]["sites"] == ["FX-001", "FX-002"]
    res2 = _plan(folder, budget=14.0, lock=["FX-008"])
    assert "FX-008" in res2.plans["Proposed plan"]["sites"] and "FX-008" in res2.trace["locked"]
    res3 = _plan(folder, budget=2.0)                                  # two locked sites cost 4 > 2
    assert res3.status == "infeasible" and "locked" in res3.message


def test_revoking_access_removes_site_and_updates_backup(folder):
    base = _plan(folder)
    victim = base.plans["Backup"]["if_unavailable"]
    assert victim in base.plans["Proposed plan"]["sites"]
    after = _plan(folder, revoke=[victim], reason="host withdrew")
    assert victim not in after.sites["site_id"].tolist()
    assert victim not in after.plans["Proposed plan"]["sites"]
    assert victim not in after.plans["Backup"]["sites"]
    assert after.plans["Backup"]["if_unavailable"] != victim
    assert after.plans["Backup"]["sites"] != base.plans["Backup"]["sites"]
    assert after.trace["revoked"] == [victim]


def test_revoking_a_locked_site_drops_the_lock(folder):
    res = _plan(folder, revoke=["FX-001"])
    assert "FX-001" not in res.trace["locked"] and "FX-001" not in res.plans["Proposed plan"]["sites"]


def test_explicit_messages_for_no_budget_missing_data_and_no_feasible_site(folder):
    nb = _plan(folder, budget=None)
    assert nb.status == "no budget" and "No budget" in nb.message
    nb0 = _plan(folder, budget=0.0)
    assert nb0.status == "no budget"
    inp = pt.load_inputs(folder, 2027)
    miss = pt.run_plan(inp, pt.PlanRequest(**{**REQ, "target": "future"}))
    assert miss.status == "missing data" and "future" in miss.message
    nomat = pt.run_plan(inp, pt.PlanRequest(season=2027, budget=14.0, planning_date="2026-12-31"))
    assert nomat.status == "missing data" and "maturity" in nomat.message

    def blank_climate(df):
        df.loc[df.site_id == "FX-001", ["gdd", "precip_mm", "heat_days"]] = ""
    _edit(folder, blank_climate)
    md = _plan(folder)
    assert md.status == "missing data" and "FX-001" in md.message

    shutil.copyfile(EXAMPLE / "sites.csv", folder / "sites.csv")
    _edit(folder, lambda df: df.__setitem__("exclusions", "all"))
    nf = _plan(folder)
    assert nf.status in ("infeasible", "no feasible site")           # locked sites excluded: infeasible, said so
    _edit(folder, lambda df: (df.__setitem__("must_keep", "no"), df.__setitem__("exclusions", "all")))
    nf2 = _plan(folder)
    assert nf2.status == "no feasible site" and "No feasible site" in nf2.message


def test_validation_gives_clear_errors(folder):
    def bad(df):
        df.loc[0, "location_ref"] = "somewhere near the farm"
        df.loc[1, "season"] = "next year"
        df.loc[2, "usable_area_ha"] = "-3"
        df.loc[3, "location_ref"] = "latlon:123.0,10.0"
    def bad_cols(df):
        bad(df)
        return df.rename(columns={"cost": "cost_usd"})
    df0 = pd.read_csv(folder / "sites.csv", dtype=str, keep_default_na=False)
    bad_cols(df0).to_csv(folder / "sites.csv", index=False)
    with pytest.raises(pt.ValidationError) as e:
        pt.load_inputs(folder, 2027)
    msg = str(e.value)
    assert "Missing required column" in msg and "cost_usd" in msg
    shutil.copyfile(EXAMPLE / "sites.csv", folder / "sites.csv")
    pd.read_csv(folder / "sites.csv", dtype=str, keep_default_na=False).rename(
        columns={"usable_area_ha": "usable_area_acres"}).to_csv(folder / "sites.csv", index=False)
    with pytest.raises(pt.ValidationError) as e2:
        pt.load_inputs(folder, 2027)
    assert "acres" in str(e2.value)
    shutil.copyfile(EXAMPLE / "sites.csv", folder / "sites.csv")
    _edit(folder, lambda df: (df.__setitem__("location_ref", df["location_ref"].where(df.index != 0, "somewhere")),
                              df.__setitem__("season", df["season"].where(df.index != 1, "next year"))))
    with pytest.raises(pt.ValidationError) as e3:
        pt.load_inputs(folder, 2027)
    assert "FX-001: location_ref is not understood" in str(e3.value) and "FX-002: season 'next year'" in str(e3.value)


def test_every_result_traces_to_inputs(folder):
    res = _plan(folder)
    t = res.trace
    for k in ("candidate_set_sha", "n_candidates", "target", "planning_cutoff", "data_versions", "constraints", "budget"):
        assert t[k] not in (None, "")
    assert t["target"] == "current market" and t["planning_cutoff"] == "2026-12-31"
    assert set(t["data_versions"]) >= {"sites.csv", "targets.csv"}
    assert "portfolio" in t and t["portfolio"]["candidate_set_sha"]
    html = pt.export_brief(res)
    for needle in (t["candidate_set_sha"], "2026-12-31", "current market", "sites.csv", "min_area_ha"):
        assert needle in html
    assert _plan(folder).plan_id == res.plan_id                       # same inputs, same plan id


def test_three_plans_and_plain_language(folder):
    res = _plan(folder)
    assert set(res.plans) == {"Current plan", "Proposed plan", "Backup"} and all(res.plans.values())
    for p in res.plans.values():
        assert p["cost"] > 0 and p["travel_min"] > 0 and "weather" in p
    assert res.plans["Proposed plan"]["weather"]["seasons"]
    assert "Top choice:" in res.explanation and "cost units" in res.explanation
    top = res.plans["Proposed plan"]["contributions"]
    assert max(top, key=lambda r: r["contribution"])["site_id"] in res.explanation


def test_outputs_are_private_fictional_and_leave_repo_untouched(folder, priv, capsys):
    def snap():
        out = {}
        for d in ("src", "scripts", "docs", "configs", "templates", "tests/fixtures", "web/public", ".kiro"):
            for f in (REPO / d).rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    s = f.stat()
                    out[str(f)] = (s.st_size, s.st_mtime_ns)
        return out
    before = snap()
    # private-looking coordinates must never reach the brief, the log or the console
    def add_ll(df):
        df.loc[df.site_id == "FX-003", "location_ref"] = "latlon:42.4391,-76.4961"
    _edit(folder, add_ll)
    res = _plan(folder)
    paths = pt.write_outputs(res, priv, "t")
    pt.record_decision(priv, res, "FX-003", "accept", "host confirmed by phone")
    print(res.message)
    seen = capsys.readouterr().out
    assert snap() == before                                           # nothing written in the repo
    for p in paths.values():
        assert pt._inside(p, priv) and not pt._inside(p, REPO)
    assert "FICTIONAL" in paths["brief"].name and "FICTIONAL" in paths["csv"].name
    brief = paths["brief"].read_text(encoding="utf-8")
    log = paths["log"].read_text(encoding="utf-8")
    csv = paths["csv"].read_text(encoding="utf-8")
    assert "FICTIONAL" in brief and "FICTIONAL" in log and csv.splitlines()[1].startswith("FICTIONAL,")
    for hidden in ("42.4391", "76.4961", "latlon"):
        assert hidden not in brief and hidden not in log and hidden not in seen
    assert "42.4391" in csv                                           # the CSV (private) keeps the location
    assert "href" not in brief and "http" not in brief.lower()
    last = json.loads(log.strip().splitlines()[-1])
    assert last["action"] == "accept:FX-003" and last["reasons"] == ["host confirmed by phone"]


def test_refuses_private_dir_inside_repo(monkeypatch, tmp_path):
    monkeypatch.setenv("TRIALSHIFT_PRIVATE_DIR", str(REPO / "docs" / "private_oops"))
    with pytest.raises(pt.PrivacyError):
        pt.private_dir()
    monkeypatch.setenv("TRIALSHIFT_PRIVATE_DIR", str(tmp_path))
    ok = pt.private_dir()
    with pytest.raises(pt.PrivacyError):
        pt._safe_write(REPO / "docs" / "x.txt", "x", ok)
    with pytest.raises(pt.PrivacyError):
        pt._safe_write(tmp_path.parent / "elsewhere.txt", "x", ok)
    with pytest.raises(pt.PrivacyError):
        pt.resolve_input("../escape", ok)
    assert not (REPO / "docs" / "private_oops").exists() and not (REPO / "docs" / "x.txt").exists()


def test_default_private_dir_is_under_user_profile(monkeypatch):
    monkeypatch.delenv("TRIALSHIFT_PRIVATE_DIR", raising=False)
    p = pt.private_dir()
    assert p.name == "TrialShift_private" and not pt._inside(p, REPO)


def test_cli_demo_runs_and_labels_fictional(priv):
    env = {**os.environ, "TRIALSHIFT_PRIVATE_DIR": str(priv), "PYTHONPATH": str(REPO / "src")}
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "plan_trials.py"), "demo"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert (priv / "outputs" / "fictional_demo" / "FICTIONAL_brief.html").is_file()
    assert (priv / "decision_log.jsonl").is_file()
    r2 = subprocess.run([sys.executable, str(REPO / "scripts" / "plan_trials.py"), "demo", "--budget", "0"],
                        capture_output=True, text=True, env=env)
    assert r2.returncode == 2 and "No budget" in r2.stdout


def test_template_and_example_are_fictional():
    t = pd.read_csv(pt.TEMPLATE_DIR / "sites_template.csv")
    assert list(t.columns)[:13] == pt.REQUIRED and len(t) == 0
    ex = pd.read_csv(EXAMPLE / "sites.csv", dtype=str)
    assert ex["data_source"].str.contains("Fictional_Fixture").all()
    assert ex["location_ref"].str.startswith("cell:").all()
