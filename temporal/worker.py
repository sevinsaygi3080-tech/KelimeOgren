"""Temporal worker for the update download workflow."""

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
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from temporalio.client import Client
from temporalio.envconfig import ClientConfig
from temporalio.worker import Worker

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import activities
from workflows import TASK_QUEUE, UpdateDownloadWorkflow


async def main() -> None:
    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)
    with ThreadPoolExecutor() as executor:
        worker = Worker(
            client,
            task_queue=TASK_QUEUE,
            workflows=[UpdateDownloadWorkflow],
            activities=[
                activities.fetch_latest_release,
                activities.download_asset,
                activities.verify_sha256,
            ],
            activity_executor=executor,
        )
        print("Worker started on task queue:", TASK_QUEUE, flush=True)
        await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
