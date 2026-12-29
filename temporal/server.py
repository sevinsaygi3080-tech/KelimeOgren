"""Local Temporal development server with the Web UI."""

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
import signal
from datetime import timedelta

from temporalio.testing import WorkflowEnvironment


async def main() -> None:
    env = await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
        port=7233,
        ui=True,
        ui_port=8233,
    )
    print("Temporal Web UI: http://localhost:8233", flush=True)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    try:
        await stop.wait()
    finally:
        await env.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
