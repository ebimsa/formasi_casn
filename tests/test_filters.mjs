import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

function loadIndexScript() {
  const html = fs.readFileSync(path.resolve("index.html"), "utf8");
  const match = html.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(match, "Inline <script> tag must exist in index.html");
  // Strip trailing auto-execution loadFormasi() so tests control state
  const scriptBody = match[1].replace(/\n\s*loadFormasi\(\);\s*$/, "\n");

  const makeEl = () => ({
    value: "",
    innerHTML: "",
    textContent: "",
    style: {},
    classList: { add() {}, remove() {}, toggle() { return false; } },
    addEventListener() {},
    querySelector() { return null; },
  });

  const elements = new Map();
  const getEl = (id) => {
    if (!elements.has(id)) {
      const el = makeEl();
      if (id === "sortSelect") el.value = "jumlah_desc";
      elements.set(id, el);
    }
    return elements.get(id);
  };

  const storage = new Map();
  const context = {
    console,
    setTimeout,
    clearTimeout,
    URLSearchParams,
    localStorage: {
      getItem: (k) => (storage.has(k) ? storage.get(k) : null),
      setItem: (k, v) => storage.set(k, String(v)),
      removeItem: (k) => storage.delete(k),
    },
    fetch: async () => ({ ok: true, json: async () => ({ data: [] }) }),
    alert() {},
    window: { innerWidth: 1280, location: { search: "", pathname: "/", href: "http://localhost/" }, history: { replaceState() {} } },
    document: {
      getElementById: getEl,
      createElement: () => makeEl(),
      body: makeEl(),
    },
    Blob: class {},
    URL: { createObjectURL: () => "", revokeObjectURL() {} },
  };
  vm.createContext(context);
  vm.runInContext(
    scriptBody +
      "\nthis.__exports = { setPayloadCatalogs, normalizeRows, getRowRequirements, rowMatchesFilters, computeOptionCounts, applyFiltersAndSort, renderFilters, renderActiveChips, renderCards, renderDetail, restoreFilterState, saveFilterState, buildFilterQueryString, applyQueryString, computeFilteredStats, toggleSavedFormasi, toggleReqChecklist, setState: (s) => { if ('maxJurusan' in s) maxJurusan = s.maxJurusan; if ('strictEduMode' in s) strictEduMode = s.strictEduMode; if ('registrationStatusFilter' in s) registrationStatusFilter = s.registrationStatusFilter; if ('usiaSaya' in s) usiaSaya = s.usiaSaya; if ('minGaji' in s) minGaji = s.minGaji; if ('strFilter' in s) strFilter = s.strFilter; if ('disabilitasOnly' in s) disabilitasOnly = s.disabilitasOnly; if ('savedOnly' in s) savedOnly = s.savedOnly; if ('antiMentokOnly' in s) antiMentokOnly = s.antiMentokOnly; }, getState: () => ({ allRows, filteredRows, selectedFilters, collapsedGroups, maxJurusan, strictEduMode, registrationStatusFilter, usiaSaya, minGaji, strFilter, disabilitasOnly, savedOnly, savedIds, checkedReqKeys, antiMentokOnly }), setAllRows: (r) => { allRows = r; } };",
    context
  );
  return { api: context.__exports, elements };
}

const SAMPLE_GENERAL_20 = {
  id: "general-20",
  instansi: "Kementerian Hukum",
  nama_jabatan: "Analis Umum",
  lokasi_formasi: "Unit Utama",
  nama_event: "CPNS 2026",
  jenis_pengadaan: "CPNS",
  jenis_formasi: "LULUSAN TERBAIK",
  jumlah: 5,
  nama_pendidikan: [
    "S-1 ILMU INFORMATIKA",
    "S-1 MUSIK",
    "S-1 EKONOMI",
    "S-1 SASTRA INGGRIS",
    "S-1 MANAJEMEN",
    "S-1 SAINS KOMUNIKASI",
    "S-1 FARMASI",
    "S-1 KIMIA",
    "S-1 TEKNIK MESIN",
    "S-1 SENI MURNI",
    "S-1 DESAIN KOMUNIKASI VISUAL",
    "S-1 BAHASA INGGRIS",
    "S-1 HUKUM",
    "S-1 ILMU KOMPUTER",
    "S-1 STATISTIKA",
    "S-1 ILMU KOMUNIKASI",
    "S-1 BIOLOGI",
    "S-1 EKONOMI PEMBANGUNAN",
    "S-1 TEKNIK ELEKTRO",
    "S-1 DESAIN PRODUK INDUSTRI",
  ].join(" | "),
};

const SAMPLE_SPECIFIC_6_IT = {
  id: "specific-6-it",
  instansi: "Mahkamah Agung RI",
  nama_jabatan: "Pranata Komputer",
  lokasi_formasi: "PSTI - MAHKAMAH AGUNG RI",
  nama_event: "CPNS 2026",
  jenis_pengadaan: "CPNS",
  jenis_formasi: "UMUM",
  jumlah: 10,
  nama_pendidikan: [
    "S-1 SISTEM INFORMASI",
    "S-1 TEKNIK INFORMATIKA",
    "S-1 KOMPUTER",
    "S-1 ILMU KOMPUTER",
    "S-1 TEKNOLOGI INFORMASI",
    "S-1 INFORMATIKA",
  ].join(" | "),
};

const SAMPLE_NULL_EDU = {
  id: "null-edu",
  instansi: "Kementerian Sosial",
  nama_jabatan: "Guru Agama",
  lokasi_formasi: "Kab. Temanggung",
  nama_event: "PPPK Guru",
  jenis_pengadaan: "PPPK Guru",
  jenis_formasi: "UMUM",
  jumlah: 1,
  nama_pendidikan: null,
};

test("maxJurusan and strictEduMode filter out 20-major generalist and null-edu rows while keeping 6-major IT row", () => {
  const { api, elements } = loadIndexScript();
  const rows = api.normalizeRows([SAMPLE_GENERAL_20, SAMPLE_SPECIFIC_6_IT, SAMPLE_NULL_EDU]);
  api.setAllRows(rows);

  assert.equal(rows[0].pendidikan_count, 20);
  assert.equal(rows[1].pendidikan_count, 6);
  assert.equal(rows[2].pendidikan_count, 0);

  // Baseline: select S-1 ILMU KOMPUTER without specificity filter -> both 20-major and 6-major match
  api.getState().selectedFilters.pendidikan_list.add("S-1 ILMU KOMPUTER");
  api.applyFiltersAndSort();
  assert.deepEqual(
    api.getState().filteredRows.map((r) => r.id),
    ["specific-6-it", "general-20"]
  );

  // Max 6 majors -> only specific-6-it matches
  api.setState({ maxJurusan: 6 });
  api.applyFiltersAndSort();
  assert.deepEqual(
    api.getState().filteredRows.map((r) => r.id),
    ["specific-6-it"]
  );

  // Reset maxJurusan, enable strictEduMode with 6 IT majors checked -> only specific-6-it matches
  api.setState({ maxJurusan: null, strictEduMode: true });
  const pendSel = api.getState().selectedFilters.pendidikan_list;
  for (const m of [
    "S-1 SISTEM INFORMASI",
    "S-1 TEKNIK INFORMATIKA",
    "S-1 KOMPUTER",
    "S-1 TEKNOLOGI INFORMASI",
    "S-1 INFORMATIKA",
  ]) {
    pendSel.add(m);
  }
  api.applyFiltersAndSort();
  assert.deepEqual(
    api.getState().filteredRows.map((r) => r.id),
    ["specific-6-it"]
  );

  // Option counts for pendidikan_list still expose co-occurring majors when strictEduMode is active
  pendSel.clear();
  pendSel.add("S-1 SISTEM INFORMASI");
  const eduOptions = new Map(api.computeOptionCounts("pendidikan_list"));
  assert.ok(eduOptions.has("S-1 TEKNIK INFORMATIKA"));
  assert.ok(!eduOptions.has("(Tidak dicantumkan)"));

  // Active chips & card badges render expected markers
  api.setState({ maxJurusan: 6, strictEduMode: true });
  api.renderActiveChips();
  const chipsHtml = elements.get("activeChips").innerHTML;
  assert.match(chipsHtml, /Maks 6 jurusan/);
  assert.match(chipsHtml, /Sesuai jurusan saja/);

  api.setState({ maxJurusan: null, strictEduMode: false });
  pendSel.clear();
  api.renderFilters();
  const filterHtml = elements.get("filterContainer").innerHTML;
  assert.match(filterHtml, /data-max-preset="6"/);
  assert.match(filterHtml, /data-max-jurusan/);
  assert.match(filterHtml, /data-strict-edu/);

  api.applyFiltersAndSort();
  const cardHtml = elements.get("cardList").innerHTML;
  assert.match(cardHtml, /badge-edu-specific">6 jurusan/);
  assert.match(cardHtml, /badge-edu-general">20 jurusan/);
  assert.match(cardHtml, /Tanpa syarat jurusan/);
});

test("smoke test against real data/formasi.json dataset", () => {
  const { api } = loadIndexScript();
  const payload = JSON.parse(fs.readFileSync(path.resolve("data/formasi.json"), "utf8"));
  api.setPayloadCatalogs(payload);
  const rows = api.normalizeRows(payload.data);
  api.setAllRows(rows);

  api.getState().selectedFilters.pendidikan_list.add("S-1 TEKNIK INFORMATIKA");
  api.applyFiltersAndSort();
  const allMatches = api.getState().filteredRows.length;

  api.setState({ maxJurusan: 6 });
  api.applyFiltersAndSort();
  const specificMatches = api.getState().filteredRows.length;

  assert.ok(allMatches > specificMatches, "maxJurusan=6 should narrow generalist matches");
  assert.ok(specificMatches > 0, "maxJurusan=6 should still retain specific IT roles");
  assert.ok(
    api.getState().filteredRows.every((r) => r.pendidikan_count > 0 && r.pendidikan_count <= 6 && !r.is_semua_jurusan),
    "Every filtered row must have 1..6 specific majors and exclude SEMUA JURUSAN"
  );
});

test("SSCASN parity: registration status, injected STR/disabilitas reqs, and SEMUA JURUSAN behavior", () => {
  const { api, elements } = loadIndexScript();
  const payload = {
    req_catalog: [{ nama: "Pasfoto", mandatory: 1 }],
    jobdesc_catalog: ["Merawat pasien"],
    edu_catalog: ["D-IV SEMUA JURUSAN | S-1 SEMUA JURUSAN", "PROFESI NERS"],
    gp_catalog: ["Diploma IV | S-1/Sarjana", "Profesi"],
    data: [
      {
        id: "open-str",
        instansi: "Kementerian Kesehatan",
        nama_jabatan: "Perawat Ahli Pertama",
        nama_event: "Seleksi CASN Nasional 2026",
        jenis_pengadaan: "CPNS",
        jenis_formasi: "UMUM",
        jabatan_kode: "JF0010011",
        jumlah: 4,
        usia_min: 18,
        usia_max: 35,
        penghasilan_min: 6000000,
        penghasilan_max: 8000000,
        is_butuh_str: "1",
        is_disabilitas: "1",
        jobdesc_id: 0,
        edu_id: 1,
        gp_id: 1,
        req_ids: [0],
      },
      {
        id: "closed-semua",
        instansi: "Kementerian Sosial",
        nama_jabatan: "PENATA LAYANAN OPERASIONAL",
        nama_event: "Seleksi CASN Sekolah Rakyat 2026",
        jenis_pengadaan: "PPPK Teknis",
        jenis_formasi: "PENYANDANG DISABILITAS",
        jabatan_kode: "JP4291224",
        jumlah: 10,
        usia_min: 20,
        usia_max: 45,
        penghasilan_min: null,
        penghasilan_max: null,
        is_butuh_str: null,
        is_disabilitas: "1",
        jobdesc_id: null,
        edu_id: 0,
        gp_id: 0,
        req_ids: [0],
      },
    ],
  };

  api.setPayloadCatalogs(payload);
  const rows = api.normalizeRows(payload.data);
  api.setAllRows(rows);

  assert.equal(rows[0].jobdesc, "Merawat pasien");
  assert.equal(rows[0].nama_pendidikan, "PROFESI NERS");
  assert.equal(rows[0].is_registration_open, true);
  assert.equal(rows[1].is_registration_open, false);
  assert.equal(rows[1].is_semua_jurusan, true);

  // Injected STR requirement & Disabilitas requirements
  const reqs0 = api.getRowRequirements(rows[0]);
  assert.ok(reqs0.some((r) => /Surat Tanda Register \(STR\)/i.test(r.nama)));
  const reqs1 = api.getRowRequirements(rows[1]);
  assert.ok(reqs1.some((r) => /Surat Keterangan Disabilitas/i.test(r.nama)));
  assert.ok(reqs1.some((r) => /Link Video Disabilitas/i.test(r.nama)));

  // SEMUA JURUSAN excluded from maxJurusan=6
  api.setState({ maxJurusan: 6, registrationStatusFilter: "all" });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["open-str"]);

  // Card badges for SEMUA JURUSAN, STR, and closed status
  api.setState({ maxJurusan: null, registrationStatusFilter: "all" });
  api.applyFiltersAndSort();
  const cardHtml = elements.get("cardList").innerHTML;
  assert.match(cardHtml, /Semua jurusan/);
  assert.match(cardHtml, /Wajib STR/);
  assert.match(cardHtml, /Ramah Disabilitas/);
  assert.match(cardHtml, /Pendaftaran Selesai/);

  // Status filter open vs closed
  api.setState({ registrationStatusFilter: "open" });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["open-str"]);

  // Applicant filters: usiaSaya, minGaji, strFilter, disabilitasOnly, jenjang_list
  api.setState({ registrationStatusFilter: "all", usiaSaya: 40 });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["closed-semua"]);

  api.setState({ usiaSaya: null, minGaji: 7000000 });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["open-str"]);

  api.setState({ minGaji: null, strFilter: "no" });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["closed-semua"]);

  api.setState({ strFilter: "all", disabilitasOnly: true });
  api.applyFiltersAndSort();
  assert.equal(api.getState().filteredRows.length, 2);

  api.setState({ disabilitasOnly: false });
  api.getState().selectedFilters.jenjang_list.add("Profesi");
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["open-str"]);
});

test("decision tools: save/savedOnly, req checklist, restoreFilterState career_tier_label fix, URL query, stats", () => {
  const { api, elements } = loadIndexScript();
  const rows = api.normalizeRows([
    {
      ...SAMPLE_SPECIFIC_6_IT,
      nama_event: "Seleksi CASN Nasional 2026",
      group_pendidikan: "S-1/Sarjana",
      penghasilan_min: 7000000,
      penghasilan_max: 9000000,
      usia_min: 18,
      usia_max: 35,
      persyaratan: [{ nama: "Ijazah asli", mandatory: 1 }],
    },
    {
      ...SAMPLE_GENERAL_20,
      nama_event: "Seleksi CASN Nasional 2026",
      group_pendidikan: "S-1/Sarjana",
      penghasilan_min: 5000000,
      penghasilan_max: 6500000,
      usia_min: 18,
      usia_max: 30,
      persyaratan: [{ nama: "Ijazah asli", mandatory: 1 }],
    },
  ]);
  api.setAllRows(rows);

  // Save & savedOnly filter
  api.toggleSavedFormasi("specific-6-it");
  assert.equal(api.getState().savedIds.has("specific-6-it"), true);
  api.setState({ savedOnly: true });
  api.applyFiltersAndSort();
  assert.deepEqual(api.getState().filteredRows.map((r) => r.id), ["specific-6-it"]);

  // Checklist persistence in detail view
  api.toggleReqChecklist("Ijazah asli");
  api.renderDetail("specific-6-it");
  assert.match(elements.get("detailPanel").innerHTML, /1 \/ 1 berkas siap/);

  // restoreFilterState opens career_tier_label (not stale career_tier)
  api.setState({ savedOnly: false, antiMentokOnly: true });
  api.saveFilterState();
  api.getState().collapsedGroups.career_tier_label = true;
  api.restoreFilterState();
  assert.equal(api.getState().collapsedGroups.career_tier_label, false);

  // URL query round-trip
  api.setState({ usiaSaya: 28, minGaji: 7000000, registrationStatusFilter: "open" });
  const qs = api.buildFilterQueryString();
  assert.match(qs, /usia=28/);
  assert.match(qs, /gaji=7000000/);

  api.setState({ usiaSaya: null, minGaji: null, registrationStatusFilter: "all" });
  api.applyQueryString("?" + qs);
  assert.equal(api.getState().usiaSaya, 28);
  assert.equal(api.getState().minGaji, 7000000);
  assert.equal(api.getState().registrationStatusFilter, "open");

  // Dynamic stats calculation
  const stats = api.computeFilteredStats(rows);
  assert.equal(stats.totalFormasi, 2);
  assert.equal(stats.totalKebutuhan, 15);
  assert.equal(stats.openCount, 2);
  assert.ok(stats.topInstansi.length === 2);
});
