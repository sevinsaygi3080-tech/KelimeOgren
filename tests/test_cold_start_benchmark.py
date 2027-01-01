import importlib.util
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "benchmark_cold_start.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("benchmark_cold_start", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sample(total_ms, load_ms=100.0):
    return {
        "import_ms": 500.0,
        "init_ms": 300.0,
        "run_ms": 10.0,
        "load_ms": load_ms,
        "total_ms": total_ms,
        "entries_loaded": 400,
    }


def test_seed_data_dir_writes_valid_toml(tmp_path):
    module = _load_module()

    path = module.seed_data_dir(tmp_path)

    with open(path, "rb") as f:
        data = tomllib.load(f)
    assert len(data) == module.SAMPLE_SECTIONS
    first = next(iter(data.values()))
    assert len(first["words"]) == module.WORDS_PER_SECTION


def test_check_budget_accepts_under_limits():
    module = _load_module()

    failures = module.check_budget(
        _sample(total_ms=1000.0),
        {"max_total_ms": 2000, "max_load_ms": 500},
    )

    assert failures == []


def test_check_budget_reports_total_and_load_regressions():
    module = _load_module()

    failures = module.check_budget(
        _sample(total_ms=2500.0, load_ms=600.0),
        {"max_total_ms": 2000, "max_load_ms": 500},
    )

    assert len(failures) == 2
    assert any("total_ms" in item for item in failures)
    assert any("load_ms" in item for item in failures)


def test_run_benchmark_uses_median_and_fails_on_budget(tmp_path):
    module = _load_module()
    budget = tmp_path / "budget.json"
    budget.write_text(
        json.dumps({"max_total_ms": 2000, "max_load_ms": 500}),
        encoding="utf-8",
    )
    samples = iter([_sample(1000.0), _sample(2500.0), _sample(1100.0)])

    report = module.run_benchmark(3, budget, run_once=lambda: next(samples))

    assert report["median"]["total_ms"] == 1100.0
    assert report["median"]["load_ms"] == 100.0
    assert report["failures"] == []
    assert len(report["samples"]) == 3


def test_run_benchmark_reports_failed_budget(tmp_path):
    module = _load_module()
    budget = tmp_path / "budget.json"
    budget.write_text(json.dumps({"max_load_ms": 50}), encoding="utf-8")

    report = module.run_benchmark(1, budget, run_once=lambda: _sample(1000.0, load_ms=80.0))

    assert len(report["failures"]) == 1
    assert "load_ms" in report["failures"][0]
