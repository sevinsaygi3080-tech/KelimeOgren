import os

from src.backup_manager import BackupManager
from src.common import data_path

_seen_dirs = set()


def test_isolated_user_dir_is_used_by_data_path(isolated_user_dir):
    assert isolated_user_dir not in _seen_dirs
    _seen_dirs.add(isolated_user_dir)

    path = data_path("kelimeler.toml")
    assert path == str(isolated_user_dir / "kelimeler.toml")
    assert BackupManager().user_dir == str(isolated_user_dir)

    with open(path, "w", encoding="utf-8") as f:
        f.write("[s_demo]\n")


def test_isolated_user_dir_is_fresh_for_next_test(isolated_user_dir):
    assert isolated_user_dir not in _seen_dirs
    _seen_dirs.add(isolated_user_dir)

    assert not os.path.exists(data_path("kelimeler.toml"))
    assert BackupManager().user_dir == str(isolated_user_dir)
