# Temporal durable workflow for the update download

## What Temporal does

When a step fails, Temporal retries it. When the process crashes, the workflow resumes from the last saved step instead of starting over. Temporal calls this durable execution, and it is open source (MIT).

## Process and plan

Process: applying an in-app update in KelimeOgren (fetch release, download the release asset over HTTPS, verify SHA-256).

Source file: `src/update_checker.py` (`fetch_latest_release`, `_download_file`, `_verify_sha256`).

Activities, each with a retry policy (`RetryPolicy(maximum_attempts=5)`) because network and GitHub calls can fail:

1. `fetch_latest_release` - calls `src.update_checker.fetch_latest_release()` to read the latest GitHub release. Retryable network failure. Timeout: 1 minute.
2. `download_asset` - calls `src.update_checker._download_file(asset_url, output_path, timeout=600)` to save the release asset. Retryable network failure. Timeout: 15 minutes.
3. `verify_sha256` - calls `src.update_checker._verify_sha256(output_path, sha256_url)` to verify the asset. Retryable network failure. Timeout: 5 minutes.

The workflow itself only calls these activities in order. It is deterministic: all network and file work stays in activities. Inputs and results hold only URLs, paths, version info and file paths, never secrets, hashes or tokens. The workflow ID is the idempotency key.

## Files

- `temporal/activities.py` - activity wrappers. Each wrapper imports the real function inside its body, so no app dependencies are needed at import time.
- `temporal/workflows.py` - `UpdateDownloadWorkflow`, which awaits `workflow.execute_activity` per step with a retry policy.
- `temporal/worker.py` - connects with `ClientConfig.load_client_connect_config()` (default `localhost:7233`) and runs a `Worker` on task queue `kelimeogren-update` with a `ThreadPoolExecutor`.
- `temporal/starter.py` - starts the workflow with `Client.start_workflow` and prints the result.
- `temporal/server.py` - starts the local Temporal dev server with its Web UI at http://localhost:8233. History stays in memory; use it for development only.
- `temporal/check.py` - isolated test that runs the real workflow with stand-in activities (one fails once, then succeeds) and asserts completion and two attempts.

## Commands

Server (terminal 1):

```bash
python temporal/server.py
```

Then open http://localhost:8233 for the Temporal Web UI.

Worker (terminal 2):

```bash
python temporal/worker.py
```

Starter (terminal 3):

```bash
python temporal/starter.py
```

The starter runs the real update checker: it calls GitHub, downloads the release asset into the current directory and verifies its SHA-256. Remove the downloaded file yourself if you do not want it.

Isolated check (no real service calls, no account):

```bash
python temporal/check.py
```

## Notes

- The application code is unchanged. The app uses `src/update_checker.py` directly until you wire the workflow in.
- All network and file work stays in activities; the workflow is deterministic.
- The pinned SDK is `temporalio==1.37.0` in `requirements.txt`.
- Tutorials: https://learn.temporal.io/getting_started/python/
