"""Unit tests for fetch_data, server timestamp handling, and UI filter logic."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import fetch_data
import server


class FetchDataTests(unittest.TestCase):
    def test_format_wib_timestamp_uses_indonesian_months(self) -> None:
        dt = datetime(2026, 11, 30, 0, 5, tzinfo=timezone(timedelta(hours=7)))
        readable, iso_str = fetch_data.format_wib_timestamp(dt)
        self.assertEqual(readable, "30 November 2026, 00:05 WIB")
        self.assertEqual(iso_str, "2026-11-30T00:05:00+07:00")

    def test_fetch_and_save_atomic_and_only_if_changed(self) -> None:
        events_api = {
            "status": 200,
            "error": False,
            "data": [{"event_id": "ev-1", "nama_event": "Seleksi CASN Nasional 2026"}],
        }
        spf_api = {
            "status": 200,
            "error": False,
            "data": [{"id": "1", "nama_jabatan": "Prakom"}],
        }

        def fake_urlopen(req, timeout=60):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            body = events_api if url.endswith("/portal/api/event") else spf_api
            mock_resp = MagicMock()
            mock_resp.read.return_value = json.dumps(body).encode("utf-8")
            mock_resp.__enter__.return_value = mock_resp
            mock_resp.__exit__.return_value = False
            return mock_resp

        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "formasi.json"
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                first = fetch_data.fetch_and_save(dest, only_if_changed=True)
                self.assertIn("updated_at", first)
                self.assertIn("fetched_at_iso", first)
                self.assertTrue(dest.exists())
                self.assertFalse(dest.with_name("formasi.json.tmp").exists())

                saved_first = json.loads(dest.read_text(encoding="utf-8"))
                self.assertEqual(len(saved_first["data"]), 1)
                self.assertEqual(saved_first["data"][0]["nama_jabatan"], "Prakom")
                self.assertEqual(saved_first["data"][0]["event_id"], "ev-1")

                # Second call with identical data keeps formasi.json untouched but updates meta.json fetch time
                first_mtime = dest.stat().st_mtime_ns
                with patch.object(
                    fetch_data,
                    "format_wib_timestamp",
                    return_value=("2 Desember 2026, 02:30 WIB", "2026-12-02T02:30:00+07:00"),
                ):
                    second = fetch_data.fetch_and_save(dest, only_if_changed=True)
                self.assertEqual(second["updated_at"], "2 Desember 2026, 02:30 WIB")
                self.assertEqual(dest.stat().st_mtime_ns, first_mtime)
                meta_saved = json.loads(dest.with_name("meta.json").read_text(encoding="utf-8"))
                self.assertEqual(meta_saved["updated_at"], "2 Desember 2026, 02:30 WIB")

    def test_fetch_and_save_rejects_below_min_records(self) -> None:
        events_api = {
            "status": 200,
            "error": False,
            "data": [{"event_id": "ev-1", "nama_event": "Seleksi CASN Nasional 2026"}],
        }
        empty_spf_api = {"status": 200, "error": False, "data": []}

        def fake_urlopen(req, timeout=60):
            url = req.full_url if hasattr(req, "full_url") else str(req)
            body = events_api if url.endswith("/portal/api/event") else empty_spf_api
            mock_resp = MagicMock()
            mock_resp.read.return_value = json.dumps(body).encode("utf-8")
            mock_resp.__enter__.return_value = mock_resp
            mock_resp.__exit__.return_value = False
            return mock_resp

        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir) / "formasi.json"
            with patch("urllib.request.urlopen", side_effect=fake_urlopen):
                with self.assertRaises(RuntimeError):
                    fetch_data.fetch_and_save(dest, retries=1, min_records=1)

    def test_read_local_formasi_prefers_payload_updated_at(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            data_file = Path(tmpdir) / "formasi.json"
            data_file.write_text(
                json.dumps({"updated_at": "30 November 2026, 00:00 WIB", "data": [{"id": "x"}]}),
                encoding="utf-8",
            )
            with patch.object(server, "DATA_FILE", data_file), patch.object(
                server, "META_FILE", Path(tmpdir) / "missing_meta.json"
            ), patch.object(
                server, "LOGOS_FILE", Path(tmpdir) / "missing_logos.json"
            ):
                result = server.read_local_formasi()
                self.assertEqual(result["updated_at"], "30 November 2026, 00:00 WIB")
                self.assertEqual(result["count"], 1)


if __name__ == "__main__":
    unittest.main()
