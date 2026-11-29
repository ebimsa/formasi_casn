"""Fetch formasi data from SSCASN BKN public API and save to data/formasi.json."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://api-rekrutmen.bkn.go.id/portal/api/spf"
HEADERS = {
    "Origin": "https://sscasn.bkn.go.id",
    "Referer": "https://sscasn.bkn.go.id/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def fetch_and_save(output_path: Path, retries: int = 3, timeout: int = 60) -> dict:
    """Fetch JSON payload from SSCASN API with retries and persist to disk."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(API_URL, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or "data" not in payload:
                raise ValueError("Unexpected API response structure")

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )
            return payload
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)

    raise RuntimeError(f"Failed to fetch SSCASN API after {retries} attempts: {last_error}")


if __name__ == "__main__":
    dest = Path(__file__).resolve().parent / "data" / "formasi.json"
    result = fetch_and_save(dest)
    records = result.get("data", [])
    print(f"Saved {len(records)} formasi records to {dest}")
