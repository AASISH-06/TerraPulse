"""
terrapulse.common.utils — HTTP helpers, filesystem guards, and checksums.

All HTTP calls in the pipeline should go through get_with_retry() to
enforce consistent timeout, retry, and throttle behaviour.
"""

from __future__ import annotations

import hashlib
import logging
import os
import pathlib
import time
from typing import Any

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Environment-driven defaults (override via config/.env)
# ---------------------------------------------------------------------------

_MAX_RETRIES = int(os.getenv("HTTP_MAX_RETRIES", "3"))
_BACKOFF_BASE = float(os.getenv("HTTP_RETRY_BACKOFF_BASE", "2"))
_TIMEOUT = float(os.getenv("HTTP_TIMEOUT_SECONDS", "30"))
_THROTTLE = float(os.getenv("HTTP_THROTTLE_SECONDS", "1.0"))

_last_request_time: float = 0.0


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def _throttle() -> None:
    """Sleep if the inter-request gap is below the throttle floor."""
    global _last_request_time
    elapsed = time.monotonic() - _last_request_time
    if elapsed < _THROTTLE:
        time.sleep(_THROTTLE - elapsed)
    _last_request_time = time.monotonic()


def get_with_retry(
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float | None = None,
) -> requests.Response:
    """
    GET request with exponential-back-off retry and inter-request throttle.

    Raises:
        requests.HTTPError  — on 4xx/5xx after all retries.
        requests.Timeout    — if the request times out after all retries.
        requests.ConnectionError — on network failure after all retries.
    """
    _throttle()

    @retry(
        retry=retry_if_exception_type(
            (requests.ConnectionError, requests.Timeout)
        ),
        stop=stop_after_attempt(_MAX_RETRIES),
        wait=wait_exponential(multiplier=_BACKOFF_BASE, min=1, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _get() -> requests.Response:
        resp = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=timeout or _TIMEOUT,
        )
        resp.raise_for_status()
        return resp

    return _get()


def post_with_retry(
    url: str,
    json_body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float | None = None,
) -> requests.Response:
    """
    POST request with exponential-back-off retry and inter-request throttle.
    """
    _throttle()

    @retry(
        retry=retry_if_exception_type(
            (requests.ConnectionError, requests.Timeout)
        ),
        stop=stop_after_attempt(_MAX_RETRIES),
        wait=wait_exponential(multiplier=_BACKOFF_BASE, min=1, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _post() -> requests.Response:
        resp = requests.post(
            url,
            json=json_body,
            headers=headers,
            timeout=timeout or _TIMEOUT,
        )
        resp.raise_for_status()
        return resp

    return _post()


# ---------------------------------------------------------------------------
# Checksums
# ---------------------------------------------------------------------------

def sha256_file(path: pathlib.Path, chunk_size: int = 65_536) -> str:
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    """Return the SHA-256 hex digest of a byte string."""
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Filesystem guards
# ---------------------------------------------------------------------------

def safe_write(
    dest: pathlib.Path,
    content: bytes | str,
    encoding: str = "utf-8",
    overwrite: bool = False,
) -> pathlib.Path:
    """
    Write *content* to *dest*, refusing to silently overwrite existing files
    unless *overwrite* is explicitly True.

    Returns the destination path.

    Raises:
        FileExistsError — if the file already exists and overwrite is False.
    """
    dest = pathlib.Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists() and not overwrite:
        raise FileExistsError(
            f"File already exists and overwrite=False: {dest}\n"
            "To re-download, delete the existing file or pass overwrite=True."
        )

    mode = "wb" if isinstance(content, bytes) else "w"
    kwargs: dict[str, Any] = {} if isinstance(content, bytes) else {"encoding": encoding}
    with dest.open(mode, **kwargs) as fh:
        fh.write(content)

    logger.info("Wrote %s (%s bytes)", dest, dest.stat().st_size)
    return dest


def ensure_dir(path: pathlib.Path) -> pathlib.Path:
    """Create directory (and parents) if it does not exist. Return the path."""
    pathlib.Path(path).mkdir(parents=True, exist_ok=True)
    return pathlib.Path(path)


# ---------------------------------------------------------------------------
# Provenance record
# ---------------------------------------------------------------------------

def build_provenance(
    source_id: str,
    url: str,
    method: str,
    dest_path: pathlib.Path,
    checksum: str | None = None,
) -> dict[str, Any]:
    """
    Build a provenance metadata dict that should accompany every raw file.

    Args:
        source_id   : ID from sources.yaml (e.g. "NASA_POWER").
        url         : URL that was fetched (or 'manual' for manual downloads).
        method      : 'api' | 'manual_download'.
        dest_path   : Path where the raw file was saved.
        checksum    : SHA-256 hex digest of the saved file (optional but recommended).

    Returns:
        dict suitable for serialisation to collection_log.md or a JSON sidecar.
    """
    import datetime

    return {
        "source_id": source_id,
        "retrieval_url": url,
        "retrieval_method": method,
        "retrieved_at_utc": datetime.datetime.utcnow().isoformat() + "Z",
        "dest_path": str(dest_path),
        "sha256_checksum": checksum or (sha256_file(dest_path) if dest_path.exists() else None),
    }
