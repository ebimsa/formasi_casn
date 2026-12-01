"""End-to-end HTTP server tests for server.py endpoints and static assets."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import server


class ServerE2ETests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        tmp_path = Path(self.tmpdir.name)
        self.data_file = tmp_path / "formasi.json"
        self.logos_file = tmp_path / "logos.json"

        self.sample_payload = {
            "status": 200,
            "updated_at": "30 November 2026, 08:18 WIB",
            "fetched_at_iso": "2026-11-30T08:18:00+07:00",
            "data": [
                {
                    "id": "e2e-1",
                    "instansi": "Mahkamah Agung RI",
                    "nama_jabatan": "Pranata Komputer",
                    "lokasi_formasi": "PSTI - MAHKAMAH AGUNG RI",
                    "nama_event": "CPNS 2026",
                    "jenis_pengadaan": "CPNS",
                    "jenis_formasi": "UMUM",
                    "nama_pendidikan": "S-1 SISTEM INFORMASI | S-1 TEKNIK INFORMATIKA",
                    "jumlah": 4,
                    "persyaratan": [],
                }
            ],
        }
        self.data_file.write_text(json.dumps(self.sample_payload), encoding="utf-8")
        self.logos_file.write_text(
            json.dumps({"Mahkamah Agung RI": "/assets/logos/logo_mahkamah_agung_ma.webp"}),
            encoding="utf-8",
        )

        self.patches = [
            patch.object(server, "DATA_FILE", self.data_file),
            patch.object(server, "LOGOS_FILE", self.logos_file),
        ]
        for p in self.patches:
            p.start()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.FormasiHandler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        for p in reversed(self.patches):
            p.stop()
        self.tmpdir.cleanup()

    def _url(self, path: str) -> str:
        return f"http://127.0.0.1:{self.port}{path}"

    def test_index_and_static_data_endpoints(self) -> None:
        with urllib.request.urlopen(self._url("/"), timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("text/html", resp.headers.get("Content-Type", ""))
            html = resp.read().decode("utf-8")
            self.assertIn("data-max-preset", html)
            self.assertIn("data-strict-edu", html)
            self.assertIn("btnOpenCompare", html)
            self.assertIn("btnOpenStats", html)
            self.assertIn("data-status-filter", html)

        with urllib.request.urlopen(self._url("/data/formasi.json"), timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(body["updated_at"], "30 November 2026, 08:18 WIB")
            self.assertEqual(len(body["data"]), 1)

        with urllib.request.urlopen(self._url("/data/career_paths.json"), timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            career_cfg = json.loads(resp.read().decode("utf-8"))
            self.assertIn("tiers", career_cfg)
            self.assertIn("special_roles", career_cfg)
            self.assertIn("unit_rules", career_cfg)

        with urllib.request.urlopen(self._url("/api/formasi"), timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(body["count"], 1)
            self.assertEqual(body["updated_at"], "30 November 2026, 08:18 WIB")
            self.assertIn("Mahkamah Agung RI", body["logos"])

    def test_assets_and_path_traversal_protection(self) -> None:
        with urllib.request.urlopen(self._url("/assets/logo.png"), timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertGreater(len(resp.read()), 0)

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self._url("/assets/../server.py"), timeout=5)
        self.assertIn(ctx.exception.code, (403, 404))

    def test_post_refresh_updates_data_and_returns_latest_payload(self) -> None:
        def fake_fetch(dest: Path) -> dict:
            refreshed = {
                "status": 200,
                "updated_at": "30 November 2026, 23:59 WIB",
                "data": [
                    *self.sample_payload["data"],
                    {
                        "id": "e2e-2",
                        "instansi": "Kementerian Hukum",
                        "nama_jabatan": "Analis",
                        "lokasi_formasi": "Jakarta",
                        "nama_event": "CPNS 2026",
                        "jenis_pengadaan": "CPNS",
                        "jenis_formasi": "UMUM",
                        "nama_pendidikan": "S-1 HUKUM",
                        "jumlah": 2,
                    },
                ],
            }
            dest.write_text(json.dumps(refreshed), encoding="utf-8")
            return refreshed

        with patch.object(server, "fetch_and_save", side_effect=fake_fetch):
            req = urllib.request.Request(self._url("/api/refresh"), data=b"", method="POST")
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["count"], 2)
                self.assertEqual(body["updated_at"], "30 November 2026, 23:59 WIB")


if __name__ == "__main__":
    unittest.main()
