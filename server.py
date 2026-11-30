"""
AI Office — Agent HQ server.
Ishga tushirish:  python server.py   →   http://localhost:8010
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import FileResponse, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import brain  # noqa: E402
from agents import DEPARTMENTS, ROOM_ORDER  # noqa: E402
from runner import OUT_DIR, active_model, demo_mode, load_stats, run_pipeline  # noqa: E402

BASE = Path(__file__).parent
app = FastAPI(title="AI Office — Agent HQ")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
RUNNING: set[str] = set()  # hozir ishlayotgan bo'limlar (har biri parallel ishlay oladi)


class RunRequest(BaseModel):
    dept: str
    task: str
    target_path: str | None = None


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/config")
def config():
    depts = {}
    for k in ROOM_ORDER:
        v = DEPARTMENTS[k]
        depts[k] = {key: v[key] for key in ("name", "short", "color", "input_hint")} | {
            "note": v.get("note", ""),
            "path_input": any(a.get("tool") in {"static_scan", "csv_profile"} for a in v["agents"]),
            "agents": [{"id": a["id"], "name": a["name"], "role": a["role"], "tool": "tool" in a}
                       for a in v["agents"]],
        }
    return {"departments": depts, "order": ROOM_ORDER, "demo": demo_mode(), "model": active_model(),
            "stats": load_stats(), "brain": brain.stats(), "running": sorted(RUNNING)}


@app.post("/api/run")
async def run(req: RunRequest):
    if req.dept not in DEPARTMENTS:
        raise HTTPException(404, "Bunday bo'lim yo'q")
    if not req.task.strip():
        raise HTTPException(400, "Vazifa bo'sh")
    if req.dept in RUNNING:
        raise HTTPException(409, "Bu jamoa hozir band")

    async def sse():
        RUNNING.add(req.dept)
        try:
            async for event in run_pipeline(req.dept, req.task.strip(), req.target_path or None):
                event["dept"] = req.dept
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        finally:
            RUNNING.discard(req.dept)

    return StreamingResponse(sse(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------- The Brain ---------------------------- #
@app.get("/api/brain")
def brain_list(q: str = "", limit: int = 40):
    return {"stats": brain.stats(), "notes": brain.search(q, min(limit, 200))}


@app.get("/api/brain/{note_id}")
def brain_get(note_id: int):
    n = brain.get(note_id)
    if not n:
        raise HTTPException(404)
    return n


@app.delete("/api/brain/{note_id}")
def brain_delete(note_id: int):
    if not brain.delete(note_id):
        raise HTTPException(404)
    return {"ok": True}


# ----------------------------- Tarix ------------------------------- #
@app.get("/api/history")
def history():
    items = []
    for rep in sorted(OUT_DIR.glob("*/*/report.md"), key=lambda p: p.parent.name, reverse=True)[:30]:
        items.append({"dept": rep.parent.parent.name, "run_id": rep.parent.name,
                      "path": str(rep.relative_to(BASE))})
    return items


@app.get("/api/report/{dept}/{run_id}")
def report(dept: str, run_id: str):
    p = (OUT_DIR / dept / run_id / "report.md").resolve()
    if not str(p).startswith(str(OUT_DIR.resolve())) or not p.exists():
        raise HTTPException(404)
    return {"markdown": p.read_text()}


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8010"))
    print(f"\n  AI Office · Agent HQ → http://localhost:{port}  ({active_model()})\n")
    uvicorn.run(app, host="127.0.0.1", port=port)
