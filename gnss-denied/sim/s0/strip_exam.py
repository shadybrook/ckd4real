"""Strips for the locked exam (owner's decision 2026-12-24, results/strips/PASS_MARKS.md). Calls the dev tools' own functions with their constants; prints no result of a test site.

Usage: python strip_exam.py build --work DIR --patches DIR --sites ... [--loops 0 1 ..] [--workers N]     ground check, surfaces, decisions, flights with strips
       python strip_exam.py same  --work DIR --against DIR --sites ... [--loops ...]                       dev rehearsal: flights with strips identical to stored ones?
       python strip_exam.py table --flights DIR [DIR ...]                                                  all 150 flights -> results/strips/exam_strips.npz"""
import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

import attitude
import evaluate_gauntlet as eg
import nav_system_s1strips as cand
import seq_fuse
import seq_ground
import seq_surfaces
from evaluate_v2 import load

FIX = ["v2_est_x", "v2_est_y", *attitude.FIELDS]


def ground(a):
    if not (Path(a[1]) / f"{a[0]}.npz").exists():
        seq_ground.job(a)
    return "ground check " + a[0]


def one(a):
    site, loop, work = a; w = Path(work); p = w / "surf" / site / f"{loop}.npz"
    if not (w / "flights" / site / loop / "metrics.json").exists():
        if not p.exists():
            seq_surfaces.job((site, loop, w / "surf", 2, 0, (0.0, 0.0)))
        seq_fuse.decide_loop((site, loop, w / "surf", w / "decided", seq_fuse.SEQ, w / "ground", seq_fuse.RULE, 1.0))
        seq_fuse.fuse_loop((site, loop, w / "decided", w / "flights", seq_fuse.SCORE_MIN, seq_fuse.EVERY_M, 0, 1.0)); p.unlink()
    return f"{site} {loop}"


def strips(exam, rows, name):
    """Rows of the table. Everything that is not a strip must be the exam's flight, to the bit."""
    assert len(exam) == len(rows), name; out = []
    for i, (b, q) in enumerate(zip(exam, rows)):
        if q["fix_source"] == "seq":
            assert all(b[c] == q[c] for c in ("t", "odo_x", "odo_y", "true_x", "true_y", "prior_x", "prior_y")), (name, i); out.append([i, *(q[c] for c in FIX)])
        else:
            assert all(b[c] == q[c] for c in b if c in eg.VISIBLE or c.startswith(("true", "prior"))), (name, i)
    return np.array(out, float).reshape(-1, 1 + len(FIX))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["build", "same", "table"]); ap.add_argument("--work"); ap.add_argument("--patches"); ap.add_argument("--against"); ap.add_argument("--flights", nargs="+")
    ap.add_argument("--sites", nargs="+"); ap.add_argument("--loops", type=int, nargs="+", default=list(range(6))); ap.add_argument("--workers", type=int, default=3); a = ap.parse_args(); t0 = time.time()
    if a.what == "build":
        seq_surfaces.PATCHES = seq_fuse.PATCHES = Path(a.patches); (Path(a.work) / "ground").mkdir(parents=True, exist_ok=True)
        with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            for r in pool.imap_unordered(ground, [(s, str(Path(a.work) / "ground")) for s in a.sites]):
                print(r, f"{time.time() - t0:.0f} s", flush=True)
            for r in pool.imap_unordered(one, [(s, f"loop{k:03d}", a.work) for s in a.sites for k in a.loops]):
                print(r, f"{time.time() - t0:.0f} s", flush=True)
    elif a.what == "same":
        for s in a.sites:
            for k in a.loops:
                x, y = (Path(d) / s / f"loop{k:03d}" / "frames.csv" for d in (Path(a.work) / "flights", a.against)); print(s, k, "identical file" if x.read_bytes() == y.read_bytes() else "DIFFERS", sum(r["fix_source"] == "seq" for r in load(x)), "strips")
    else:
        T = {}
        for s in json.loads(eg.LOCK.read_text())["sites"]:
            for p in sorted((eg.GAUNTLET / s).glob("loop*")):
                exam = load(p / "frames.csv"); q = [Path(d) / s / p.name / "frames.csv" for d in a.flights]; q = [x for x in q if x.exists()]; assert len(q) == 1, (s, p.name, len(q)); k = cand.key(exam); assert k not in T, "two flights with one key"
                T[k] = strips(exam, load(q[0]), f"{s} {p.name}")
        np.savez_compressed(cand.TABLE, **T); print(len(T), "flights in the table; outside strips every frame is the exam's, to the bit")


if __name__ == "__main__":
    main()
