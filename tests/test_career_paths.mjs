import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

function loadIndexWithCareerConfig() {
  const html = fs.readFileSync(path.resolve("index.html"), "utf8");
  const match = html.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(match, "Inline <script> tag must exist in index.html");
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
      "\nthis.__exports = { setCareerConfig, setPayloadCatalogs, normalizeRows, applyFiltersAndSort, renderFilters, renderActiveChips, renderDetail, setState: (s) => { if ('antiMentokOnly' in s) antiMentokOnly = s.antiMentokOnly; if ('maxJurusan' in s) maxJurusan = s.maxJurusan; }, getState: () => ({ allRows, filteredRows, selectedFilters, antiMentokOnly }), setAllRows: (r) => { allRows = r; } };",
    context
  );

  const careerCfg = JSON.parse(fs.readFileSync(path.resolve("data/career_paths.json"), "utf8"));
  context.__exports.setCareerConfig(careerCfg);
  return { api: context.__exports, elements };
}

test("all real formasi records classify cleanly with valid career tiers and unit levels", () => {
  const { api } = loadIndexWithCareerConfig();
  const payload = JSON.parse(fs.readFileSync(path.resolve("data/formasi.json"), "utf8"));
  api.setPayloadCatalogs(payload);
  const rows = api.normalizeRows(payload.data);

  const validTiers = new Set(["pejabat_tinggi", "jf_ahli_panjang", "jp_kader", "terbatas_mentok"]);
  const validUnits = new Set(["Kantor Pusat", "Daerah atau UPT"]);

  for (const r of rows) {
    assert.ok(validTiers.has(r.career_tier_key), `Invalid tier for ${r.nama_jabatan}: ${r.career_tier_key}`);
    assert.ok(validUnits.has(r.unit_level), `Invalid unit_level for ${r.lokasi_formasi}: ${r.unit_level}`);
    assert.ok(Array.isArray(r.career_ladder) && r.career_ladder.length >= 3, `Missing ladder for ${r.nama_jabatan}`);
    assert.ok(r.career_ceiling_grade, `Missing ceiling for ${r.nama_jabatan}`);
    assert.ok(r.career_target_head, `Missing target_head for ${r.nama_jabatan}`);
    assert.ok(r.career_regulation, `Missing regulation for ${r.nama_jabatan}`);
  }

  const byJab = new Map();
  for (const r of rows) {
    if (!byJab.has(r.nama_jabatan)) byJab.set(r.nama_jabatan, r);
  }

  assert.equal(byJab.get("ANALIS PERKARA PERADILAN").career_tier_key, "pejabat_tinggi");
  assert.match(byJab.get("ANALIS PERKARA PERADILAN").career_target_head, /Hakim/);

  assert.equal(byJab.get("Jaksa Ahli Pertama").career_tier_key, "pejabat_tinggi");
  assert.match(byJab.get("Jaksa Ahli Pertama").career_ceiling_grade, /IV\/e/);

  assert.equal(byJab.get("Diplomat Ahli Pertama").career_tier_key, "pejabat_tinggi");
  assert.equal(byJab.get("Diplomat Ahli Pertama").unit_level, "Kantor Pusat");

  assert.equal(byJab.get("Pranata Komputer Ahli Pertama").career_tier_key, "pejabat_tinggi");
  assert.match(byJab.get("Pranata Komputer Ahli Pertama").career_ceiling_grade, /IV\/e/);

  // Regulatory Madya ceilings (no Ahli Utama)
  assert.match(byJab.get("Analis Pengelolaan Keuangan APBN Ahli Pertama").career_ceiling_grade, /IV\/c/);
  assert.match(byJab.get("Penata Kanselerai Ahli Pertama").career_ceiling_grade, /IV\/c/);
  assert.match(byJab.get("Pranata Informasi Diplomatik Ahli Pertama").career_ceiling_grade, /IV\/c/);

  // Skill-only / Terampil / Pemula
  assert.equal(byJab.get("Manggala Agni Pemula").career_tier_key, "terbatas_mentok");
  assert.match(byJab.get("Manggala Agni Pemula").career_ceiling_grade, /III\/d/);
  assert.equal(byJab.get("Pranata Komputer Terampil").career_tier_key, "terbatas_mentok");

  // JP Kader vs JP Operasional
  assert.equal(byJab.get("PENELAAH TEKNIS KEBIJAKAN").career_tier_key, "jp_kader");
  assert.equal(byJab.get("PENATA KELOLA PEMERINTAHAN").career_tier_key, "jp_kader");
  assert.equal(byJab.get("PENATA KELOLA SISTEM DAN TEKNOLOGI INFORMASI").career_tier_key, "jp_kader");
  assert.equal(byJab.get("KELASI KAPAL KELAS III").career_tier_key, "terbatas_mentok");
  assert.equal(byJab.get("PENGADMINISTRASI PERKANTORAN").career_tier_key, "terbatas_mentok");
});

test("antiMentokOnly + maxJurusan + renderDetail career roadmap integration", () => {
  const { api, elements } = loadIndexWithCareerConfig();
  const payload = JSON.parse(fs.readFileSync(path.resolve("data/formasi.json"), "utf8"));
  api.setPayloadCatalogs(payload);
  const rows = api.normalizeRows(payload.data);
  api.setAllRows(rows);

  api.setState({ antiMentokOnly: true, maxJurusan: 6 });
  api.getState().selectedFilters.pendidikan_list.add("S-1 TEKNIK INFORMATIKA");
  api.applyFiltersAndSort();

  const filtered = api.getState().filteredRows;
  assert.ok(filtered.length > 0);
  assert.ok(filtered.every((r) => r.career_is_anti_mentok === true));
  assert.ok(filtered.every((r) => r.pendidikan_count > 0 && r.pendidikan_count <= 6));

  api.renderActiveChips();
  assert.match(elements.get("activeChips").innerHTML, /Hanya karir panjang/);

  api.renderDetail(filtered[0].id);
  const detailHtml = elements.get("detailPanel").innerHTML;
  assert.match(detailHtml, /Prospek Jenjang Karir/);
  assert.match(detailHtml, /Peluang Jadi Kepala atau Pejabat/);
  assert.match(detailHtml, /Dasar Aturan:/);
});
