#!/usr/bin/env python3
"""Sürüm numarasını tek yerden günceller: src/__init__.py ve README.md."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT = ROOT / "src" / "__init__.py"
README = ROOT / "README.md"


def main() -> int:
    if len(sys.argv) != 2:
        print("Kullanim: python scripts/bump_version.py X.Y.Z")
        return 1

    new = sys.argv[1].strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", new):
        print(f"HATA: gecersiz surum: {new}")
        return 1

    init_text = INIT.read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', init_text, re.MULTILINE)
    if not match:
        print("HATA: __version__ bulunamadi.")
        return 1

    old = match.group(1)
    if old == new:
        print(f"Surum zaten {new}.")
        return 0

    init_text = init_text[: match.start(1)] + new + init_text[match.end(1) :]
    INIT.write_text(init_text, encoding="utf-8")

    old_nodot = old.replace(".", "")
    new_nodot = new.replace(".", "")
    readme = README.read_text(encoding="utf-8")
    readme = readme.replace(f"v{old}", f"v{new}")
    readme = readme.replace(f"v{old_nodot}", f"v{new_nodot}")
    README.write_text(readme, encoding="utf-8")

    print(f"Surum guncellendi: {old} -> {new}")
    print("Kontrol: python -m pytest tests/test_version_consistency.py tests/test_bump_version.py -q")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
