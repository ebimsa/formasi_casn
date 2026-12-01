"""Download agency logo assets from SSCASN and save mapping to data/logos.json."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

AGENCY_LOGOS = {
    "Badan Gizi Nasional": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_gizi_nasional_bgn.webp",
    "Badan Intelijen Negara": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_intelijen_negara_bin.webp",
    "Badan Pemeriksa Keuangan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_pemeriksa_keuangan_bpk.webp",
    "Badan Pengawasan Keuangan dan Pembangunan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_pengawasan_keuangan_dan_pembangunan_bpkp.webp",
    "Badan Pusat Statistik": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_pusat_statistik_bps.webp",
    "Badan Siber dan Sandi Negara": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_badan_siber_dan_sandi_negara_bssn.webp",
    "Kejaksaan Republik Indonesia": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kejaksaan_agung_kejagung.webp",
    "Kementerian Agama": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_agama_kemenag.webp",
    "Kementerian Hak Asasi Manusia": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_hak_asasi_manusia_kemenham.webp",
    "Kementerian Hukum": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_hukum_kemenkum.webp",
    "Kementerian Imigrasi dan Pemasyarakatan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_imigrasi_dan_pemasyarakatan_kemenimipas.webp",
    "Kementerian Kehutanan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kehutanan_kemenhut.webp",
    "Kementerian Kelautan dan Perikanan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kelautan_dan_perikanan_kkp.webp",
    "Kementerian Kependudukan Dan Pembangunan Keluarga/Badan Kependudukan Dan Keluarga Berencana Nasional": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kependudukan_dan_pembangunan_keluarga_kemendukbangga.webp",
    "Kementerian Kesehatan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_kesehatan_kemenkes.webp",
    "Kementerian Keuangan": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_keuangan_kemenkeu.webp",
    "Kementerian Koperasi": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_koperasi_kemenkop.webp",
    "Kementerian Luar Negeri": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_luar_negeri_kemlu.webp",
    "Kementerian Pemuda dan Olahraga": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_pemuda_dan_olahraga_kemenpora.webp",
    "Kementerian Pendidikan Dasar dan Menengah": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_pendidikan_dasar_dan_menengah_kemendikdasmen.webp",
    "Kementerian Pendidikan Tinggi, Sains, dan Teknologi": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_pendidikan_tinggi_sains_dan_teknologi_kemdiktisaintek.webp",
    "Kementerian Pertanian": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kementerian_pertanian_kementan.webp",
    "Kepolisian Negara": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_kepolisian_negara_republik_indonesia_polri.webp",
    "Mahkamah Agung RI": "https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_mahkamah_agung_ma.webp",
    "Kementerian Sosial": "https://sscasn.bkn.go.id/assets/logo/logo_kemensos.webp",
}


def _fetch_bytes(url: str, retries: int = 3, timeout: int = 30) -> bytes | None:
    """Download URL bytes with retries; return None on 404 or persistent failure."""
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0", "Referer": "https://sscasn.bkn.go.id/"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            time.sleep(attempt)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(attempt)
    return None


def _candidate_urls_for_agency(name: str) -> list[str]:
    """Build plausible SSCASN logo URLs for newly added agencies."""
    import re

    parts = [p.strip() for p in name.split("/") if p.strip()]
    slugs: list[str] = []
    for part in parts:
        slug = re.sub(r"[^a-z0-9]+", "_", part.lower()).strip("_")
        if slug:
            slugs.append(slug)
            # Common Kementerian X -> kementerian_x_kemen<abbr>
            words = slug.split("_")
            if words[0] == "kementerian" and len(words) >= 2:
                slugs.append(f"{slug}_kemen{words[1][:3]}")
                slugs.append(f"{slug}_kemen{words[1][:4]}")
            # Acronym of all words (e.g. Badan Gizi Nasional -> bgn)
            abbr = "".join(w[0] for w in words if w not in {"dan", "di", "ke", "yang"})
            if len(abbr) >= 2:
                slugs.append(f"{slug}_{abbr}")
                slugs.append(abbr)

    urls: list[str] = []
    for slug in dict.fromkeys(slugs):
        urls.append(f"https://sscasn.bkn.go.id/assets/logo/casn_phtc_2026/logo_{slug}.webp")
        urls.append(f"https://sscasn.bkn.go.id/assets/logo/logo_{slug}.webp")
    return urls


def download_logos(root: Path, retries: int = 3, timeout: int = 30) -> dict[str, str]:
    out_dir = root / "assets" / "logos"
    out_dir.mkdir(parents=True, exist_ok=True)
    map_path = root / "data" / "logos.json"
    existing_mapping: dict[str, str] = {}
    if map_path.exists():
        try:
            existing_mapping = json.loads(map_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing_mapping = {}

    mapping: dict[str, str] = dict(existing_mapping)

    for name, url in AGENCY_LOGOS.items():
        fname = url.rsplit("/", 1)[-1]
        dest = out_dir / fname
        if not dest.exists() or dest.stat().st_size == 0:
            data = _fetch_bytes(url, retries=retries, timeout=timeout)
            if data is None:
                print(f"WARN: Failed downloading {name} from {url}")
                continue
            dest.write_bytes(data)

        mapping[name] = f"/assets/logos/{fname}"
        print(f"OK: {name} -> {fname} ({dest.stat().st_size} bytes)")

    formasi_path = root / "data" / "formasi.json"
    if formasi_path.exists():
        try:
            rows = json.loads(formasi_path.read_text(encoding="utf-8")).get("data", [])
            agencies = sorted({r.get("instansi", "") for r in rows if r.get("instansi")})
        except (OSError, ValueError):
            agencies = []

        for name in agencies:
            if name in mapping:
                local_file = root / mapping[name].lstrip("/")
                if local_file.exists() and local_file.stat().st_size > 0:
                    continue
            for url in _candidate_urls_for_agency(name):
                data = _fetch_bytes(url, retries=2, timeout=15)
                if data:
                    fname = url.rsplit("/", 1)[-1]
                    dest = out_dir / fname
                    dest.write_bytes(data)
                    mapping[name] = f"/assets/logos/{fname}"
                    print(f"NEW: {name} -> {fname} ({dest.stat().st_size} bytes)")
                    break
            else:
                print(f"MISS: No logo found yet for {name}")

    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    return mapping


if __name__ == "__main__":
    download_logos(Path(__file__).resolve().parent)
