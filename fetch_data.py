"""Fetch formasi data from SSCASN BKN public API (per-event) and save to data/formasi.json."""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_API_URL = "https://api-rekrutmen.bkn.go.id"
EVENTS_URL = f"{BASE_API_URL}/portal/api/event"
SPF_URL_PREFIX = f"{BASE_API_URL}/portal/api/spf"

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


def _get_json(url: str, retries: int = 3, timeout: int = 60) -> dict:
    """Fetch JSON dictionary from a URL with retries and detailed error logging."""
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError(f"Unexpected non-dict JSON from {url}")
            return payload
        except urllib.error.HTTPError as exc:
            server_hdr = exc.headers.get("Server", "-") if exc.headers else "-"
            print(
                f"[Attempt {attempt}/{retries}] HTTP {exc.code} {exc.reason} "
                f"(Server: {server_hdr}) from {url}",
                flush=True,
            )
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            print(f"[Attempt {attempt}/{retries}] Error fetching {url}: {exc}", flush=True)
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)

    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_error}")


def _compact_persyaratan(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Deduplicate boilerplate persyaratan objects into a compact catalog + req_ids per row."""
    catalog: list[dict] = []
    index_by_key: dict[tuple[str, int], int] = {}
    compacted: list[dict] = []

    for row in rows:
        new_row = {k: v for k, v in row.items() if k != "persyaratan"}
        raw_reqs = row.get("persyaratan")
        if isinstance(raw_reqs, list) and raw_reqs:
            req_ids: list[int] = []
            for req in raw_reqs:
                if not isinstance(req, dict):
                    continue
                nama = str(req.get("nama") or "")
                mandatory = 1 if req.get("mandatory") else 0
                key = (nama, mandatory)
                idx = index_by_key.get(key)
                if idx is None:
                    idx = len(catalog)
                    index_by_key[key] = idx
                    catalog.append({"nama": nama, "mandatory": mandatory})
                req_ids.append(idx)
            new_row["req_ids"] = req_ids
        else:
            new_row["req_ids"] = []
        compacted.append(new_row)

    return catalog, compacted


def _compact_string_field(rows: list[dict], field: str, id_field: str) -> tuple[list[str], list[dict]]:
    """Deduplicate repeated string field values into a catalog + integer ID per row."""
    catalog: list[str] = []
    index_by_val: dict[str, int] = {}
    compacted: list[dict] = []

    for row in rows:
        new_row = {k: v for k, v in row.items() if k != field}
        raw_val = row.get(field)
        if raw_val is None or raw_val == "":
            new_row[id_field] = None
        else:
            text = str(raw_val)
            idx = index_by_val.get(text)
            if idx is None:
                idx = len(catalog)
                index_by_val[text] = idx
                catalog.append(text)
            new_row[id_field] = idx
        compacted.append(new_row)

    return catalog, compacted


def compact_payload_rows(rows: list[dict]) -> tuple[dict[str, list], list[dict]]:
    """Deduplicate persyaratan, jobdesc, nama_pendidikan, and group_pendidikan into catalogs."""
    req_catalog, step1 = _compact_persyaratan(rows)
    jobdesc_catalog, step2 = _compact_string_field(step1, "jobdesc", "jobdesc_id")
    edu_catalog, step3 = _compact_string_field(step2, "nama_pendidikan", "edu_id")
    gp_catalog, compacted = _compact_string_field(step3, "group_pendidikan", "gp_id")
    catalogs = {
        "req_catalog": req_catalog,
        "jobdesc_catalog": jobdesc_catalog,
        "edu_catalog": edu_catalog,
        "gp_catalog": gp_catalog,
    }
    return catalogs, compacted


def _compute_changes(prev_payload: dict | None, curr_rows: list[dict], compared_at: str) -> dict | None:
    """Compute concise diff summary between previous and current formasi rows."""
    if not isinstance(prev_payload, dict) or not isinstance(prev_payload.get("data"), list):
        return None

    prev_rows = prev_payload["data"]
    prev_by_id: dict[str, dict] = {
        str(r["id"]): r for r in prev_rows if isinstance(r, dict) and r.get("id")
    }
    curr_by_id: dict[str, dict] = {
        str(r["id"]): r for r in curr_rows if isinstance(r, dict) and r.get("id")
    }

    added = [r for rid, r in curr_by_id.items() if rid not in prev_by_id]
    removed = [r for rid, r in prev_by_id.items() if rid not in curr_by_id]
    quota_changed: list[tuple[dict, int, int]] = []
    for rid, curr_row in curr_by_id.items():
        prev_row = prev_by_id.get(rid)
        if prev_row is None:
            continue
        prev_q = int(prev_row.get("jumlah") or 0)
        curr_q = int(curr_row.get("jumlah") or 0)
        if prev_q != curr_q:
            quota_changed.append((curr_row, prev_q, curr_q))

    if not added and not removed and not quota_changed:
        return None

    samples: list[dict] = []
    for r in added[:3]:
        samples.append({
            "type": "added",
            "instansi": r.get("instansi") or "",
            "nama_jabatan": r.get("nama_jabatan") or "",
            "jumlah": int(r.get("jumlah") or 0),
        })
    for r, prev_q, curr_q in quota_changed[: max(0, 5 - len(samples))]:
        samples.append({
            "type": "quota",
            "instansi": r.get("instansi") or "",
            "nama_jabatan": r.get("nama_jabatan") or "",
            "prev_jumlah": prev_q,
            "jumlah": curr_q,
        })
    for r in removed[: max(0, 5 - len(samples))]:
        samples.append({
            "type": "removed",
            "instansi": r.get("instansi") or "",
            "nama_jabatan": r.get("nama_jabatan") or "",
            "jumlah": int(r.get("jumlah") or 0),
        })

    return {
        "compared_at": compared_at,
        "prev_count": len(prev_by_id),
        "curr_count": len(curr_by_id),
        "added_count": len(added),
        "removed_count": len(removed),
        "quota_changed_count": len(quota_changed),
        "samples": samples,
    }


def _write_atomic_json(path: Path, payload: dict) -> None:
    """Write JSON dictionary atomically to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f"{path.name}.tmp")
    tmp_path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    os.replace(tmp_path, path)


def fetch_and_save(
    output_path: Path,
    retries: int = 3,
    timeout: int = 60,
    min_records: int = 1,
    only_if_changed: bool = False,
) -> dict:
    """Fetch all events and their formasi payloads from SSCASN API and persist atomically."""
    events_payload = _get_json(EVENTS_URL, retries=retries, timeout=timeout)
    raw_events = events_payload.get("data")
    if not isinstance(raw_events, list):
        raise RuntimeError("Unexpected /portal/api/event response structure")

    valid_events = [
        ev
        for ev in raw_events
        if isinstance(ev, dict) and ev.get("event_id") and ev.get("nama_event")
    ]
    if not valid_events:
        raise RuntimeError("No valid events returned from /portal/api/event")

    combined_rows: list[dict] = []
    for ev in valid_events:
        event_id = str(ev["event_id"])
        nama_event = str(ev["nama_event"])
        spf_url = f"{SPF_URL_PREFIX}/{urllib.parse.quote(event_id, safe='')}"
        spf_payload = _get_json(spf_url, retries=retries, timeout=timeout)
        rows = spf_payload.get("data")
        if not isinstance(rows, list):
            raise RuntimeError(f"Unexpected SPF response structure for event {nama_event}")
        for row in rows:
            if isinstance(row, dict):
                row.setdefault("event_id", event_id)
                row.setdefault("nama_event", nama_event)
                combined_rows.append(row)
        print(f"Fetched {len(rows)} records for '{nama_event}'", flush=True)

    if len(combined_rows) < min_records:
        raise RuntimeError(
            f"API returned {len(combined_rows)} total records, expected at least {min_records}"
        )

    catalogs, compacted_rows = compact_payload_rows(combined_rows)
    updated_at, fetched_at_iso = format_wib_timestamp()
    meta_path = output_path.with_name("meta.json")

    existing: dict | None = None
    if output_path.exists():
        try:
            loaded = json.loads(output_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except (OSError, ValueError):
            existing = None

    prev_meta: dict = {}
    if meta_path.exists():
        try:
            loaded_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded_meta, dict):
                prev_meta = loaded_meta
        except (OSError, ValueError):
            prev_meta = {}

    meta_payload: dict = {
        "updated_at": updated_at,
        "fetched_at_iso": fetched_at_iso,
        "count": len(compacted_rows),
    }

    catalog_keys = ("req_catalog", "jobdesc_catalog", "edu_catalog", "gp_catalog")
    if (
        only_if_changed
        and existing is not None
        and all(existing.get(k) == catalogs[k] for k in catalog_keys)
        and existing.get("data") == compacted_rows
    ):
        if "changes" in prev_meta:
            meta_payload["changes"] = prev_meta["changes"]
        _write_atomic_json(meta_path, meta_payload)
        return {**existing, "updated_at": updated_at, "fetched_at_iso": fetched_at_iso}

    changes = _compute_changes(existing, compacted_rows, updated_at)
    if changes is not None:
        meta_payload["changes"] = changes
    elif "changes" in prev_meta and existing is not None:
        meta_payload["changes"] = prev_meta["changes"]

    payload = {
        "status": 200,
        "error": False,
        "updated_at": updated_at,
        "fetched_at_iso": fetched_at_iso,
        "events": valid_events,
        **catalogs,
        "data": compacted_rows,
    }

    _write_atomic_json(output_path, payload)
    _write_atomic_json(meta_path, meta_payload)
    return payload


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
