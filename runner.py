"""
Pipeline ishga tushiruvchi: agentlarni ketma-ket chaqiradi va
har bir qadamni event (dict) sifatida stream qiladi.
ANTHROPIC_API_KEY bo'lmasa — DEMO rejimda soxta javoblar bilan ishlaydi.
"""
import asyncio
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import brain
from agents import DEPARTMENTS
from tools import TOOLS, extract_files

BASE = Path(__file__).parent
OUT_DIR = BASE / "outputs"
STATS_FILE = BASE / "data" / "stats.json"
MAX_TOKENS = int(os.getenv("AI_OFFICE_MAX_TOKENS", "4096"))
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = "http://" + OLLAMA_HOST
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "16384"))


def provider() -> str:
    """AI_PROVIDER=ollama | anthropic | demo. Bo'sh bo'lsa — avtomatik tanlanadi."""
    p = os.getenv("AI_PROVIDER", "").strip().lower()
    if p in {"ollama", "anthropic", "demo"}:
        return p
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.getenv("OLLAMA_MODEL"):
        return "ollama"
    return "demo"


def active_model() -> str:
    p = provider()
    if p == "ollama":
        return "ollama/" + os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    if p == "anthropic":
        return os.getenv("AI_OFFICE_MODEL", "claude-sonnet-4-5")
    return "demo"


def demo_mode() -> bool:
    return provider() == "demo"


def load_stats() -> dict:
    try:
        return json.loads(STATS_FILE.read_text())
    except Exception:
        return {"runs": 0, "tokens": 0, "by_dept": {}}


def save_stats(s: dict):
    STATS_FILE.parent.mkdir(exist_ok=True)
    STATS_FILE.write_text(json.dumps(s, indent=2))


def build_prompt(task: str, previous: list[tuple[str, str]], memory: str = "") -> str:
    parts = [f"# Vazifa\n{task}"]
    if memory:
        parts.append("# The Brain — ofisning umumiy xotirasi\n"
                     "Boshqa jamoalar va oldingi ishlardan topilgan tegishli eslatmalar. "
                     "Foydali bo'lsa ishlating va [Brain #id] deb manba ko'rsating; "
                     "aloqasi bo'lmasa e'tiborsiz qoldiring.\n\n" + memory)
    if previous:
        parts.append("# Jamoaning oldingi natijalari")
        for name, text in previous:
            parts.append(f"## {name}\n{text}")
    parts.append("Endi o'z qismingizni bajaring.")
    return "\n\n".join(parts)


# ------------------------------------------------------------------ #
async def llm_stream(system: str, prompt: str, usage: dict):
    """Claude javobini bo'lakma-bo'lak qaytaradi."""
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic()
    async with client.messages.stream(
        model=active_model(),
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        async for text in stream.text_stream:
            yield text
        msg = await stream.get_final_message()
        usage["tokens"] = msg.usage.input_tokens + msg.usage.output_tokens


async def ollama_stream(system: str, prompt: str, usage: dict):
    """Lokal Ollama modelidan javobni bo'lakma-bo'lak oladi (qo'shimcha kutubxonasiz)."""
    import threading
    import urllib.error
    import urllib.request

    loop = asyncio.get_running_loop()
    q: asyncio.Queue = asyncio.Queue()
    body = json.dumps({
        "model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
        "stream": True,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
        "options": {"num_ctx": OLLAMA_NUM_CTX, "num_predict": MAX_TOKENS},
    }).encode()

    def put(item):
        loop.call_soon_threadsafe(q.put_nowait, item)

    def worker():
        try:
            req = urllib.request.Request(f"{OLLAMA_HOST}/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=900) as resp:
                for line in resp:
                    if not line.strip():
                        continue
                    d = json.loads(line)
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    piece = d.get("message", {}).get("content", "")
                    if piece:
                        put(("t", piece))
                    if d.get("done"):
                        put(("u", d.get("prompt_eval_count", 0) + d.get("eval_count", 0)))
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="ignore")[:300]
            put(("e", RuntimeError(f"Ollama {e.code}: {detail} — modelni yuklang: ollama pull <model>")))
        except urllib.error.URLError:
            put(("e", RuntimeError(f"Ollama'ga ulanib bo'lmadi ({OLLAMA_HOST}). Ollama ilovasi ochiqmi?")))
        except Exception as e:
            put(("e", e))
        finally:
            put(("end", None))

    threading.Thread(target=worker, daemon=True).start()
    while True:
        kind, val = await q.get()
        if kind == "t":
            yield val
        elif kind == "u":
            usage["tokens"] = val
        elif kind == "e":
            raise val
        else:
            break


async def demo_stream(agent: dict, task: str, usage: dict, mem_count: int = 0):
    """API kalitisiz ko'rgazma uchun soxta javob."""
    text = (
        f"### {agent['name']} — {agent['role']}\n\n"
        f"*(DEMO rejim: haqiqiy javob uchun `.env` faylga ANTHROPIC_API_KEY qo'shing)*\n\n"
        f"Vazifa tahlil qilindi: **{task[:80]}**\n\n"
        f"1. Asosiy talablar aniqlandi\n2. Oldingi jamoa natijalari ko'rib chiqildi\n"
        f"3. {agent['role']} bo'yicha natija tayyorlandi\n"
        + (f"\n🧠 Brain'dan {mem_count} ta tegishli eslatma ishlatildi.\n" if mem_count else "")
    )
    for word in re.split(r"(\s+)", text):
        await asyncio.sleep(0.025)
        yield word
    usage["tokens"] = len(text) // 3


# ------------------------------------------------------------------ #
async def run_pipeline(dept_id: str, task: str, target_path: str | None = None):
    dept = DEPARTMENTS[dept_id]
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = OUT_DIR / dept_id / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    previous: list[tuple[str, str]] = []
    report = [f"# {dept['name']} — {run_id}\n\n**Vazifa:** {task}\n"]
    total_tokens = 0

    yield {"type": "run_start", "run_id": run_id, "dept": dept_id,
           "demo": demo_mode(), "agents": [a["id"] for a in dept["agents"]]}

    # 1) Brain'dan shu vazifaga oid bilimlarni olamiz
    mem_notes = await asyncio.to_thread(brain.search, task, 5, run_id, True)
    memory = brain.as_context(mem_notes)
    yield {"type": "brain_read", "notes": [{"id": n["id"], "title": n["title"], "dept": n["dept"]}
                                           for n in mem_notes]}

    for agent in dept["agents"]:
        yield {"type": "agent_start", "agent": agent["id"], "name": agent["name"]}
        t0 = time.time()
        usage: dict = {"tokens": 0}
        try:
            if "tool" in agent:
                display, ctx = await asyncio.to_thread(
                    TOOLS[agent["tool"]], task=task, target_path=target_path, previous=previous
                )
                yield {"type": "delta", "agent": agent["id"], "text": display}
                output = ctx
            else:
                chunks = []
                p = provider()
                if p == "demo":
                    gen = demo_stream(agent, task, usage, len(mem_notes))
                elif p == "ollama":
                    gen = ollama_stream(agent["system"], build_prompt(task, previous, memory), usage)
                else:
                    gen = llm_stream(agent["system"], build_prompt(task, previous, memory), usage)
                async for piece in gen:
                    chunks.append(piece)
                    yield {"type": "delta", "agent": agent["id"], "text": piece}
                output = display = "".join(chunks)
            failed = False
        except Exception as e:  # bitta agent xatosi butun pipeline'ni to'xtatmasin
            failed = True
            output = display = f"❌ Xato: {type(e).__name__}: {e}"
            yield {"type": "delta", "agent": agent["id"], "text": display}
            yield {"type": "agent_error", "agent": agent["id"], "error": str(e)}

        # 2) Natijani Brain'ga yozamiz — keyingi ishlar uchun
        if not failed and display.strip():
            title = f"{agent['name']}: {task[:90]}"
            note_id = await asyncio.to_thread(brain.add, dept_id, agent["name"], run_id, title, display)
            yield {"type": "brain_write", "agent": agent["id"], "id": note_id, "title": title}

        previous.append((agent["name"], output))
        report.append(f"\n---\n\n## {agent['name']} ({agent['role']})\n\n{display}\n")
        total_tokens += usage["tokens"]

        saved = []
        if dept_id == "software" and agent["id"] in {"coder", "tester", "docs"}:
            saved = extract_files(output, run_dir / "project")
        yield {"type": "agent_done", "agent": agent["id"], "tokens": usage["tokens"],
               "seconds": round(time.time() - t0, 1), "files": saved}

    report_path = run_dir / "report.md"
    report_path.write_text("".join(report))

    stats = load_stats()
    stats["runs"] += 1
    stats["tokens"] += total_tokens
    stats["by_dept"][dept_id] = stats["by_dept"].get(dept_id, 0) + 1
    secs = stats.setdefault("secs_by_dept", {})
    secs[dept_id] = round(secs.get(dept_id, 0) + (time.time() - started), 1)
    save_stats(stats)

    yield {"type": "run_done", "run_id": run_id, "report": str(report_path.relative_to(BASE)),
           "tokens": total_tokens, "seconds": round(time.time() - started, 1)}
