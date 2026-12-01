"""Fetch formasi data from SSCASN BKN public API and save to data/formasi.json."""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API_URL = "https://api-rekrutmen.bkn.go.id/portal/api/spf"
WIB = timezone(timedelta(hours=7))
MONTHS_ID = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
HEADERS = {
    "Origin": "https://sscasn.bkn.go.id",
    "Referer": "https://sscasn.bkn.go.id/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def format_wib_timestamp(dt: datetime | None = None) -> tuple[str, str]:
    """Return human-readable Indonesian WIB timestamp and ISO-8601 string."""
    now = (dt or datetime.now(WIB)).astimezone(WIB)
    readable = f"{now.day} {MONTHS_ID[now.month]} {now.year}, {now:%H:%M} WIB"
    return readable, now.isoformat(timespec="seconds")


def fetch_and_save(
    output_path: Path,
    retries: int = 3,
    timeout: int = 60,
    min_records: int = 1,
    only_if_changed: bool = False,
) -> dict:
    """Fetch JSON payload from SSCASN API with retries and persist to disk atomically."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(API_URL, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
                raise ValueError("Unexpected API response structure")
            if len(payload["data"]) < min_records:
                raise ValueError(
                    f"API returned {len(payload['data'])} records, expected at least {min_records}"
                )

            if only_if_changed and output_path.exists():
                try:
                    existing = json.loads(output_path.read_text(encoding="utf-8"))
                    if (
                        isinstance(existing, dict)
                        and existing.get("updated_at")
                        and existing.get("data") == payload["data"]
                    ):
                        return existing
                except (OSError, ValueError):
                    pass

            updated_at, fetched_at_iso = format_wib_timestamp()
            payload["updated_at"] = updated_at
            payload["fetched_at_iso"] = fetched_at_iso

            output_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = output_path.with_name(f"{output_path.name}.tmp")
            tmp_path.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(tmp_path, output_path)
            return payload
        except urllib.error.HTTPError as exc:
            server_hdr = exc.headers.get("Server", "-") if exc.headers else "-"
            print(
                f"[Attempt {attempt}/{retries}] HTTP {exc.code} {exc.reason} "
                f"(Server: {server_hdr}) from {API_URL}",
                flush=True,
            )
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            print(f"[Attempt {attempt}/{retries}] Error fetching {API_URL}: {exc}", flush=True)
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)

    raise RuntimeError(f"Failed to fetch SSCASN API after {retries} attempts: {last_error}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch SSCASN formasi data.")
    parser.add_argument(
        "--only-if-changed",
        action="store_true",
        help="Skip writing if data records match existing file and updated_at is already set.",
    )
    parser.add_argument(
        "--min-records",
        type=int,
        default=1,
        help="Minimum expected records before overwriting output file (default: 1).",
    )
    args = parser.parse_args()

    dest = Path(__file__).resolve().parent / "data" / "formasi.json"
    result = fetch_and_save(
        dest,
        min_records=args.min_records,
        only_if_changed=args.only_if_changed,
    )
    records = result.get("data", [])
    print(f"Saved {len(records)} formasi records to {dest} (updated_at: {result.get('updated_at')})")


if __name__ == "__main__":
    main()
