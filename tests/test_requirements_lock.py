"""requirements.txt doğrudan bağımlılıkları kilit dosyalarıyla uyumlu olmalı."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _parse(text: str) -> dict:
    items = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if " @ " in line:
            name, url = line.split(" @ ", 1)
            items[_norm(name)] = ("url", url.strip().split("#", 1)[0])
        elif "==" in line:
            name, version = line.split("==", 1)
            items[_norm(name)] = ("pin", version.strip())
        else:
            raise AssertionError(f"Sabitlenmemiş bağımlılık: {line}")
    return items


def _direct() -> dict:
    return _parse((ROOT / "requirements.txt").read_text(encoding="utf-8"))


def test_requirements_are_pinned():
    direct = _direct()
    assert direct
    for name, (kind, _) in direct.items():
        assert kind in ("pin", "url"), name


def test_lock_contains_direct_requirements():
    lock = _parse((ROOT / "requirements.lock").read_text(encoding="utf-8"))
    for name, expected in _direct().items():
        assert lock.get(name) == expected, name


def test_dev_lock_contains_direct_requirements():
    lock = _parse((ROOT / "requirements-dev.lock").read_text(encoding="utf-8"))
    for name, expected in _direct().items():
        assert lock.get(name) == expected, name
