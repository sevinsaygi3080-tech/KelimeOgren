"""Start the update download workflow on a local Temporal server."""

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

import argparse
import asyncio
import uuid

from temporalio.client import Client
from temporalio.envconfig import ClientConfig

from workflows import TASK_QUEUE, UpdateDownloadWorkflow


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start the update download workflow.")
    parser.add_argument("--output", default="KelimeOgren.AppImage.new")
    parser.add_argument("--workflow-id", default=None)
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)
    workflow_id = args.workflow_id or "update-download-" + uuid.uuid4().hex
    handle = await client.start_workflow(
        UpdateDownloadWorkflow.run,
        {"output_path": args.output},
        id=workflow_id,
        task_queue=TASK_QUEUE,
    )
    print("Started workflow:", handle.id, flush=True)
    result = await handle.result()
    print("Workflow result:", result, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
