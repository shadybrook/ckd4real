import asyncio
import csv
import hashlib
import html
import io
import json
import os
import sqlite3
from contextlib import asynccontextmanager, closing, suppress
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import (
    FastAPI,
    HTTPException,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi import Request as HttpRequest
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

import spice
from domain import Board, Request, evaluate
from stream import capture

ROOT = Path(__file__).parent
DB = os.environ.get("CERTARIG_DB", ROOT / "history.sqlite")


def query(sql, *args):
    with closing(sqlite3.connect(DB)) as db, db:
        return [row[0] for row in db.execute(sql, args)]


def save(run):
    query("INSERT OR REPLACE INTO runs VALUES(?,?)", run["id"], json.dumps(run))


def history():
    return [
        json.loads(row)
        for row in query(
            "SELECT data FROM runs ORDER BY json_extract(data,'$.created') DESC"
        )
    ]


@asynccontextmanager
async def lifespan(app):
    query("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, data TEXT NOT NULL)")
    query("CREATE TABLE IF NOT EXISTS boards(id TEXT PRIMARY KEY, data TEXT NOT NULL)")
    for run in history():
        if run["status"] == "running":
            run.update(status="interrupted", error="Service stopped before completion.")
            save(run)
    app.state.boards = {}
    for source in [
        *(p.read_bytes() for p in sorted((ROOT / "examples").glob("*.json"))),
        *query("SELECT data FROM boards"),
    ]:
        board = Board.model_validate_json(source)
        if board.id in app.state.boards:
            raise RuntimeError(f"Duplicate profile {board.id}")
        app.state.boards[board.id] = board
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.get("/api/boards")
def boards():
    priority = {"board-c": 0, "board-b": 1, "revc": 2}
    return sorted(app.state.boards.values(), key=lambda b: priority.get(b.id, 3))


@app.get("/api/paths")
def paths():
    saved = json.loads((spice.MODELS / "paths.json").read_text())
    return {board: routes for board, routes in saved.items() if board != "roles"}


def artifacts(run_id):
    return Path(DB).parent / "solves" / run_id


@app.get("/api/trace/{run_id}")
def traces(run_id: str):
    data = query("SELECT data FROM runs WHERE id=?", run_id)
    if not data:
        raise HTTPException(404, "Run not found.")
    saved = {}
    for case, meta in json.loads(data[0]).get("solves", {}).items():
        file = artifacts(run_id) / case / "display.json"
        if (
            not file.exists()
            or spice.digest(file.read_bytes()) != meta["sha256"]["display.json"]
        ):
            raise HTTPException(
                409, "Solve trace missing or changed. Run a fresh test."
            )
        saved[case] = json.loads(file.read_text())
    return saved


@app.post("/api/boards", status_code=201)
async def add_board(request: HttpRequest):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise HTTPException(415, "Upload a JSON board profile.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 8 * 1024 * 1024:
            raise HTTPException(413, "Profile exceeds 8 MiB.")
    try:
        board = Board.model_validate_json(data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)[:450]) from exc
    if board.id in app.state.boards or board.id in spice.BUILTINS:
        raise HTTPException(
            409, "Board ID already exists. Give each revision a new ID."
        )
    query("INSERT INTO boards VALUES(?,?)", board.id, board.model_dump_json())
    app.state.boards[board.id] = board
    return board


@app.get("/api/runs")
def runs():
    return history()


def csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def claim(result):
    if result.get("passed") and result.get("inside"):
        return "Within limits"
    if result.get("passed"):
        return "Expected fault detected"
    return "Failed"


def explanation_page(run):
    board = app.state.boards.get(run["board"])
    cases = {case.id: case for case in board.cases} if board else {}
    seen = []
    for result in run.get("results", []):
        if result["case_id"] not in seen:
            seen.append(result["case_id"])
    sections = []
    for case_id in seen:
        case = cases.get(case_id)
        story = ""
        if case is not None:
            story = "".join(
                f"<p><b>{html.escape(label)}</b> {html.escape(text)}</p>"
                for label, text in (
                    ("Condition.", case.condition),
                    ("Question.", case.question),
                    ("A pass does not prove.", case.boundary),
                )
                if text
            )
            if case.events:
                story += (
                    "<p><b>Events.</b> "
                    + "; ".join(
                        f"{html.escape(event.label)} at {event.time:g} ms"
                        for event in case.events
                    )
                    + ".</p>"
                )
        rows = "".join(
            "<tr>"
            + "".join(
                f"<td>{html.escape(str(value))}</td>"
                for value in (
                    result["label"],
                    f"{result['min']:.5g}–{result['max']:.5g} {result['unit']}",
                    f"{result['low']:g}–{result['high']:g} {result['unit']}",
                    claim(result),
                    result["message"],
                )
            )
            + "</tr>"
            for result in run["results"]
            if result["case_id"] == case_id
        )
        title = case.label if case is not None else case_id
        sections.append(f"<h2>{html.escape(title)}</h2>{story}<table>{rows}</table>")
    name = f"{board.name} {board.revision}" if board else run.get("name", run["board"])
    limits = run.get("limits") or (board.limits if board else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>CertaRig explanation · {html.escape(name)}</title>
<style>
body{{font:16px/1.5 sans-serif;margin:32px;max-width:880px;color:#172026}}
table{{border-collapse:collapse;width:100%}} td{{border-top:1px solid #d5e1e4;padding:6px;vertical-align:top}}
h1{{font-size:28px;margin-bottom:0}} @media print{{body{{margin:12mm}}}}
</style></head><body>
<h1>{html.escape(name)}</h1>
<p>{html.escape(run.get("source", ""))} · {html.escape(run.get("status", ""))} · {html.escape(run.get("created", ""))}</p>
{"".join(sections)}
<h2>Model limits</h2><p>{html.escape(limits)}</p>
<p>Profile fingerprint: {html.escape(run.get("profile_sha256", ""))}</p>
<p>This is a behavioral simulation. The arrows show the logical path rather than copper. No physical board was qualified.</p>
</body></html>"""


@app.get("/api/runs/{run_id}.{fmt}")
def report(run_id: str, fmt: str):
    matches = query("SELECT data FROM runs WHERE id=?", run_id)
    if not matches or fmt not in ("json", "csv", "html"):
        raise HTTPException(404, "Report not found.")
    headers = {"Content-Disposition": f'attachment; filename="certarig-{run_id}.{fmt}"'}
    if fmt == "html":
        headers["Content-Disposition"] = "inline"
        return Response(
            explanation_page(json.loads(matches[0])),
            media_type="text/html",
            headers=headers,
        )
    if fmt == "json":
        return Response(matches[0], media_type="application/json", headers=headers)
    run = json.loads(matches[0])
    results = run.pop("results") or [{}]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([*run, *results[0]])
    for result in results:
        writer.writerow(
            csv_value(json.dumps(v) if isinstance(v, dict) else v)
            for v in [*run.values(), *result.values()]
        )
    return Response(output.getvalue(), media_type="text/csv", headers=headers)


async def execute(socket, request, board, selection):
    run = {
        "id": uuid4().hex,
        "created": datetime.now(UTC).isoformat(),
        "board": board.id,
        "name": board.name,
        "revision": board.revision,
        "source": request.source,
        "profile_sha256": hashlib.sha256(board.model_dump_json().encode()).hexdigest(),
        "hashes": board.hashes,
        "limits": board.limits,
        "selection": request.model_dump(),
        "status": "running",
        "results": [],
        "error": "",
    }

    async def publish():
        save(run)
        await socket.send_json({"type": "run", "run": run})

    try:
        await publish()
        fresh = request.source == "spice"
        directory = artifacts(run["id"])
        if fresh:
            run["solves"] = {}
            directory.mkdir(parents=True, exist_ok=False)
            (directory / "profile.json").write_text(board.model_dump_json())
        for case, checks, expected in selection:
            if fresh:
                await socket.send_json({"type": "solving", "case_id": case.id})
                preview, results, meta = await spice.solve(
                    directory, board, case, checks, expected
                )
                run["solves"][case.id] = meta
                # Show each tested path in turn. Scoring uses the full trace, not this display subset.
                for result in results:
                    frames = 48 if len(selection) == len(checks) == 1 else 28
                    for frame in range(frames):
                        left = frame * len(preview) // frames
                        right = (frame + 1) * len(preview) // frames
                        if right > left:
                            await socket.send_json(
                                {
                                    "type": "samples",
                                    "case_id": case.id,
                                    "reset": left == 0,
                                    "rows": preview[left:right],
                                }
                            )
                            await asyncio.sleep(0.06)
                    run["results"].append(result)
                    await publish()
                continue
            rows = []
            async for batch in capture(case.samples, request.source):
                rows.extend(batch)
                await socket.send_json(
                    {"type": "samples", "case_id": case.id, "rows": batch}
                )
            for check in checks:
                run["results"].append(evaluate(board, case, check, expected, rows))
                await publish()
        run["status"] = "completed"
    except asyncio.CancelledError:
        run.update(
            status="cancelled" if socket.state.cancel else "interrupted",
            error="Stopped by user." if socket.state.cancel else "Connection closed.",
        )
    except (
        ValueError,
        TimeoutError,
        WebSocketDisconnect,
        OSError,
        RuntimeError,
    ) as exc:
        run.update(status="interrupted", error=str(exc) or "Stream stopped.")
    finally:
        if run["status"] == "running":
            run.update(status="interrupted", error="Unexpected stream error.")
        save(run)
        if "solves" in run and directory.exists():
            (directory / "report.json").write_text(json.dumps(run, indent=2))
    with suppress(WebSocketDisconnect, RuntimeError, OSError):
        await socket.send_json({"type": "run", "run": run})


@app.websocket("/api/stream")
async def stream(socket: WebSocket):
    if socket.headers.get("origin") not in (None, "http://" + socket.headers["host"]):
        await socket.close()
        return
    await socket.accept()
    task = None
    try:
        while True:
            try:
                data = await socket.receive_json()
                if data == {"cancel": True}:
                    if task and not task.done():
                        socket.state.cancel = True
                        task.cancel()
                        await task
                    continue
                if task and not task.done():
                    raise ValueError("A run is already active.")
                request = Request.model_validate(data)
                board = app.state.boards.get(request.board)
                if not board:
                    raise ValueError("Unknown board.")
                if request.source == "spice" and board.id not in spice.BUILTINS:
                    raise ValueError("Fresh solves require a bundled circuit model.")
                selection = request.select(board)
                socket.state.cancel = False
                task = asyncio.create_task(execute(socket, request, board, selection))
                await asyncio.sleep(0)
            except ValueError as exc:
                await socket.send_json({"type": "error", "message": str(exc)[:450]})
    except WebSocketDisconnect:
        pass
    finally:
        if task and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True, check_dir=False))
