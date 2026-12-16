"""Local, bundled power models only. Board uploads never supply executable decks."""

import asyncio
import gzip
import hashlib
import json
import math
import re
import shutil
from pathlib import Path

from domain import Board, Request, evaluate

MODELS = Path(__file__).parent / "models"
BUILTINS = {"revc", "board-b", "board-c"}
SOLVERS = asyncio.Semaphore(2)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def settings(deck):
    # Only the fixed transient analyses shipped with the application are supported.
    tran = re.findall(r"(?im)^\s*tran\s+([^\n]+)", deck)
    vectors = re.findall(r"(?im)^\s*wrdata\s+trace.txt\s+([^\n]+)", deck)
    if len(tran) != 1 or len(vectors) != 1:
        raise ValueError("Expected one transient analysis and one trace.")
    args = tran[0].split()
    return float(args[3]), float(args[1]) * 1000, ["time", *vectors[0].lower().split()]


def parse(deck, log, trace, board):
    step, stop, columns = settings(deck)
    if re.search(
        r"abort|timestep too small|convergence failed|fatal|error:|simulation interrupted",
        log,
        re.IGNORECASE,
    ):
        raise ValueError(
            "ngspice reported an invalid transient. Inspect the solver log."
        )
    if not re.search(r"ngspice-\S+ done", log):
        raise ValueError("ngspice did not finish.")
    lines = iter(trace.splitlines())
    if next(lines, "").lower().split() != columns:
        raise ValueError("Unexpected ngspice trace columns.")
    indexes = [columns.index(f"v({c.id.lower()})") for c in board.channels]
    rows = []
    for line in lines:
        raw = list(map(float, line.split()))
        if len(raw) != len(columns) or not all(map(math.isfinite, raw)):
            raise ValueError("Malformed or non-finite ngspice sample.")
        time = raw[0] * 1000
        delta = time - (rows[-1][0] if rows else 0)
        if time < 0 or (rows and delta <= 0) or delta > step * 1000 * 1.001:
            raise ValueError("Missing or out-of-order ngspice sample.")
        rows.append([time, *(raw[i] for i in indexes)])
    if (
        not rows
        or not math.isclose(rows[-1][0], stop, abs_tol=1e-7)
        or not re.search(rf"No\. of Data Rows\s*:\s*{len(rows)}\b", log)
    ):
        raise ValueError("Incomplete ngspice trace.")
    return rows


def display_trace(rows, checks, board):
    """Bound WebSocket traffic; retain acceptance-window extrema at their actual times."""
    keep = {0, len(rows) - 1}
    times = [r[0] for r in rows]
    channels = {c.id: i + 1 for i, c in enumerate(board.channels)}
    for check in checks:
        window = check.window(times, channels)
        ids = range(window.start, window.stop)
        col = channels[check.channel]
        keep.update(
            [
                ids[0],
                ids[-1],
                min(ids, key=lambda i: rows[i][col]),
                max(ids, key=lambda i: rows[i][col]),
            ]
        )
    stride = math.ceil(len(rows) / 120)
    for start in range(0, len(rows), stride):
        ids = range(start, min(start + stride, len(rows)))
        for col in channels.values():
            keep.update(
                [
                    min(ids, key=lambda i: rows[i][col]),
                    max(ids, key=lambda i: rows[i][col]),
                ]
            )
    return [rows[i] for i in sorted(keep)]


async def invoke(exe, directory):
    with (directory / "solver.log").open("wb") as log:
        proc = await asyncio.create_subprocess_exec(
            exe,
            "-n",
            "-b",
            "circuit.cir",
            cwd=directory,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=log,
            stderr=asyncio.subprocess.STDOUT,
        )
        try:
            await asyncio.wait_for(proc.wait(), timeout=20)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode:
            raise ValueError(
                f"ngspice exited with code {proc.returncode}. Inspect solver.log."
            )


def archive(directory, board, case, checks, expected):
    deck = (directory / "circuit.cir").read_text()
    log = (directory / "solver.log").read_text(errors="replace")
    raw = directory / "trace.txt"
    rows = parse(deck, log, raw.read_text(), board)
    with (
        raw.open("rb") as src,
        gzip.open(directory / "trace.txt.gz", "wb", compresslevel=3) as dst,
    ):
        shutil.copyfileobj(src, dst)
    raw.unlink()
    results = [evaluate(board, case, c, expected, rows) for c in checks]
    preview = display_trace(rows, checks, board)
    (directory / "display.json").write_text(json.dumps(preview))
    (directory / "decisions.json").write_text(json.dumps(results))
    hashes = {
        p.name: digest(p.read_bytes()) for p in directory.iterdir() if p.is_file()
    }
    (directory / "manifest.json").write_text(json.dumps(hashes, indent=2))
    return (
        preview,
        results,
        {
            "samples": len(rows),
            "stop_ms": rows[-1][0],
            "sha256": hashes,
            "engine": re.search(r"(ngspice-\S+) done", log).group(1),
        },
    )


async def solve(root, board, case, checks, expected):
    if board.id not in BUILTINS:
        raise ValueError("No bundled circuit model for this profile.")
    exe = shutil.which("ngspice")
    if not exe:
        raise ValueError(
            "Install ngspice and restart CertaRig. No replay was substituted."
        )
    deck = (MODELS / board.id / (case.id + ".cir")).read_bytes()
    key = (
        f"evidence/power/{case.id}/circuit.cir"
        if board.id == "revc"
        else case.id + ".cir"
    )
    if digest(deck) != board.hashes.get(key):
        raise ValueError("Circuit hash differs from the board profile.")
    directory = root / case.id
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "circuit.cir").write_bytes(deck)
    async with SOLVERS:
        await invoke(exe, directory)
        return await asyncio.to_thread(
            archive, directory, board, case, checks, expected
        )


def verify(directory):
    """Replay decisions offline from full-resolution solver output."""
    run = json.loads((directory / "report.json").read_text())
    profile = (directory / "profile.json").read_bytes()
    if digest(profile) != run["profile_sha256"]:
        raise ValueError("Profile changed.")
    board = Board.model_validate_json(profile)
    results = []
    for case, checks, expected in Request.model_validate(run["selection"]).select(
        board
    ):
        folder = directory / case.id
        manifest = json.loads((folder / "manifest.json").read_text())
        if manifest != run["solves"][case.id]["sha256"] or any(
            digest((folder / name).read_bytes()) != sha
            for name, sha in manifest.items()
        ):
            raise ValueError("Evidence hash mismatch.")
        with gzip.open(folder / "trace.txt.gz", "rt") as f:
            rows = parse(
                (folder / "circuit.cir").read_text(),
                (folder / "solver.log").read_text(),
                f.read(),
                board,
            )
        decisions = [evaluate(board, case, c, expected, rows) for c in checks]
        if decisions != json.loads((folder / "decisions.json").read_text()):
            raise ValueError("Stored decisions differ from the samples.")
        results.extend(decisions)
    if run["status"] != "completed" or results != run["results"]:
        raise ValueError("Incomplete or inconsistent run.")
    return len(results)


if __name__ == "__main__":
    import sys

    print(verify(Path(sys.argv[1])), "checks reproduced from raw traces")
