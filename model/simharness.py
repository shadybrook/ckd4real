"""Run ngspice, keep the log and the trace, and reject an invalid transient."""

from __future__ import annotations

import gzip
import hashlib
import math
import shutil
import subprocess
from pathlib import Path

ABORT_MARKERS = (
    "timestep too small",
    "transient aborted",
    "simulation(s) aborted",
    "doanalyses: tran",
    "singular matrix",
    "op simulation(s) aborted",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def engine_version() -> str:
    binary = shutil.which("ngspice")
    if not binary:
        raise SystemExit("ngspice is not installed")
    completed = subprocess.run(
        [binary, "-v"],
        check=False,
        capture_output=True,
        text=True,
    )
    text = (completed.stdout or "") + (completed.stderr or "")
    for line in text.splitlines():
        if "ngspice-" in line.lower() or line.strip().lower().startswith("** ngspice"):
            return " ".join(line.split())
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first or "unknown"


def run_case(case_dir: Path, netlist: str, timeout: float = 120.0) -> None:
    case_dir.mkdir(parents=True, exist_ok=True)
    circuit = case_dir / "circuit.cir"
    circuit.write_text(netlist)
    log_path = case_dir / "ngspice.log"
    completed = subprocess.run(
        ["ngspice", "-b", "-o", str(log_path), "circuit.cir"],
        cwd=case_dir,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    stdout_path = case_dir / "stdout.txt"
    stdout_path.write_text((completed.stdout or "") + (completed.stderr or ""))
    trace = case_dir / "trace.txt"
    if completed.returncode != 0 or not trace.exists() or not log_path.exists():
        raise RuntimeError(
            f"{case_dir.name}: ngspice exit {completed.returncode}, "
            f"trace={trace.exists()}, log={log_path.exists()}"
        )
    gz_path = case_dir / "trace.txt.gz"
    with trace.open("rb") as raw, gzip.open(gz_path, "wb") as compressed:
        shutil.copyfileobj(raw, compressed)
    trace.unlink()


def read_trace(case_dir: Path) -> tuple[list[str], list[list[float]]]:
    gz_path = case_dir / "trace.txt.gz"
    with gzip.open(gz_path, "rt") as handle:
        lines = [line.strip() for line in handle if line.strip()]
    if not lines:
        raise RuntimeError(f"{case_dir.name}: empty trace")
    header = lines[0].split()
    rows: list[list[float]] = []
    for line in lines[1:]:
        parts = line.split()
        rows.append([float(part) for part in parts])
    if not rows:
        raise RuntimeError(f"{case_dir.name}: trace has no samples")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise RuntimeError(f"{case_dir.name}: ragged trace")
    if len(header) != width:
        header = [f"c{i}" for i in range(width)]
        header[0] = "time"
    return header, rows


def column(header: list[str], rows: list[list[float]], name: str) -> list[float]:
    key = name.lower()
    for index, label in enumerate(header):
        if label.lower() == key:
            return [row[index] for row in rows]
    raise KeyError(name)


def assert_valid(
    case_dir: Path,
    rows: list[list[float]],
    stop: float,
    step: float,
) -> None:
    log_text = (case_dir / "ngspice.log").read_text(errors="replace").lower()
    stdout_text = ""
    stdout_path = case_dir / "stdout.txt"
    if stdout_path.exists():
        stdout_text = stdout_path.read_text(errors="replace").lower()
    combined = log_text + "\n" + stdout_text
    for marker in ABORT_MARKERS:
        if marker in combined:
            raise RuntimeError(f"{case_dir.name}: invalid transient ({marker})")
    times = [row[0] for row in rows]
    for row in rows:
        for value in row:
            if not math.isfinite(value):
                raise RuntimeError(f"{case_dir.name}: non-finite sample")
    if len(rows) < 20:
        raise RuntimeError(f"{case_dir.name}: too few samples")
    if times[-1] < stop - max(step, 1e-9):
        raise RuntimeError(
            f"{case_dir.name}: trace ends at {times[-1]:.6g}, stop is {stop:.6g}"
        )
    if any(later < earlier for earlier, later in zip(times, times[1:])):
        raise RuntimeError(f"{case_dir.name}: time went backwards")


def write_manifest(root: Path, paths: list[Path]) -> None:
    lines = []
    for path in sorted(paths, key=lambda item: str(item.relative_to(root))):
        relative = path.relative_to(root).as_posix()
        lines.append(f"{sha256(path)}  {relative}")
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def check_manifest(root: Path) -> None:
    manifest = root / "SHA256SUMS"
    if not manifest.exists():
        raise RuntimeError("missing SHA256SUMS")
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        digest, relative = line.split(None, 1)
        path = root / relative
        if not path.exists():
            raise RuntimeError(f"missing evidence file {relative}")
        actual = sha256(path)
        if actual != digest:
            raise RuntimeError(f"hash mismatch for {relative}")
