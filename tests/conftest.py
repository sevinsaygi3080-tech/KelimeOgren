import random
import pytest

random.seed(0)
try:
    import numpy as np
    np.random.seed(0)
except Exception:
    pass


@pytest.fixture(autouse=True)
def isolated_user_dir(tmp_path_factory, monkeypatch):
    """Her test için geçici USER_DIR ve HOME verir.

    data_path(), varsayılan BackupManager ve ev dizini yazan kod artık
    proje verisine veya gerçek kullanıcı dizinine dokunmaz.
    """
    user_dir = tmp_path_factory.mktemp("user")
    for sub in ("logs", "backups", "stats"):
        (user_dir / sub).mkdir()
    home_dir = tmp_path_factory.mktemp("home")

    monkeypatch.setattr("src.data_paths.USER_DIR", str(user_dir))
    monkeypatch.setattr("src.common.USER_DIR", str(user_dir))
    monkeypatch.setattr("src.backup_manager.USER_DIR", str(user_dir))
    monkeypatch.setenv("HOME", str(home_dir))
    monkeypatch.setenv("USERPROFILE", str(home_dir))
    return user_dir
