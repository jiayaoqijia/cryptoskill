# Pilihan solver — wajib tanya user dulu

Sebelum menulis kode bot (atau saat user minta ganti solver), agent **harus
menawarkan pilihan provider solver ke user** — persis seperti fitur pilihan
(`question` / `AskUserQuestion` / menu bernomor) yang dimiliki agent. Jangan
pernah diam-diam memilih satu provider untuk user.

Pilihan yang ditawarkan selalu sama (8 opsi, urutan tetap):

| # | Opsi | `solver_provider` | Yang diminta setelah dipilih |
| --- | --- | --- | --- |
| 1 | **HiraxGate** (default) | `hiraxgate` | API key Hirax Solver |
| 2 | **2Captcha** | `2captcha` | API key 32 hex |
| 3 | **CapSolver** | `capsolver` | API key `CAP-...` |
| 4 | **CapMonster Cloud** | `capmonster` | API key |
| 5 | **Anti-Captcha** | `anticaptcha` | API key |
| 6 | **YesCaptcha** | `yescaptcha` | clientKey |
| 7 | **Custom / self-hosted** | `custom` | URL endpoint + API key (+ bentuk API bila probe ambigu) |
| 8 | **Lokal saja (tanpa solver)** | `none` | — (hanya captcha lokal: rotation/emoji) |

## Kapan bertanya

**Tanya** bila:

- Membuat bot baru dan prompt user **tidak** sudah menyebut solver (nama
  provider + key, atau website + key). Contoh "buat bot untuk https://site.com"
  → tanya.
- Config bot belum punya `solver_provider` / `solver_web` (kosong) — first run.
- User minta mengganti solver.

**Jangan tanya ulang** bila:

- User sudah menyebut solver di prompt, mis. *"pakai https://capsolver.com key
  CAP-xxxx"* atau *"pakai 2captcha"* → pakai itu, cukup konfirmasi satu baris.
- Config sudah berisi solver lengkap (provider/web + key) dan valid, dan user
  tidak minta ganti → tetap pakai, sebutkan solver yang terdeteksi di ringkasan.
- User memilih **Lokal saja** → jangan tawari solver berbayar lagi di sesi itu
  kecuali user membuka topiknya.

## Urutan gate (agent)

1. **Recon read-only dulu** (baca bundle / `references/recon.md`) supaya tahu
   captcha apa yang dipakai per aksi: Turnstile (+ `action`), hCaptcha,
   reCAPTCHA v2/v3 (+ `action`), emoji, rotation. Sebutkan ringkasannya di
   pertanyaan, mis. *"Situs ini butuh: Turnstile `[claim, ptc]`, hCaptcha
   `[login]`."*
2. **Tampilkan pilihan provider** memakai mekanisme pilihan milik agent
   (lihat tabel di `references/agents.md`), atau menu bernomor teks bila agent
   tidak punya tool pilihan terstruktur. Template ada di bawah.
3. **Setelah provider dipilih**, baru minta **API key** (dan **URL** untuk
   Custom) sebagai isian terpisah — key bukan pilihan, jangan dicampur ke
   daftar opsi. Jangan pernah mengulang key di jawaban akhir, log, atau script.
4. **Validasi** sebelum lanjut:

   ```bash
   # known provider / domain / URL
   python3 scripts/solver_client.py --web https://capsolver.com --key "$KEY" --check
   python3 scripts/solver_client.py --web https://solver.example.com --key "$KEY" --check   # custom → probe
   python3 scripts/solver_client.py --web https://solver.example.com --key "$KEY" --kind task --check
   ```

   atau di Python: `Solver.from_args(web, key)` lalu `s.check()`.
   Key bisa dikirim lewat env `SOLVER_API_KEY` supaya tidak tercatat di
   riwayat perintah.
5. **Tangani hasil validasi**:
   - `ok: True` + saldo → lanjut.
   - `ok: None` (HiraxGate tidak punya endpoint saldo) → boleh lanjut, catat
     bahwa key baru terbukti saat solve pertama berhasil.
   - `ok: False` (key salah / saldo habis / koneksi) → laporkan pesan mentah
     provider, jangan lanjut build dengan key rusak; tawarkan pilih ulang.
   - Custom: probe (`/createTask` `task:{}`, `/in.php`, `GET /turnstile`)
     menentukan bentuk API tanpa membuat task berbayar. Bila hasilnya 0 atau
     ambigu, tanya bentuk API: `task` (CapSolver/CapMonster-style) /
     `2captcha` (in.php/res.php) / `hiraxgate` (X-API-Key header). Simpan
     `solver_kind`.
6. **Simpan ke config bot** (lihat blok Config) dan pakai
   `Solver.from_config(cfg)` di bot. Bot wajib menyediakan pilihan yang sama
   saat first run dan di menu **Pengaturan → Ganti solver** memakai
   `templates/solver_setup.py`.

## Template pertanyaan (untuk tool pilihan / menu teks)

Judul pendek: `Solver` (atau `Solver captcha`). Pertanyaan:

> Situs ini butuh captcha: {ringkasan captcha per aksi}. Mau pakai solver
> provider mana? Pilih salah satu — setelah ini saya minta API key-nya (atau
> URL + key kalau Custom).

Opsi (label → deskripsi):

1. `HiraxGate (default)` → default, key dari dashboard Hirax Solver (hxsolver-production.up.railway.app)
2. `2Captcha` → 2captcha.com, API key 32 hex
3. `CapSolver` → capsolver.com, API key CAP-...
4. `CapMonster Cloud` → capmonster.cloud, API key
5. `Anti-Captcha` → anti-captcha.com, API key
6. `YesCaptcha` → yescaptcha.com, clientKey
7. `Custom / self-hosted` → URL endpoint + API key; bentuk API dideteksi otomatis
8. `Lokal saja (tanpa solver)` → tanpa solver berbayar; hanya rotation/emoji

Bila tool pilihan agent membatasi jumlah opsi (mis. Claude Code maksimal 4 opsi
per pertanyaan): tanyakan dua tahap dengan urutan yang sama (tahap 1: opsi 1–4;
tahap 2 bila tidak ada yang cocok: opsi 5–8), atau tampilkan menu bernomor
1–8 sebagai teks. **Jangan** menghilangkan opsi Custom atau Lokal saja.

Bila user memilih **Custom**, tanyakan:

> URL endpoint solver kamu? (mis. https://solver.example.com) — lalu API key-nya.

Lalu jalankan probe. Bila ambigu:

> Bentuk API endpoint belum terdeteksi. Pilih: [1] task (createTask/getTaskResult,
> CapSolver/CapMonster-style) · [2] 2captcha (in.php/res.php) · [3] hiraxgate
> (X-API-Key header, /hcaptcha /recaptcha /turnstile)

Bila user memilih **Lokal saja**: bot hanya mendukung captcha lokal
(rotation/emoji). Kalau situs butuh Turnstile/hCaptcha/reCAPTCHA, laporkan
blocker dan jangan pura-pura bisa solve.

## Config hasil

```json
// known provider (contoh CapSolver)
{"solver_provider": "capsolver", "solver_web": "https://capsolver.com",
 "solver_api_key": "CAP-xxxxxxxx", "solver_endpoint": "", "solver_kind": ""}

// custom (kind hasil probe atau pilihan user)
{"solver_provider": "custom", "solver_web": "https://solver.example.com",
 "solver_api_key": "key", "solver_endpoint": "https://solver.example.com",
 "solver_kind": "task"}

// lokal saja
{"solver_provider": "none", "solver_web": "", "solver_api_key": "",
 "solver_endpoint": "", "solver_kind": ""}
```

- Simpan di `<site>_config.json` (`0600`); key **tidak** ditulis ke script.
- `solver_web` saja sudah cukup untuk provider dikenal (`from_config` resolve
  domain → preset). `solver_endpoint` untuk mirror/reseller.
- `solver_provider: "none"` → `Solver.from_config(cfg)` sengaja melempar
  `SolverError`; kode bot harus cek dulu dan mematikan fitur captcha berbayar.

## Yang bot hasil build harus punya (runtime, bukan cuma saat build)

1. **First run**: kalau `solver_provider` belum ada di config dan situs butuh
   solver, panggil `ask_solver()` dari `templates/solver_setup.py` (kotak
   `PILIH SOLVER` 1–8, key via `getpass`) → `apply_solver(cfg, values)` → simpan.
2. **Menu Pengaturan** (settings): entri "Ganti solver" memanggil
   `ask_solver(current=cfg.get("solver_provider"))` lagi, plus "Ubah API key".
3. **SYSTEM STATUS**: tampilkan `solver_line(cfg)`.
4. **Mode `none`**: lewati semua panggilan solver; captcha lokal tetap jalan.
5. **Non-TTY**: jangan menggantung di `input()`; cetak cara pakai menu dan keluar.

Contoh integrasi ada di docstring `templates/solver_setup.py`. Jalankan
`python3 templates/solver_setup.py` di terminal untuk mencoba picker-nya.

## Larangan

- Memilih provider diam-diam tanpa bertanya saat user belum menentukan.
- Mengarang jawaban user atau melanjutkan build sebelum user memilih.
- Menulis API key ke script, log, commit, atau menuliskannya kembali di chat.
- Mengirim key ke provider/endpoint selain yang dipilih user.
- Menghilangkan opsi **Custom** atau **Lokal saja** dari daftar pilihan.
