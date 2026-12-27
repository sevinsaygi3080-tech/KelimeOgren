"""requirements.txt doğrudan bağımlılıkları kilit dosyalarıyla uyumlu olmalı."""

import re
from pathlib import Path

import pytest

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


@pytest.mark.parametrize("lock_name", ["requirements.lock", "requirements-dev.lock"])
def test_lock_contains_direct_requirements(lock_name):
    direct = _direct()
    assert direct
    lock = _parse((ROOT / lock_name).read_text(encoding="utf-8"))
    for name, expected in direct.items():
        assert lock.get(name) == expected, name
