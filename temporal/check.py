"""Isolated retry check for the update workflow.

Uses only stand-in activities. It does not call the real update checker,
network services or the application dependencies.
"""

try:
    import temporalio  # noqa: F401
except ImportError:
    import os
    import subprocess
    import sys

    _ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _VENV = os.path.join(_ROOT, ".venv")
    _EXE = os.path.join(
        _VENV,
        "Scripts" if os.name == "nt" else "bin",
        "python.exe" if os.name == "nt" else "python",
    )
    if sys.prefix != _VENV and os.path.exists(_EXE):
        if os.name == "nt":
            sys.exit(subprocess.call([_EXE, os.path.abspath(__file__), *sys.argv[1:]]))
        os.execv(_EXE, [_EXE, os.path.abspath(__file__), *sys.argv[1:]])
    raise

import asyncio
from datetime import timedelta

from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from workflows import TASK_QUEUE, UpdateDownloadWorkflow

download_attempts = 0


@activity.defn(name="fetch_latest_release")
async def stand_in_fetch_latest_release() -> dict:
    return {
        "tag": "v109",
        "appimage_url": "https://example.invalid/KelimeOgren.AppImage",
        "sha256_url": "https://example.invalid/KelimeOgren.sha256",
    }


@activity.defn(name="download_asset")
async def stand_in_download_asset(asset_url: str, output_path: str) -> dict:
    global download_attempts
    download_attempts += 1
    if download_attempts == 1:
        raise RuntimeError("stand-in download failure on first attempt")
    return {"path": output_path, "url": asset_url}


@activity.defn(name="verify_sha256")
async def stand_in_verify_sha256(file_path: str, sha256_url: str) -> dict:
    return {"path": file_path, "sha256_url": sha256_url}


async def main() -> None:
    async with await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
    ) as env:
        worker = Worker(
            env.client,
            task_queue=TASK_QUEUE,
            workflows=[UpdateDownloadWorkflow],
            activities=[
                stand_in_fetch_latest_release,
                stand_in_download_asset,
                stand_in_verify_sha256,
            ],
        )
        async with worker:
            result = await env.client.execute_workflow(
                UpdateDownloadWorkflow.run,
                {
                    "output_path": "KelimeOgren.AppImage.new",
                },
                id="kelimeogren-update-check",
                task_queue=TASK_QUEUE,
                execution_timeout=timedelta(minutes=2),
            )

    assert result["output_path"] == "KelimeOgren.AppImage.new", result
    assert result["asset_url"] == "https://example.invalid/KelimeOgren.AppImage", result
    assert download_attempts == 2, download_attempts
    print("workflow completed: yes")
    print("download_asset attempts:", download_attempts)


if __name__ == "__main__":
    asyncio.run(main())