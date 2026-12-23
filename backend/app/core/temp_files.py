"""Temporary-file creation, streaming, and cleanup for generated downloads."""

import os
import tempfile
import time
from pathlib import Path

from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.core.logging import get_logger, log_best_effort_failure

logger = get_logger("temp_files")
DEFAULT_PREFIX = "edp_export_"
_CHUNK_SIZE = 64 * 1024


def unlink_temp_file(path: str) -> None:
    try:
        os.unlink(path)
    except FileNotFoundError:
        return
    except OSError as exc:
        log_best_effort_failure(
            logger,
            "temp_file_cleanup_failed",
            exc,
            operation="cleanup",
            reason="unlink_failed",
        )


class TempFileManager:
    """Create managed temp files and sweep abandoned ones by age.

    The sweep is scoped to this application's filename prefix; unrelated files
    in the system temp directory are never touched.
    """

    def __init__(
        self,
        directory: str | None = None,
        prefix: str = DEFAULT_PREFIX,
        ttl_seconds: int | None = None,
    ) -> None:
        self._directory = directory
        self.prefix = prefix
        self._ttl_seconds = ttl_seconds

    @property
    def directory(self) -> Path:
        return Path(self._directory or settings.temp_dir or tempfile.gettempdir())

    @property
    def ttl_seconds(self) -> int:
        return settings.temp_file_ttl_seconds if self._ttl_seconds is None else self._ttl_seconds

    def create(self, suffix: str) -> str:
        directory = self.directory
        directory.mkdir(parents=True, exist_ok=True)
        self.sweep_stale()
        fd, path = tempfile.mkstemp(prefix=self.prefix, suffix=suffix, dir=str(directory))
        os.close(fd)
        return path

    def sweep_stale(self) -> None:
        directory = self.directory
        if not directory.exists():
            return

        cutoff = time.time() - self.ttl_seconds
        try:
            entries = list(os.scandir(directory))
        except OSError as exc:
            log_best_effort_failure(
                logger,
                "temp_dir_scan_failed",
                exc,
                operation="cleanup",
                reason="scan_failed",
            )
            return

        for entry in entries:
            if not entry.name.startswith(self.prefix):
                continue
            try:
                if entry.stat().st_mtime >= cutoff:
                    continue
            except OSError as exc:
                log_best_effort_failure(
                    logger,
                    "temp_file_stat_failed",
                    exc,
                    operation="cleanup",
                    reason="stat_failed",
                )
                continue

            try:
                os.unlink(entry.path)
            except FileNotFoundError:
                continue
            except OSError as exc:
                log_best_effort_failure(
                    logger,
                    "temp_file_cleanup_failed",
                    exc,
                    operation="cleanup",
                    reason="sweep_unlink_failed",
                )


temp_files = TempFileManager()


def stream_temp_file(
    path: str,
    *,
    media_type: str,
    filename: str,
    chunk_size: int = _CHUNK_SIZE,
) -> StreamingResponse:
    """Stream a generated file in chunks and delete it when the response ends."""

    def iterator():
        try:
            with open(path, "rb") as handle:
                while True:
                    chunk = handle.read(chunk_size)
                    if not chunk:
                        break
                    yield chunk
        finally:
            unlink_temp_file(path)

    try:
        return StreamingResponse(
            iterator(),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as exc:
        unlink_temp_file(path)
        log_best_effort_failure(
            logger,
            "temp_file_stream_setup_failed",
            exc,
            operation="cleanup",
            reason="stream_setup_failed",
        )
        raise
