"""Temporal activities that wrap the update-checker steps in the app.

Each wrapper imports the app function inside its body, so importing this
module does not need the application dependencies.
"""

from temporalio import activity


@activity.defn
def fetch_latest_release() -> dict:
    from src.update_checker import fetch_latest_release as _fetch_latest_release

    return _fetch_latest_release()


@activity.defn
def download_asset(asset_url: str, output_path: str) -> dict:
    from src.update_checker import _download_file

    _download_file(asset_url, output_path, timeout=600)
    return {"path": output_path, "url": asset_url}


@activity.defn
def verify_sha256(file_path: str, sha256_url: str) -> dict:
    from src.update_checker import _verify_sha256

    _verify_sha256(file_path, sha256_url)
    return {"path": file_path, "sha256_url": sha256_url}


# Geriye dönük takma ad
download_appimage = download_asset