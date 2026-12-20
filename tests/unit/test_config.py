import copy
import shutil
from pathlib import Path

import pytest
import yaml

from trialshift.config import CONFIG_DIR, ConfigError, load_config

NAMES = ["base", "data_sources", "climate_gap", "prediction", "allocation"]


@pytest.fixture
def cfgdir(tmp_path: Path) -> Path:
    shutil.copytree(CONFIG_DIR, tmp_path / "configs")
    return tmp_path / "configs"


def _mutate(cfgdir: Path, name: str, fn) -> None:
    p = cfgdir / f"{name}.yaml"
    d = yaml.safe_load(p.read_text(encoding="utf-8"))
    fn(d)
    p.write_text(yaml.safe_dump(d), encoding="utf-8")


@pytest.mark.parametrize("name", NAMES)
def test_shipped_configs_load(name):
    assert isinstance(load_config(name), dict)


def test_unknown_and_missing_file(cfgdir):
    with pytest.raises(ConfigError, match="unknown config name"):
        load_config("nope", cfgdir)
    (cfgdir / "base.yaml").unlink()
    with pytest.raises(ConfigError, match="not found"):
        load_config("base", cfgdir)


def test_missing_required_key_named(cfgdir):
    _mutate(cfgdir, "base", lambda d: d.pop("storage_threshold_gb"))
    with pytest.raises(ConfigError) as e:
        load_config("base", cfgdir)
    assert e.value.key == "storage_threshold_gb"
    assert "storage_threshold_gb" in str(e.value)


def test_nested_missing_key_named(cfgdir):
    _mutate(cfgdir, "base", lambda d: d["seeds"].pop("global"))
    with pytest.raises(ConfigError) as e:
        load_config("base", cfgdir)
    assert e.value.key == "seeds.global"


def test_wrong_type_names_key(cfgdir):
    _mutate(cfgdir, "base", lambda d: d.__setitem__("storage_threshold_gb", -1))
    with pytest.raises(ConfigError) as e:
        load_config("base", cfgdir)
    assert e.value.key == "storage_threshold_gb"


def test_invalid_regex(cfgdir):
    _mutate(cfgdir, "base", lambda d: d.__setitem__("hidden_label_filename_pattern", "("))
    with pytest.raises(ConfigError) as e:
        load_config("base", cfgdir)
    assert e.value.key == "hidden_label_filename_pattern"


def test_more_than_two_pathways(cfgdir):
    _mutate(cfgdir, "climate_gap", lambda d: d["scenarios"].__setitem__("pathways", ["a", "b", "c"]))
    with pytest.raises(ConfigError) as e:
        load_config("climate_gap", cfgdir)
    assert e.value.key == "scenarios.pathways"


def test_period_not_20_years(cfgdir):
    _mutate(cfgdir, "climate_gap", lambda d: d["scenarios"].__setitem__("period_end_year", 2070))
    with pytest.raises(ConfigError) as e:
        load_config("climate_gap", cfgdir)
    assert e.value.key == "scenarios.period_end_year"


def test_baseline_period_too_short(cfgdir):
    _mutate(cfgdir, "climate_gap", lambda d: d["baseline"].__setitem__("period_start_year", 2005))
    with pytest.raises(ConfigError) as e:
        load_config("climate_gap", cfgdir)
    assert e.value.key == "baseline.period_end_year"


def test_split_fractions_must_sum_to_one(cfgdir):
    _mutate(cfgdir, "prediction", lambda d: d["split"].__setitem__("test_fraction", 0.5))
    with pytest.raises(ConfigError) as e:
        load_config("prediction", cfgdir)
    assert e.value.key == "split"


@pytest.mark.parametrize(
    "mut,key",
    [
        (lambda d: d["cost_assumptions"].pop("high"), "cost_assumptions"),  # only 2 left is OK
        (lambda d: d.__setitem__("cost_assumptions", {"a": 1}), "cost_assumptions"),
        (lambda d: d.__setitem__("cost_assumptions", {k: 1 for k in "abcdef"}), "cost_assumptions"),
        (lambda d: d.__setitem__("budget_levels", [1, 2]), "budget_levels"),
        (lambda d: d.__setitem__("budget_levels", list(range(1, 9))), "budget_levels"),
        (lambda d: d.__setitem__("budget_levels", [1, 2, 0]), "budget_levels[2]"),
        (lambda d: d["cost_assumptions"].__setitem__("low", -3), "cost_assumptions.low"),
        (lambda d: d.__setitem__("random_baseline_seeds", 99), "random_baseline_seeds"),
        (lambda d: d.__setitem__("decision_unit", "galaxy"), "decision_unit"),
        (lambda d: d.pop("decision_unit"), "decision_unit"),
    ],
)
def test_allocation_bounds(cfgdir, mut, key):
    _mutate(cfgdir, "allocation", mut)
    if key == "cost_assumptions" and len(yaml.safe_load((cfgdir / "allocation.yaml").read_text())["cost_assumptions"]) == 2:
        assert load_config("allocation", cfgdir)  # boundary: 2 costs is valid
        return
    with pytest.raises(ConfigError) as e:
        load_config("allocation", cfgdir)
    assert e.value.key == key
    assert key in str(e.value)


def test_not_a_mapping(cfgdir):
    (cfgdir / "base.yaml").write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="mapping"):
        load_config("base", cfgdir)
