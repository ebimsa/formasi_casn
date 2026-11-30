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

  const context = {
    console,
    setTimeout,
    clearTimeout,
    fetch: async () => ({ ok: true, json: async () => ({ data: [] }) }),
    alert() {},
    window: { innerWidth: 1280 },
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
      "\nthis.__exports = { normalizeRows, rowMatchesFilters, computeOptionCounts, applyFiltersAndSort, renderFilters, renderActiveChips, renderCards, setState: (s) => { if ('maxJurusan' in s) maxJurusan = s.maxJurusan; if ('strictEduMode' in s) strictEduMode = s.strictEduMode; }, getState: () => ({ allRows, filteredRows, selectedFilters, maxJurusan, strictEduMode }), setAllRows: (r) => { allRows = r; } };",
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
  assert.match(chipsHtml, /Maks\. Jurusan: ≤ 6/);
  assert.match(chipsHtml, /Mode Pendidikan: Ketat/);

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
    api.getState().filteredRows.every((r) => r.pendidikan_count > 0 && r.pendidikan_count <= 6),
    "Every filtered row must have 1..6 majors"
  );
});
