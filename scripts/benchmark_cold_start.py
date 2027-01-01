#!/usr/bin/env python3
"""Soğuk başlangıç (cold start) süresini ölçer ve bütçeyi kontrol eder.

Her ölçüm yeni bir Python süreci başlatır. Geçici veri ve ev dizini kullanılır.
Çocuk süreç uygulamayı başlatır, açılış adımlarını ve otomatik dosya yüklemesini
çalıştırır. Sonuç JSON olarak yazdırılır. Bütçe aşılırsa çıkış kodu 1 olur.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUDGET_PATH = ROOT / "scripts" / "cold_start_budget.json"
RESULT_MARKER = "COLD_START_RESULT:"
SAMPLE_SECTIONS = 40
WORDS_PER_SECTION = 10


def seed_data_dir(data_dir: Path) -> Path:
    """Temsili kelimeler.toml dosyası oluşturur."""
    data_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for section in range(SAMPLE_SECTIONS):
        key = f"s_{section:012x}"
        lines.append(f"[{key}]")
        lines.append('type = "sentence_analysis"')
        lines.append(
            f'original_sentence = "Sentence {section} contains several common words."'
        )
        for index in range(WORDS_PER_SECTION):
            word = f"word{section}x{index}"
            lines.append("")
            lines.append(f"[[{key}.words]]")
            lines.append(f'word = "{word}"')
            lines.append(f'meaning = "anlam {section} {index}"')
            lines.append('seviye = "B1"')
        lines.append("")
    path = data_dir / "kelimeler.toml"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _child_main() -> int:
    import time

    start = time.perf_counter()
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.boot_sequence import PHASE_RUN, run_boot_sequence
    from src.ui import MainApp

    imported = time.perf_counter()
    app = MainApp()
    initialized = time.perf_counter()
    run_boot_sequence(app, PHASE_RUN)
    run_done = time.perf_counter()
    app.root.update()
    load_done = time.perf_counter()
    entries_loaded = len(app.entries)
    app.root.destroy()

    if entries_loaded <= 0:
        print("HATA: Otomatik yükleme kelime bulamadı.", file=sys.stderr)
        return 1

    result = {
        "import_ms": round((imported - start) * 1000, 2),
        "init_ms": round((initialized - imported) * 1000, 2),
        "run_ms": round((run_done - initialized) * 1000, 2),
        "load_ms": round((load_done - run_done) * 1000, 2),
        "total_ms": round((load_done - start) * 1000, 2),
        "entries_loaded": entries_loaded,
    }
    print(RESULT_MARKER + json.dumps(result))
    return 0


def parse_child_result(stdout: str) -> dict:
    for line in reversed(stdout.splitlines()):
        if line.startswith(RESULT_MARKER):
            return json.loads(line[len(RESULT_MARKER):])
    raise ValueError("Benchmark çıktısı bulunamadı.")


def _run_once() -> dict:
    with tempfile.TemporaryDirectory(prefix="kelimeogren-cold-start-") as tmp:
        base = Path(tmp)
        data_dir = base / "data"
        home_dir = base / "home"
        home_dir.mkdir()
        seed_data_dir(data_dir)
        (home_dir / ".kelimeogren_onboarded").write_text("ok", encoding="utf-8")

        env = os.environ.copy()
        env["KELIMEOGREN_DATA_DIR"] = str(data_dir)
        env["HOME"] = str(home_dir)
        env["USERPROFILE"] = str(home_dir)
        env["PYTHONUTF8"] = "1"
        completed = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--child"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                "Benchmark süreci başarısız "
                f"(çıkış {completed.returncode}): {completed.stderr.strip()}"
            )
        return parse_child_result(completed.stdout)


def summarize(samples: list[dict]) -> dict:
    numeric_keys = [
        "import_ms",
        "init_ms",
        "run_ms",
        "load_ms",
        "total_ms",
        "entries_loaded",
    ]
    summary = {}
    for key in numeric_keys:
        value = statistics.median(sample[key] for sample in samples)
        summary[key] = int(value) if key == "entries_loaded" else round(value, 2)
    return summary


def check_budget(median: dict, budget: dict) -> list[str]:
    failures = []
    for limit_key, limit in budget.items():
        if not (limit_key.startswith("max_") and limit_key.endswith("_ms")):
            continue
        phase = limit_key[len("max_"):-len("_ms")] + "_ms"
        actual = median.get(phase)
        if actual is None:
            failures.append(f"{limit_key}: sonuçta {phase} yok")
        elif actual > limit:
            failures.append(f"{phase} {actual:.1f} ms > sınır {limit} ms")
    return failures


def run_benchmark(runs: int, budget_path: Path, run_once=None) -> dict:
    if runs < 1:
        raise ValueError("runs en az 1 olmalı")
    budget = json.loads(Path(budget_path).read_text(encoding="utf-8"))
    run_once = run_once or _run_once
    samples = [run_once() for _ in range(runs)]
    median = summarize(samples)
    failures = check_budget(median, budget)
    return {
        "runs": runs,
        "median": median,
        "samples": samples,
        "budget": budget,
        "failures": failures,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Kelime Öğren soğuk başlangıç benchmark")
    parser.add_argument("--child", action="store_true", help="Tek ölçüm sürecini çalıştır")
    parser.add_argument("--runs", type=int, default=3, help="Ölçüm sayısı (varsayılan 3)")
    parser.add_argument("--budget", type=Path, default=DEFAULT_BUDGET_PATH)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args(argv)

    if args.child:
        return _child_main()

    if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        print("HATA: Ekran bulunamadı. Linux CI'da xvfb-run kullanın.", file=sys.stderr)
        return 2

    try:
        report = run_benchmark(args.runs, args.budget)
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 2

    median = report["median"]
    print(f"Soğuk başlangıç medyanı ({args.runs} çalıştırma):")
    for key in ("total_ms", "import_ms", "init_ms", "run_ms", "load_ms"):
        print(f"  {key}: {median[key]:.2f} ms")
    print(f"  yüklenen kelime: {median['entries_loaded']}")

    if args.json_out:
        args.json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if report["failures"]:
        for failure in report["failures"]:
            print(f"BÜTÇE AŞILDI: {failure}", file=sys.stderr)
        return 1

    print("Bütçe içinde.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
