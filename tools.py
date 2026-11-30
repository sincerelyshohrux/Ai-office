"""
Tool agentlar — LLM emas, oddiy Python funksiyalar.
Har bir tool (display_text, context_text) qaytaradi:
  display_text — panelda ko'rinadigan qisqa natija
  context_text — keyingi agentlarga uzatiladigan to'liq ma'lumot
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------- #
#  Cyber: statik skaner (himoya maqsadida, faqat o'z kodingiz uchun)
# ---------------------------------------------------------------- #
CODE_EXT = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".cc", ".h", ".hpp",
    ".go", ".rb", ".php", ".cs", ".rs", ".sh", ".sql", ".yml", ".yaml", ".json",
    ".env", ".ini", ".cfg", ".toml", ".html",
}
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build", ".next"}

RULES = [
    # (id, severity, regex, izoh)
    ("SECRET-AWS", "HIGH", r"AKIA[0-9A-Z]{16}", "AWS access key kodda ochiq turibdi"),
    ("SECRET-KEY", "HIGH", r"(?i)(api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]", "Maxfiy qiymat kodga yozib qo'yilgan"),
    ("SECRET-PRIV", "HIGH", r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "Private key faylda"),
    ("PY-EVAL", "HIGH", r"\b(eval|exec)\s*\(", "eval/exec — kod injection xavfi (CWE-94)"),
    ("PY-PICKLE", "MED", r"pickle\.loads?\(", "Ishonchsiz pickle — RCE xavfi (CWE-502)"),
    ("PY-SHELL", "HIGH", r"subprocess\.\w+\([^)]*shell\s*=\s*True", "shell=True — command injection (CWE-78)"),
    ("OS-SYSTEM", "MED", r"\bos\.system\s*\(|\bsystem\s*\(", "system() — command injection xavfi (CWE-78)"),
    ("SQL-CONCAT", "HIGH", r"(?i)(execute|query)\s*\(\s*[f]?['\"].*(select|insert|update|delete).*(\+|%s|\{)", "SQL so'rov string bilan yig'ilgan — SQL injection (CWE-89)"),
    ("C-GETS", "HIGH", r"\bgets\s*\(", "gets() — buffer overflow (CWE-242)"),
    ("C-STRCPY", "MED", r"\b(strcpy|strcat|sprintf)\s*\(", "Chegarasiz string funksiya — buffer overflow (CWE-120)"),
    ("C-SCANF", "LOW", r"scanf\s*\(\s*\"%s", "scanf(\"%s\") chegarasiz (CWE-120)"),
    ("WEAK-HASH", "MED", r"(?i)\b(md5|sha1)\s*\(", "Zaif hash algoritmi (CWE-327)"),
    ("TLS-OFF", "HIGH", r"verify\s*=\s*False", "TLS tekshiruvi o'chirilgan (CWE-295)"),
    ("DEBUG-ON", "LOW", r"(?i)debug\s*=\s*True", "Debug rejim yoqilgan"),
    ("JS-INNER", "MED", r"\.innerHTML\s*=", "innerHTML — XSS xavfi (CWE-79)"),
    ("CORS-ALL", "LOW", r"allow_origins\s*=\s*\[\s*['\"]\*['\"]", "CORS hammaga ochiq"),
]
COMPILED = [(i, s, re.compile(p), d) for i, s, p, d in RULES]


def static_scan(task: str, target_path: str | None = None, **_):
    if not target_path:
        # Yo'l berilmasa — vazifa matnidagi kodni skanerlaymiz
        files = {"<task_text>": task}
        root_label = "vazifa matni"
    else:
        root = Path(os.path.expanduser(target_path)).resolve()
        if not root.exists():
            msg = f"⚠️ Yo'l topilmadi: `{root}`. Faqat vazifa matni tahlil qilinadi."
            return msg, msg + "\n\nVazifa:\n" + task
        files = {}
        paths = [root] if root.is_file() else root.rglob("*")
        for p in paths:
            if any(part in SKIP_DIRS for part in p.parts) or not p.is_file():
                continue
            if p.suffix.lower() not in CODE_EXT and p.name not in {"Dockerfile", ".env"}:
                continue
            if p.stat().st_size > 400_000:
                continue
            try:
                files[str(p.relative_to(root) if root.is_dir() else p.name)] = p.read_text(errors="ignore")
            except Exception:
                pass
        root_label = str(root)

    findings = []
    for fname, text in files.items():
        for ln, line in enumerate(text.splitlines(), 1):
            for rid, sev, rx, desc in COMPILED:
                if rx.search(line):
                    findings.append((sev, rid, fname, ln, desc, line.strip()[:140]))
    order = {"HIGH": 0, "MED": 1, "LOW": 2}
    findings.sort(key=lambda f: (order[f[0]], f[2], f[3]))
    findings = findings[:150]

    counts = {k: sum(1 for f in findings if f[0] == k) for k in order}
    lines = [
        f"**Skaner:** `{root_label}` — {len(files)} fayl tekshirildi",
        f"**Topilmalar:** 🔴 HIGH {counts['HIGH']} · 🟠 MED {counts['MED']} · 🟡 LOW {counts['LOW']}",
        "",
        "| Jiddiylik | Qoida | Joy | Izoh |",
        "|---|---|---|---|",
    ]
    for sev, rid, fname, ln, desc, _src in findings[:40]:
        lines.append(f"| {sev} | {rid} | `{fname}:{ln}` | {desc} |")
    if not findings:
        lines.append("| — | — | — | Avtomatik qoidalar hech narsa topmadi |")
    display = "\n".join(lines)

    # Keyingi agentlar uchun: topilmalar + kod parchalari (hajm cheklangan)
    ctx = [display, "\n### Topilmalar (kod qatori bilan)"]
    for sev, rid, fname, ln, desc, src in findings:
        ctx.append(f"- [{sev}] {rid} {fname}:{ln} — {src}")
    ctx.append("\n### Kod (qisqartirilgan)")
    budget = 45_000
    for fname, text in files.items():
        if budget <= 0:
            ctx.append("\n…(qolgan fayllar hajm sababli qisqartirildi)")
            break
        chunk = text[: min(len(text), budget, 8000)]
        budget -= len(chunk)
        ctx.append(f"\n--- {fname} ---\n{chunk}")
    return display, "\n".join(ctx)


# ---------------------------------------------------------------- #
#  Instagram: postni navbatga qo'yish (Postiz integratsiyasi uchun joy)
# ---------------------------------------------------------------- #
QUEUE_FILE = DATA_DIR / "post_queue.json"
PLATFORMS = {"instagram": ["instagram", "reels", "insta"], "tiktok": ["tiktok"], "youtube": ["youtube", "shorts"],
             "telegram": ["telegram"], "facebook": ["facebook"], "x": ["twitter", " x ", "thread"],
             "linkedin": ["linkedin"]}


def _platforms(text: str) -> list[str]:
    low = f" {text.lower()} "
    found = [p for p, keys in PLATFORMS.items() if any(k in low for k in keys)]
    return found or ["instagram", "tiktok", "telegram"]


def schedule_post(task: str, previous: list | None = None, **_):
    previous = previous or []
    final = next((txt for name, txt in reversed(previous) if name == "QA Agent"), "")
    queue = []
    if QUEUE_FILE.exists():
        try:
            queue = json.loads(QUEUE_FILE.read_text())
        except Exception:
            queue = []
    item = {
        "id": len(queue) + 1,
        "created": datetime.now().isoformat(timespec="seconds"),
        "topic": task[:200],
        "status": "draft",
        "platforms": _platforms(task + " " + final),
        "content": final,
    }
    queue.append(item)
    QUEUE_FILE.write_text(json.dumps(queue, ensure_ascii=False, indent=2))

    # TODO: Postiz API ulash. POSTIZ_API_URL va POSTIZ_API_KEY .env'da bo'lsa,
    # shu yerda item'ni Postiz'ga yuborish mumkin (ularning public API hujjatiga qarang).
    postiz = "ulangan" if os.getenv("POSTIZ_API_KEY") else "ulanmagan (lokal navbat)"
    msg = (
        f"✅ Post #{item['id']} navbatga qo'yildi — holat: **draft**\n\n"
        f"- Platformalar: {', '.join(item['platforms'])}\n"
        f"- Fayl: `data/post_queue.json`\n- Postiz: {postiz}\n"
        f"- Keyingi qadam: rasmlarni yarating va postni tasdiqlang."
    )
    return msg, msg





# ---------------------------------------------------------------- #
#  Research: GitHub'dagi yangi va tez o'sayotgan repolar
# ---------------------------------------------------------------- #
LANGS = ["python", "typescript", "javascript", "go", "rust", "java", "kotlin", "swift",
         "dart", "c++", "c#", "php", "ruby"]


def github_trending(task: str, **_):
    import urllib.parse
    import urllib.request
    from datetime import date, timedelta

    low = task.lower()
    lang = next((l for l in LANGS if re.search(rf"(?<![\w+#]){re.escape(l)}(?![\w+#])", low)), None)
    since = (date.today() - timedelta(days=7)).isoformat()
    q = f"created:>{since}" + (f" language:{lang}" if lang else "")
    url = ("https://api.github.com/search/repositories?" +
           urllib.parse.urlencode({"q": q, "sort": "stars", "order": "desc", "per_page": 15}))
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ai-office"}
    if os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
            items = json.loads(r.read()).get("items", [])
    except Exception as e:
        msg = f"⚠️ GitHub'ga ulanib bo'lmadi ({type(e).__name__}). Tahlil faqat vazifa matni asosida davom etadi."
        return msg, msg + "\n\nVazifa: " + task

    lines = [f"**GitHub Scout:** oxirgi 7 kunda yaratilgan{' ' + lang if lang else ''} repolar, yulduz bo'yicha",
             "", "| # | Repo | ⭐ | Til | Tavsif |", "|---|---|---|---|---|"]
    for i, it in enumerate(items, 1):
        desc = (it.get("description") or "").replace("|", "/")[:90]
        lines.append(f"| {i} | [{it['full_name']}]({it['html_url']}) | {it['stargazers_count']} | "
                     f"{it.get('language') or '—'} | {desc} |")
    if not items:
        lines.append("| — | Hech narsa topilmadi | | | |")
    text = "\n".join(lines)
    return text, text


# ---------------------------------------------------------------- #
#  Analytics: CSV fayl profili (faqat standart kutubxona)
# ---------------------------------------------------------------- #
def csv_profile(task: str, target_path: str | None = None, **_):
    import csv
    import statistics

    if not target_path:
        msg = "ℹ️ CSV yo'li berilmadi — tahlil vazifa matnidagi ma'lumotlar asosida bo'ladi."
        return msg, msg + "\n\nMa'lumot:\n" + task[:20000]
    p = Path(os.path.expanduser(target_path)).resolve()
    if not p.is_file():
        msg = f"⚠️ Fayl topilmadi: `{p}`"
        return msg, msg + "\n\nVazifa: " + task
    with p.open(newline="", errors="ignore") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample)
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(f, dialect=dialect))
    if not rows:
        return "⚠️ CSV bo'sh", "CSV bo'sh"
    cols = list(rows[0].keys())
    lines = [f"**Fayl:** `{p.name}` — {len(rows)} qator, {len(cols)} ustun", "",
             "| Ustun | Tur | Bo'sh | Min | Max | O'rtacha | Noyob |", "|---|---|---|---|---|---|---|"]
    for c in cols:
        vals = [(r.get(c) or "").strip() for r in rows]
        empty = sum(1 for v in vals if not v)
        nums = []
        for v in vals:
            try:
                nums.append(float(v.replace(",", "").replace(" ", "")))
            except ValueError:
                pass
        filled = len(vals) - empty
        if filled and len(nums) >= 0.8 * filled:
            lines.append(f"| {c} | son | {empty} | {min(nums):g} | {max(nums):g} | "
                         f"{statistics.fmean(nums):.2f} | {len(set(nums))} |")
        else:
            top = max(set(vals), key=vals.count) if vals else ""
            lines.append(f"| {c} | matn | {empty} | — | — | eng ko'p: {top[:20]} | {len(set(vals))} |")
    display = "\n".join(lines)
    head = "\n".join(", ".join(f"{k}={v}" for k, v in r.items()) for r in rows[:8])
    return display, display + "\n\n### Birinchi qatorlar\n" + head


def web_research(task: str, previous: list | None = None, **_):
    import research
    return research.gather(task, previous, mode="research")


def social_trends(task: str, previous: list | None = None, **_):
    import research
    return research.gather(task, previous, mode="social")


TOOLS = {"static_scan": static_scan, "schedule_post": schedule_post, "github_trending": github_trending,
         "csv_profile": csv_profile, "web_research": web_research, "social_trends": social_trends}


# ---------------------------------------------------------------- #
#  Software: Coder javobidagi `FILE: ...` bloklarini diskka yozish
# ---------------------------------------------------------------- #
FILE_RX = re.compile(r"FILE:\s*`?([^\n`]+?)`?\s*\n+```[^\n]*\n(.*?)```", re.S)


def extract_files(text: str, out_dir: Path) -> list[str]:
    saved = []
    for rel, code in FILE_RX.findall(text):
        rel = rel.strip().lstrip("/").replace("..", "")
        dest = (out_dir / rel).resolve()
        if not str(dest).startswith(str(out_dir.resolve())):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(code)
        saved.append(rel)
    return saved
