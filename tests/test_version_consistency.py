"""Sürüm numarası tek kaynaktan (src/__init__.py) yönetilir."""

from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from src import __version__ as SOURCE_VERSION

ROOT = Path(__file__).resolve().parent.parent


def _pyproject():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)


def test_pyproject_reads_version_from_source():
    project = _pyproject()["project"]
    assert "version" not in project
    assert "version" in project["dynamic"]
    assert _pyproject()["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "src.__version__"}
    assert SOURCE_VERSION.count(".") == 2


def test_readme_shows_current_version():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    compact = SOURCE_VERSION.replace(".", "")
    assert f"v{SOURCE_VERSION}" in readme
    assert f"KelimeOgren-v{compact}-platform-independent-x86_64.AppImage" in readme
