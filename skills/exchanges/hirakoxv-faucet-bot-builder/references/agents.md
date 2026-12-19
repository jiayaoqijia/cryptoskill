# Kompatibilitas semua coding agent

Skill ini mengikuti format **Agent Skills** (`SKILL.md` + folder pendukung),
jadi satu folder yang sama dipakai semua agent yang membaca `SKILL.md`. Yang
berbeda antar-agent cuma dua hal: **tempat install** dan **cara agent bertanya
pilihan ke user**. Keduanya dirangkum di sini.

## 1. Tempat install

Nama folder harus tetap `faucet-bot-builder` (sama dengan `name` di frontmatter
`SKILL.md`). Salin **seluruh folder** — script dan references dicari relatif
terhadap `SKILL.md`.

```bash
# SKILL = lokasi folder skill ini (Termux: /storage/emulated/0/faucet-bot-builder)
install_skill() { mkdir -p "$1" && rm -rf "$1/faucet-bot-builder" && cp -r "$SKILL" "$1/faucet-bot-builder"; }

install_skill ~/.config/opencode/skills     # OpenCode (global)
install_skill ~/.claude/skills              # Claude Code (personal)
install_skill ~/.agents/skills              # universal: Codex, Cursor, Gemini CLI, Cline, Copilot, OpenHands, Amp
install_skill ~/.gemini/skills              # Gemini CLI
install_skill ~/.copilot/skills             # GitHub Copilot
install_skill ~/.cursor/skills              # Cursor
install_skill ~/.codeium/windsurf/skills    # Windsurf
# project-scoped: <repo>/.opencode/skills | .claude/skills | .agents/skills | .cursor/skills | .github/skills | .windsurf/skills
```

| Agent | Global | Project | Catatan |
| --- | --- | --- | --- |
| OpenCode | `~/.config/opencode/skills/` | `.opencode/skills/` | juga memindai `.claude/skills/` & `.agents/skills/` untuk kompatibilitas |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` | plugin juga bisa membawa skill |
| Codex CLI / IDE / app | `~/.agents/skills/` | `.agents/skills/` | versi lama: `~/.codex/skills/`, `.codex/skills/`; panggil eksplisit `$faucet-bot-builder` atau `/skills` |
| Cursor | `~/.cursor/skills/`, `~/.agents/skills/` | `.cursor/skills/`, `.agents/skills/` | juga memindai `.claude/skills/`, `.codex/skills/` |
| Gemini CLI | `~/.gemini/skills/`, `~/.agents/skills/` | `.gemini/skills/`, `.agents/skills/` | — |
| GitHub Copilot (VS Code/CLI) | `~/.copilot/skills/`, `~/.agents/skills/` | `.github/skills/`, `.agents/skills/`, `.claude/skills/` | — |
| Windsurf | `~/.codeium/windsurf/skills/` | `.windsurf/skills/` | — |
| Cline | `~/.agents/skills/` | `.agents/skills/` | juga membaca `.claude/skills/`; di versi lama mungkin perlu flag experimental |
| OpenHands | `~/.agents/skills/` | `.agents/skills/` | path lama `.openhands/skills/` masih jalan |
| Amp | `~/.agents/skills/`, `~/.claude/skills/` | `.agents/skills/`, `.claude/skills/` | — |
| Roo Code / Kilo Code | via `.agents/skills/` atau `npx skills add` bila versimu mendukung | — | kalau tidak terbaca: taruh instruksi di `.roo/rules/` / `.kilocode/rules/` |
| Aider | tidak ada folder skill | — | `aider --read "$SKILL/SKILL.md"` atau tambah baris di `CONVENTIONS.md` |
| Agent lain | — | — | `npx skills add <path>` (Vercel skills CLI) atau salin ke `.agents/skills/`; kalau tetap tidak terbaca, pakai cara "AGENTS.md" di bawah |

> Dukungan Agent Skills bertambah cepat dan nama path bisa berbeda antar versi.
> Kalau skill tidak muncul di daftar agent, cek dokumentasi/perintah `/skills`
> agent tersebut, lalu pakai fallback **AGENTS.md** atau sebut path `SKILL.md`
> langsung di prompt. Semua fitur skill tetap jalan tanpa mekanisme discovery.

Setelah install atau edit skill, **restart agent/sesi** (OpenCode butuh restart
server/sesi) sebelum perubahan terlihat di daftar skill.

### Agent yang belum membaca `SKILL.md`

Tambahkan ke file instruksi agent (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
`.cursor/rules/faucet.mdc`, `.clinerules`, `.roo/rules/`, `.kilocode/rules/`,
`CONVENTIONS.md` — pilih yang dibaca agent-mu):

```md
## Bot faucet / PTC
Untuk tugas bot faucet, baca dan ikuti `<PATH-SKILL>/SKILL.md` (skill
`faucet-bot-builder`). Wajib: sebelum menulis kode, tawarkan 8 pilihan solver
dari `references/solver-choice.md` (termasuk Custom dan Lokal saja) dan tunggu
jawaban user.
```

Atau di chat, cukup: *"baca `<PATH-SKILL>/SKILL.md` lalu buat bot faucet untuk
https://site.com"*.

## 2. Cara agent menawarkan pilihan solver

Semua agent wajib memakai urutan opsi yang sama dari
`references/solver-choice.md` (1 HiraxGate · 2 2Captcha · 3 CapSolver ·
4 CapMonster Cloud · 5 Anti-Captcha · 6 YesCaptcha · 7 Custom · 8 Lokal saja).
Pilih mekanisme terbaik yang tersedia di agent-mu:

| Mekanisme | Agent | Cara pakai |
| --- | --- | --- |
| Tool pilihan terstruktur | OpenCode (`question`), Claude Code (`AskUserQuestion`), Cline / Roo Code / Kilo Code (`ask_followup_question` dengan opsi) | kirim opsi 1–8 (label + deskripsi) sebagai pilihan; user bisa memilih atau mengetik jawaban sendiri (Custom URL / nomor) |
| Menu bernomor teks | Codex CLI, Cursor, Gemini CLI, GitHub Copilot, Windsurf, OpenHands, Amp, Aider, agent tanpa tool pilihan | kirim daftar 1–8 di chat, berhenti, tunggu user membalas nomor/nama/URL; jangan lanjut sebelum dijawab |
| Picker terminal | semua agent (user di terminal) | user menjalankan `python3 <PATH-SKILL>/templates/solver_setup.py`; agent membaca blok config yang dicetak (key disamarkan) atau memakai `ask_solver()` di bot |

Aturan lintas-agent:

1. **Tool pilihan dibatasi jumlah opsi** (Claude Code: 2–4 opsi per pertanyaan,
   maks 4 pertanyaan; "Other" otomatis untuk isian bebas) → tanyakan dua tahap:
   tahap 1 opsi 1–4, tahap 2 opsi 5–8 bila tidak ada yang cocok, atau tampilkan
   menu bernomor teks. Jangan hilangkan Custom / Lokal saja.
2. **Key bukan opsi.** Tool pilihan hanya untuk provider. Setelah user memilih,
   minta API key (dan URL untuk Custom) sebagai isian terpisah — di chat atau
   lewat `getpass` pada picker terminal. Jangan menggemakan key di ringkasan.
3. **Mode non-interaktif / batch** (agent tidak bisa menunggu input di tengah
   tugas): selesaikan recon, lalu berhenti dan tulis pertanyaan pilihan 1–8
   sebagai hasil akhir, minta user membalas. Kalau user tidak bisa menjawab di
   chat, arahkan ke picker terminal. Jangan pernah mengarang pilihan user.
4. **Bahasa pertanyaan: Indonesia**, memakai template di
   `references/solver-choice.md`.
5. **Jangan menyebut nama tool spesifik agent lain** di output ke user; cukup
   tampilkan pertanyaannya.

## 3. Menjalankan picker di terminal (fallback universal)

```bash
python3 <PATH-SKILL>/templates/solver_setup.py              # kotak PILIH SOLVER 1–8, cek key/saldo
python3 <PATH-SKILL>/templates/solver_setup.py --no-check   # tanpa cek ke provider
python3 <PATH-SKILL>/templates/solver_setup.py --current capsolver
```

Butuh TTY (terminal interaktif). Script mencetak blok config dengan API key
disamarkan; di dalam bot, `ask_solver()` yang sama dipakai untuk first run dan
menu **Pengaturan → Ganti solver** lalu disimpan lewat `apply_solver(cfg, values)`.
