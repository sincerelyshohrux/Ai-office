"""
The Brain — barcha jamoalar uchun umumiy xotira.

Har bir agent ishini tugatgach natijasi "note" sifatida shu yerga yoziladi.
Yangi vazifa boshlanganda, unga eng mos eslatmalar topilib, agentlarga
kontekst sifatida beriladi. Shunday qilib ofis hech narsani unutmaydi.

Saqlash: data/brain.db (SQLite + FTS5 to'liq matnli qidiruv).
"""
import re
import sqlite3
import threading
import time
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "brain.db"
_lock = threading.Lock()
_fts = True  # FTS5 mavjud bo'lmasa LIKE qidiruvga o'tamiz

NOTE_LIMIT = 6000  # bitta eslatmaning maksimal uzunligi (belgi)


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    global _fts
    with _lock, _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created REAL NOT NULL,
            dept TEXT NOT NULL,
            agent TEXT NOT NULL,
            run_id TEXT,
            title TEXT NOT NULL,
            content TEXT NOT NULL)""")
        try:
            c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5("
                      "title, content, content='notes', content_rowid='id')")
            c.executescript("""
            CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN
              INSERT INTO notes_fts(rowid, title, content) VALUES (new.id, new.title, new.content);
            END;
            CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN
              INSERT INTO notes_fts(notes_fts, rowid, title, content) VALUES('delete', old.id, old.title, old.content);
            END;""")
        except sqlite3.OperationalError:
            _fts = False


def add(dept: str, agent: str, run_id: str, title: str, content: str) -> int:
    content = content.strip()
    if len(content) > NOTE_LIMIT:
        content = content[:NOTE_LIMIT] + "\n…(qisqartirildi)"
    with _lock, _conn() as c:
        cur = c.execute("INSERT INTO notes(created, dept, agent, run_id, title, content) VALUES (?,?,?,?,?,?)",
                        (time.time(), dept, agent, run_id, title[:200], content))
        return cur.lastrowid


def _row(r: sqlite3.Row, full=False) -> dict:
    d = {"id": r["id"], "created": r["created"], "dept": r["dept"], "agent": r["agent"],
         "run_id": r["run_id"], "title": r["title"]}
    if full:
        d["content"] = r["content"]
    else:
        d["preview"] = re.sub(r"\s+", " ", r["content"])[:180]
    return d


def _fts_query(text: str) -> str:
    words = [w for w in re.findall(r"\w+", text.lower()) if len(w) > 2][:24]
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words))


def search(text: str, k: int = 5, exclude_run: str | None = None, full=False) -> list[dict]:
    """Matnga eng mos eslatmalarni qaytaradi."""
    text = (text or "").strip()
    with _lock, _conn() as c:
        if not text:
            rows = c.execute("SELECT * FROM notes ORDER BY id DESC LIMIT ?", (k,)).fetchall()
        elif _fts:
            q = _fts_query(text)
            if not q:
                return []
            rows = c.execute(
                "SELECT n.* FROM notes_fts f JOIN notes n ON n.id = f.rowid "
                "WHERE notes_fts MATCH ? AND (? IS NULL OR n.run_id != ?) "
                "ORDER BY bm25(notes_fts) LIMIT ?", (q, exclude_run, exclude_run, k)).fetchall()
        else:
            like = f"%{text[:60]}%"
            rows = c.execute("SELECT * FROM notes WHERE (title LIKE ? OR content LIKE ?) "
                             "ORDER BY id DESC LIMIT ?", (like, like, k)).fetchall()
    return [_row(r, full) for r in rows]


def get(note_id: int) -> dict | None:
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    return _row(r, full=True) if r else None


def delete(note_id: int) -> bool:
    with _lock, _conn() as c:
        return c.execute("DELETE FROM notes WHERE id=?", (note_id,)).rowcount > 0


def stats() -> dict:
    with _lock, _conn() as c:
        total = c.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        by = {r[0]: r[1] for r in c.execute("SELECT dept, COUNT(*) FROM notes GROUP BY dept")}
        today = c.execute("SELECT COUNT(*) FROM notes WHERE created > ?",
                          (time.time() - 86400,)).fetchone()[0]
    return {"notes": total, "today": today, "by_dept": by}


def as_context(notes: list[dict], per_note: int = 1200) -> str:
    """Eslatmalarni agent promptiga qo'shish uchun matnga aylantiradi."""
    parts = []
    for n in notes:
        body = n.get("content") or n.get("preview", "")
        if len(body) > per_note:
            body = body[:per_note] + "…"
        parts.append(f"### [Brain #{n['id']}] {n['title']} ({n['dept']} · {n['agent']})\n{body}")
    return "\n\n".join(parts)


init()
