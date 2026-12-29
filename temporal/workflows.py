"""Temporal workflow for the KelimeOgren update download process."""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    import activities

TASK_QUEUE = "kelimeogren-update"


@workflow.defn
class UpdateDownloadWorkflow:
    """Fetch the latest release asset over HTTPS and verify its SHA-256."""

    @workflow.run
    async def run(self, request: dict) -> dict:
        info = await workflow.execute_activity(
            activities.fetch_latest_release,
            start_to_close_timeout=timedelta(minutes=1),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )

        asset_url = (
            info.get("appimage_url")
            or info.get("deb_url")
            or info.get("windows_url")
            or info.get("asset_url")
            or ""
        )
        if not asset_url:
            raise ValueError("The latest release has no downloadable asset")

        sha256_url = (
            info.get("sha256_url")
            or info.get("deb_sha256_url")
            or info.get("windows_sha256_url")
        )

        await workflow.execute_activity(
            activities.download_asset,
            args=[asset_url, request["output_path"]],
            start_to_close_timeout=timedelta(minutes=15),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )

        if sha256_url:
            await workflow.execute_activity(
                activities.verify_sha256,
                args=[request["output_path"], sha256_url],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=5),
            )

        return {
            "tag": info.get("tag") or "",
            "asset_url": asset_url,
            "sha256_url": sha256_url,
            "output_path": request["output_path"],
        }