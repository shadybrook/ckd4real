"""Warning of a wet lens: spots that stay put while the ground moves. It only warns; front end and filter do not know of it. Marks: results/weather/PASS_MARKS.md.

The pictures are those of the flights: the simulator runs again with the same seeds, only the matcher is left out (it draws no random numbers).
Usage: python weather_lens.py tune   (stores r000, r001, r010, clear and 15 %)  |  python weather_lens.py try --number 2 [--places ...] [--push]  |  python weather_lens.py report --number 1"""
import argparse
import json
import time
from multiprocessing import Pool

import weather_fly as wf                                                        # first: one OpenCV thread, work folders
import cv2
import numpy as np

import gauntlet
import india
import realism
import run_s0

TUNE, STORE, OUT = ("r000", "r001", "r010"), wf.WORK / "lens", wf.OUT / "lens"
WET = dict(lens_drops=0.15)
# Set on the tuning flights only. Try 1 used another rule (an average over 80 pictures): commit "wet-lens settings fixed before try 1"
START, BLOCK, BLOCKS, QUIET, REF_PCT, FLOOR, SHARE_ON, MEAN = 5, 10, 16, 0.3, 80, 0.3, 0.015, 80
NOISE = 65025 / 4 * 0.0659                                                      # sensor noise left at half size in the band of detail, times (2e-5 + 2e-4 x brightness)


def more_sites():
    """Ten wave-1 sites outside the 24, for tuning only. Drawn with a fixed seed; nothing about them is looked at."""
    pool = {}
    for q in json.loads((wf.ROOT / "data" / "random_sites.json").read_text())["sites"]:
        p = wf.WAVE1 / f"{q['name']}.json"; w = json.loads(p.read_text()) if q["set"] == "wave" and p.exists() else {}
        if w.get("flights") and len(w["flights"]) >= wf.LOOPS and w["map_status"] == "certified" and q["name"] not in wf.wave_sites():
            pool[q["name"]] = q
    return {n: pool[n] for n in sorted(np.random.default_rng(20261225).choice(sorted(pool), 10, replace=False))}


class Lens:
    """Feed every picture (8 bit). on: the warning. share: part of the picture that showed no fine detail in any of the last BLOCKS blocks of BLOCK pictures.

    Every picture is measured against its own detail, so one strong picture cannot make the rest look quiet; smooth ground moves on, a drop does not."""

    def __init__(self):
        self.i, self.n, self.sum, self.m, self.quiet, self.share, self.on = 0, 0, 0.0, None, [], 0.0, False

    @staticmethod
    def half(img):
        return cv2.resize(img.astype(np.float32), None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)

    def __call__(self, img):
        h = img if img.dtype == np.float32 else self.half(img); g = lambda x, s: cv2.GaussianBlur(x, (0, 0), s); d = g(h, 1.0) - g(h, 4.0); self.i += 1   # drop: nothing this fine passes it
        self.m = d.copy() if self.m is None else self.m + max(1 / self.i, 1 / MEAN) * (d - self.m)                                                         # what never moves: edges of drops
        if self.i <= START:
            return self.on
        e = np.maximum(g((d - self.m) ** 2, 2.0) - NOISE * (2e-5 + 2e-4 * g(h, 2.0) / 255), 0); ref = float(np.percentile(e, REF_PCT))
        if ref < FLOOR:                                                         # no detail or no motion: nothing can be said, keep the last word
            return self.on
        self.sum = self.sum + np.minimum(e / ref, 1); self.n += 1
        if self.n == BLOCK:
            self.quiet = (self.quiet + [self.sum / BLOCK < QUIET])[-BLOCKS:]; self.sum, self.n = 0.0, 0
            if len(self.quiet) == BLOCKS:
                self.share = float(cv2.morphologyEx(np.logical_and.reduce(self.quiet).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).mean()); self.on = self.share >= SHARE_ON
        return self.on


def look(job, label, spec, see):
    """Every picture of the flight, as flown, goes to see(img)."""
    name, k, height, _ = job; root = wf.WORK / "lens_raw" / label.replace(" ", "_"); keep = run_s0.map_fix_both, run_s0.metrics; cv2.setNumThreads(1); run_s0.AGL_OVER_HIGHEST_M = float(height)

    def no_match(img, *a, **kw):
        see(img); return dict(est_xy=None, accepted=False, reason="", correlation=None), dict(est_xy=None, reason="")
    run_s0.map_fix_both, run_s0.metrics = no_match, lambda rows, tf: dict(max_render_residual_m=max(r["render_residual_m"] for r in rows))
    try:
        with realism.flying(spec, k):
            st = gauntlet.task((name, k, str(root), 2.0, None, None))
    finally:
        run_s0.map_fix_both, run_s0.metrics = keep
    d = root / name / f"loop{k:03d}"; assert st[2] == "ok", (d / "error.txt").read_text()[-900:] if (d / "error.txt").exists() else st
    wf.shutil.rmtree(d)


def store(a):
    job, label, spec = a; P = []; look(job, label, spec, lambda img: P.append(np.round(Lens.half(img) * 64).astype(np.uint16))); STORE.mkdir(parents=True, exist_ok=True)
    np.save(STORE / f"{job[0]}_{job[1]}_{label}.npy", np.stack(P)); return job[1], label, len(P)


def judge(a):
    job, label, spec = a; L = Lens(); on, share = [], []

    def see(img):
        on.append(bool(L(img))); share.append(round(L.share, 4))
    look(job, label, spec, see); first = on.index(True) if any(on) else None
    return dict(name=job[0], k=job[1], case=label, pictures=len(on), on=int(sum(on)), first_s=None if first is None else first / 2, share_max=max(share), share_median=float(np.median(share[START + BLOCK * BLOCKS:] or [0])))


def cases(place):
    if not place.startswith("VER"):
        return [("clear", None)]
    c = [("clear", None), ("D15", WET)]
    if place == "VER-1":
        c += [(q, wf.CONDITIONS["rain"][q]) for q in ("D5", "D30", "D55")] + [("gusts L3", wf.CONDITIONS["gusts"]["L3"]), ("fog V0.5", wf.CONDITIONS["fog"]["V0.5"]), ("water F30", wf.CONDITIONS["water"]["F30"])]
    return c


def report(d):
    R = [r for p in sorted(d.glob("*.json")) for r in json.loads(p.read_text())]; n = lambda c, f: [r for r in R if r["case"] == c and f(r)]; soon = lambda r: r["first_s"] is not None and r["first_s"] <= 120
    wet, clear = n("D15", lambda r: 1), n("clear", lambda r: 1); f1, f2 = n("D15", soon), n("clear", lambda r: r["on"])
    L = [f"# Wet lens, {d.name}", "", "Settings: " + ", ".join(f"{q} {globals()[q]}" for q in ("START", "BLOCK", "BLOCKS", "QUIET", "REF_PCT", "FLOOR", "SHARE_ON", "MEAN")) + ".", "",
         f"**L1, lenses 15 % covered found within 120 s:** {len(f1)} of {len(wet)}, {'met' if len(wet) == 48 and len(f1) >= 44 else 'MISSED' if len(wet) == 48 else 'not complete'}.", "",
         f"**L2, clear flights with a false alarm:** {len(f2)} of {len(clear)}, {'not complete' if len(clear) < 90 else 'met' if not f2 else 'MISSED'}. Pictures with a false warning: {sum(r['on'] for r in clear)} of {sum(r['pictures'] for r in clear)}.", "",
         "| Case | Flights | Warned within 120 s | Warned at all | Time to the warning, median / longest (s) | Quiet share of the picture, median / largest |", "|---|---|---|---|---|---|"]
    for c in dict.fromkeys(r["case"] for r in R):
        q = n(c, lambda r: 1); t = [r["first_s"] for r in q if r["first_s"] is not None]
        L.append(f"| {c} | {len(q)} | {sum(map(soon, q))} | {len(t)} | " + (f"{np.median(t):.0f} / {max(t):.0f}" if t else "-") + f" | {100 * np.median([r['share_median'] for r in q]):.1f} / {100 * max(r['share_max'] for r in q):.1f} % |")
    L += ["", "Misses and false alarms: " + ("; ".join(f"{r['name']} {r['k']} {r['case']} (first {r['first_s']} s, largest share {100 * r['share_max']:.1f} %)" for r in wet + clear if (r in f2) or (r in wet and r not in f1)) or "none") + "."]
    (d.parent / f"{d.name}.md").write_text("\n".join(L) + "\n"); print("\n".join(L), flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["tune", "try", "report"]); ap.add_argument("--number", type=int, choices=[1, 2]); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--places", nargs="+"); ap.add_argument("--push", action="store_true"); a = ap.parse_args(); t0 = time.time()
    if a.what == "report":
        return report(OUT / f"try{a.number}")
    if a.what == "tune":
        every = {**wf.wave_sites(), **more_sites()}; extra = list(more_sites()); wf.wave_sites = lambda: every
    for place in [q for q in (*TUNE, *extra) if not list(STORE.glob(f"{q}_*"))] if a.what == "tune" else a.places or [*wf.BLOCKS, *(s for s in wf.wave_sites() if s not in TUNE)]:
        d = OUT / f"try{a.number}"
        if a.what == "try" and (d / f"{place}.json").exists():
            continue
        jobs = wf.prepare(place); todo = [(j, c, s) for c, s in ((("clear", None), ("D15", WET)) if a.what == "tune" else cases(place)) for j in jobs]
        with Pool(a.workers) as pool:
            R = pool.map(store if a.what == "tune" else judge, todo, chunksize=1)
        wf.clean(jobs, True); print(f"{place}: {len(R)} flights, total {(time.time() - t0) / 60:.0f} min", flush=True)
        if a.what == "try":
            d.mkdir(parents=True, exist_ok=True); (d / f"{place}.json").write_text(json.dumps(R, indent=0))
            if a.push:
                wf.push(f"gnss-denied weather: wet lens, try {a.number}, {place}")
    if a.what == "try" and not a.places:
        report(OUT / f"try{a.number}")


if __name__ == "__main__":
    main()
