# AI Office · Agent HQ 🧠🏢

3D ofis: 6 ta jamoa xonasi markazdagi **The Brain** (umumiy xotira) atrofida joylashgan.
Xonani bosing — kamera ichiga kiradi, jamoa paneli ochiladi, vazifa bering va agentlar
navbat bilan ishlaydi. Har bir natija Brain'ga yoziladi; keyingi vazifalar unga oid
eslatmalarni o'zi topib, agentlarga kontekst sifatida beradi — ofis hech narsani unutmaydi.

| Xona | Agentlar |
|---|---|
| **RES** Research | Query Planner → Web Scout (tool: butun internet) → Analyst → Fact Checker → Briefer |
| **DEV** Software Engineering | Architect → Coder → Code Reviewer → QA Tester → Tech Writer |
| **SMM** Social Media (Instagram, TikTok, YouTube, Telegram, Facebook, X, LinkedIn) | Trend Scout (tool) → Researcher → Strategist → Copywriter → Creative Director → Image Agent → Video Agent → YouTube Producer → QA Agent → Postiz Uplink |
| **ANL** Analytics | Data Profiler (CSV tool) → Insight Analyst → Report Writer |
| **SEC** Cyber Security (himoya) | Scanner (tool) → Code Auditor → Threat Modeler → Patch Engineer → SOC Reporter |
| **INB** Inbox | Triage → Reply Drafter → Tone Editor |

**Lounge** — dam olish xonasi: stol tennisi va PlayStation (agentlar zerikmasin 🙂).

Jamoalar **parallel** ishlay oladi: bir vaqtda bir nechta xonaga vazifa bering.

## Ishga tushirish

```bash
cd ~/Loyihalar/"AI Agent"
source .venv/bin/activate
pip install -r requirements.txt
python server.py            # → http://localhost:8010
```

`.env` bo'lmasa — DEMO rejim (soxta javoblar, ofis va Brain to'liq ishlaydi).
Haqiqiy javoblar uchun `.env` ga Anthropic kaliti yoki Ollama modelini yozing (pastga qarang).

**Boshqaruv:** sichqoncha — surish · g'ildirak — zoom · o'ng tugma — aylantirish ·
xonani bosing — ichiga kirish · Brain'ni bosing — xotira · `Esc` — orqaga · `⌘K` — Brain'dan qidirish.

## Research: butun internetdan qidirish

**Web Scout** (`research.py`) API kalitsiz ishlaydi:

- **Web qidiruv:** DuckDuckGo, javob bermasa Bing; eng yaxshi 6 ta sahifani ochib, asosiy matnini o'qiydi
- **YouTube, Reddit, Hacker News, Wikipedia, GitHub, arXiv** — har biridan alohida natija
- Vazifaga **URL** qo'shsangiz, o'sha sahifalarni ham o'qiydi
- Barcha manbalar `[n]` raqami bilan belgilanadi; Analyst va Briefer shu raqamlar bilan iqtibos keltiradi, Fact Checker tekshiradi

Social Media'dagi **Trend Scout** esa YouTube, TikTok, Reddit, Instagram va X'dan qidiradi.

Ixtiyoriy kalitlar (`.env`) aniqlikni oshiradi: `TAVILY_API_KEY`, `BRAVE_API_KEY`, `YOUTUBE_API_KEY` (ko'rishlar soni bilan), `GITHUB_TOKEN`.

## The Brain

- Saqlanadi: `data/brain.db` (SQLite + FTS5 to'liq matnli qidiruv) — `brain.py`
- Vazifa boshlanganda eng mos 5 ta eslatma agentlarga beriladi (`[Brain #id]` deb manba ko'rsatadi)
- **Brain** tabida qidirish, o'qish va keraksiz eslatmani o'chirish mumkin
- API: `GET /api/brain?q=...`, `GET /api/brain/{id}`, `DELETE /api/brain/{id}`

## Fayllar

| Fayl | Vazifasi |
|---|---|
| `server.py` | FastAPI: sahifa, `/api/run` (SSE stream), Brain va tarix API |
| `runner.py` | Pipeline: agentlarni ketma-ket chaqiradi, Brain'dan o'qiydi/yozadi |
| `brain.py` | Umumiy xotira |
| `agents.py` | Jamoalar va agentlar ta'rifi, `ROOM_ORDER` |
| `tools.py` | Tool agentlar: statik skaner, CSV profil, post navbati, internet tadqiqoti |
| `research.py` | Internet qidiruv va sahifa o'qish (web, YouTube, Reddit, HN, Wikipedia, GitHub, arXiv) |
| `static/scene.js` | Three.js 3D ofis (xonalar, Brain, paketlar, kamera) |
| `static/app.js` | Interfeys logikasi |
| `static/vendor/` | Three.js va marked — internetsiz ham ishlaydi |

## Model sozlash

### Ollama bilan (bepul, lokal)

```bash
ollama pull qwen2.5:7b          # bir marta, ~4.7 GB
cp .env.example .env            # AI_PROVIDER=ollama allaqachon yozilgan
python server.py                # → http://localhost:8010
```

Boshqa model ishlatish uchun `.env` ichidagi `OLLAMA_MODEL` ni o'zgartiring
(masalan `qwen2.5-coder:7b` — kod uchun, `llama3.1:8b`).

### Anthropic bilan (pullik, kuchliroq)
`.env` da `AI_PROVIDER=anthropic` va `ANTHROPIC_API_KEY=...` yozing (console.anthropic.com).

Ikkalasi ham bo'lmasa — **DEMO** rejim (soxta javoblar).

## Natijalar qayerga tushadi

- `outputs/<bo'lim>/<sana-vaqt>/report.md` — har bir ishning to'liq hisoboti
- `outputs/software/<...>/project/` — Coder/Tester yozgan fayllar (`FILE:` bloklaridan)
- `data/post_queue.json` — ijtimoiy tarmoq postlari navbati (draft, platformalar bilan)
- `data/stats.json` — statistika

## Moslashtirish

- **Agent qo'shish/o'zgartirish:** `agents.py` — ro'yxatga yangi dict qo'shing, panel avtomatik yangilanadi.
- **Yangi tool:** `tools.py` da funksiya yozib, `TOOLS` ga qo'shing va agentga `"tool": "nomi"` bering.
- **Model:** `.env` da `AI_OFFICE_MODEL`.

## Cyber bo'limi haqida

Scanner faqat o'qiydi (statik tahlil: maxfiy kalitlar, injection, xavfli funksiyalar, zaif kripto).
Faqat **o'zingizga tegishli** yoki ruxsat berilgan kodni tekshiring. Masalan, path maydoniga:
`~/Inha/DS_project`

## Keyingi qadamlar (g'oyalar)

- Postiz API ni `tools.py → schedule_post` ga ulash (avtomatik joylash)
- Image Agent promptlaridan haqiqiy rasm generatsiya qilish
- DEV bo'limiga GitHub PR yaratish tool'i
- SEC bo'limiga `pip-audit` / `npm audit` dependency skaneri
