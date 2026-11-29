"""Download agency logo assets from SSCASN and save mapping to data/logos.json."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

AGENCY_LOGOS = {
    "Badan Gizi Nasional": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_gizi_nasional_bgn.webp",
    "Badan Pemeriksa Keuangan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_pemeriksa_keuangan_bpk.webp",
    "Badan Pengawasan Keuangan dan Pembangunan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_pengawasan_keuangan_dan_pembangunan_bpkp.webp",
    "Badan Siber dan Sandi Negara": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_siber_dan_sandi_negara_bssn.webp",
    "Kejaksaan Republik Indonesia": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kejaksaan_agung_kejagung.webp",
    "Kementerian Hak Asasi Manusia": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_hak_asasi_manusia_kemenham.webp",
    "Kementerian Hukum": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_hukum_kemenkum.webp",
    "Kementerian Kehutanan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kehutanan_kemenhut.webp",
    "Kementerian Kelautan dan Perikanan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kelautan_dan_perikanan_kkp.webp",
    "Kementerian Koperasi": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_koperasi_kemenkop.webp",
    "Kepolisian Negara": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kepolisian_negara_republik_indonesia_polri.webp",
    "Mahkamah Agung RI": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_mahkamah_agung_ma.webp",
    "Kementerian Sosial": "https://sscasn.bkn.go.id/assets/logo/logo_kemensos.webp",
}


def download_logos(root: Path, retries: int = 3, timeout: int = 30) -> dict[str, str]:
    out_dir = root / "assets" / "logos"
    out_dir.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}

    for name, url in AGENCY_LOGOS.items():
        fname = url.rsplit("/", 1)[-1]
        dest = out_dir / fname
        if not dest.exists() or dest.stat().st_size == 0:
            last_err: Exception | None = None
            for attempt in range(1, retries + 1):
                try:
                    req = urllib.request.Request(
                        url,
                        headers={"User-Agent": "Mozilla/5.0", "Referer": "https://sscasn.bkn.go.id/"},
                    )
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        dest.write_bytes(resp.read())
                    last_err = None
                    break
                except (urllib.error.URLError, TimeoutError) as exc:
                    last_err = exc
                    time.sleep(attempt)
            if last_err is not None:
                raise RuntimeError(f"Failed downloading {name}: {last_err}")

        mapping[name] = f"/assets/logos/{fname}"
        print(f"OK: {name} -> {fname} ({dest.stat().st_size} bytes)")

    map_path = root / "data" / "logos.json"
    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    return mapping


if __name__ == "__main__":
    download_logos(Path(__file__).resolve().parent)
