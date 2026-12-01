"""Local HTTP server for the SSCASN Formasi Explorer UI."""

from __future__ import annotations

import json
import mimetypes
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from fetch_data import fetch_and_save, format_wib_timestamp

ROOT_DIR = Path(__file__).resolve().parent
DATA_FILE = ROOT_DIR / "data" / "formasi.json"
META_FILE = ROOT_DIR / "data" / "meta.json"
LOGOS_FILE = ROOT_DIR / "data" / "logos.json"
CAREER_PATHS_FILE = ROOT_DIR / "data" / "career_paths.json"
LOGOS_DIR = ROOT_DIR / "assets" / "logos"
INDEX_FILE = ROOT_DIR / "index.html"


DEFAULT_META_FILE = ROOT_DIR / "data" / "meta.json"


def read_logos() -> dict[str, str]:
    """Load local agency logo path mapping if available."""
    if LOGOS_FILE.exists():
        return json.loads(LOGOS_FILE.read_text(encoding="utf-8"))
    return {}


def read_local_formasi() -> dict:
    """Load cached formasi JSON from disk, fetching if missing."""
    if not DATA_FILE.exists():
        fetch_and_save(DATA_FILE)
    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    meta_file = META_FILE if META_FILE != DEFAULT_META_FILE else DATA_FILE.with_name("meta.json")
    meta_data: dict = {}
    if meta_file.exists():
        try:
            loaded_meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if isinstance(loaded_meta, dict):
                meta_data = loaded_meta
        except (OSError, ValueError):
            meta_data = {}
    updated_at = meta_data.get("updated_at") or payload.get("updated_at")
    if not updated_at:
        mtime_dt = datetime.fromtimestamp(DATA_FILE.stat().st_mtime).astimezone()
        updated_at, _ = format_wib_timestamp(mtime_dt)
    return {
        "updated_at": updated_at,
        "count": len(payload.get("data", [])),
        "req_catalog": payload.get("req_catalog", []),
        "jobdesc_catalog": payload.get("jobdesc_catalog", []),
        "edu_catalog": payload.get("edu_catalog", []),
        "gp_catalog": payload.get("gp_catalog", []),
        "changes": meta_data.get("changes"),
        "data": payload.get("data", []),
        "logos": read_logos(),
    }


class FormasiHandler(BaseHTTPRequestHandler):
    """Serve the single-page UI and local JSON/refresh endpoints."""

    def _send_json(self, body: dict, status: int = HTTPStatus.OK) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        content = path.read_bytes()
        mime, _ = mimetypes.guess_type(str(path))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type = f"{content_type}; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send_file(INDEX_FILE)
            return
        if parsed.path == "/assets/logo.png":
            self._send_file(ROOT_DIR / "assets" / "logo.png")
            return
        if parsed.path == "/data/formasi.json":
            self._send_file(DATA_FILE)
            return
        if parsed.path == "/data/meta.json":
            self._send_file(DATA_FILE.with_name("meta.json"))
            return
        if parsed.path == "/data/logos.json":
            self._send_file(LOGOS_FILE)
            return
        if parsed.path == "/data/career_paths.json":
            self._send_file(CAREER_PATHS_FILE)
            return
        if parsed.path.startswith("/assets/"):
            rel_path = parsed.path.lstrip("/")
            target = (ROOT_DIR / rel_path).resolve()
            assets_root = (ROOT_DIR / "assets").resolve()
            if target.is_relative_to(assets_root):
                self._send_file(target)
                return
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return
        if parsed.path == "/api/formasi":
            try:
                self._send_json(read_local_formasi())
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/refresh":
            try:
                fetch_and_save(DATA_FILE)
                self._send_json(read_local_formasi())
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_GATEWAY)
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def main(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), FormasiHandler)
    print(f"SSCASN Formasi Explorer running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
