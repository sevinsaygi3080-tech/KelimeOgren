"""Basit başlangıç özellik bayrakları.

Ortam değişkenleriyle ağır veya isteğe bağlı özellikler kapatılabilir:
- KELIMEOGREN_FEATURE_AUTO_LOAD=0
- KELIMEOGREN_FEATURE_STARTUP_HEALTH=0
- KELIMEOGREN_FEATURE_ONBOARDING=0
- KELIMEOGREN_FEATURE_AUTO_BACKUP=0
"""

import os


def is_feature_enabled(name: str, default: bool = True) -> bool:
    value = os.environ.get(f"KELIMEOGREN_FEATURE_{name.upper()}")
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


__all__ = ["is_feature_enabled"]
