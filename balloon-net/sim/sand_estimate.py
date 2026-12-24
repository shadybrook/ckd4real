"""How much sand is left, with no load cell on board?

    python3 sim/sand_estimate.py          # -> out/sand_estimate.md, out/sand_estimate.svg

Three things the L1 board can actually measure, fused in a small particle filter:

  1. COUNTS. One magnet per rotor pocket -> one hall pulse per 0.62 g pocket emptied.
     Dead reckoning: grams = pulses x bench-calibrated grams per pocket. Precise from one
     dose to the next, but blind to a bias (damp or colder sand packs differently) and to
     a bridged hopper (rotor spins, pockets come up empty, pulses still count).
  2. DOSE RESPONSE. Dropping dm lightens the balloon. At float (film full) the ceiling
     rises dz = H * dm / M (density scale height H ~ 8 km at 12 km); while sinking, the
     climb rate changes. Either way GPS sees roughly 13 m per gram on a 640 g balloon.
     Noisy per dose (~1 g), but a run of doses that do nothing is caught quickly.
  3. DAILY CEILING. With the film full and the neck open, the balloon floats where
     rho_air * V * (1 - M_gas/M_air) = M. The launch mass is weighed, so the first
     afternoon's ceiling calibrates V; every later afternoon's ceiling gives total mass to
     ~0.75 % (~5 g). The confounder is air slowly diffusing into the hydrogen (lift factor
     falls ~1 %/day), which the filter estimates alongside the sand.

Particle state: grams-per-pocket bias b, air-ingress rate, sand left, hopper-bridged flag.
200 particles fit easily in the STM32WL; this script uses 3000 to show the ideal.
Assumed noise levels are marked ASSUMED: the first flights should measure them.
"""
from __future__ import annotations

import math
import os

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")

M0 = 643.0          # g, whole flight train at launch (weighed), without gas
SAND0 = 250.0       # g, weighed into the hopper
POCKET = 0.62       # g per pocket, nominal (cad/doser.py)
CAL_ERR = 0.01      # bench calibration: weigh 200 pockets of the flight sand -> +-1 %
POCKET_JITTER = 0.04  # pocket-to-pocket scatter, ASSUMED (bench test measures it)
LOW_LEVEL = 15.0    # g left below which pockets start coming up part-full (repose in the funnel)
SIGMA_DOSE = 1.0    # g, dose-response measurement noise, ASSUMED (GPS + air motion over 10 min)
SIGMA_CEIL = 0.0075  # relative, daily-ceiling noise: +-1.5 K day-to-day superheat at 220 K, ASSUMED
AIR_RATE = (1.0, 0.7)  # %/day air ingress into H2, prior mean and sd, ASSUMED
M_AIR, M_H2 = 28.96, 2.016
DAYS = 6           # long enough for every scenario's hopper to run dry
N_PART = 3000


def fill(r):
    return np.clip(r / LOW_LEVEL, 0.0, 1.0)


def lift_factor(air_frac):
    return 1.0 - ((1 - air_frac) * M_H2 + air_frac * M_AIR) / M_AIR


def schedule(rng):
    """Dose events (hours from a 06:00 launch, pockets). Like the sim's controller: a burst as the
    balloon cools at dusk, a few top-ups in the night. ~50 g/day, so the hopper runs dry on day 5-6."""
    ev = []
    for d in range(DAYS):
        t0 = 24 * d
        for k in range(17):                       # 17:00-21:00 local = 11-15 h after launch, every 15 min
            ev.append((t0 + 11 + 0.25 * k, 4))
        for t in np.sort(rng.uniform(15, 23, 5)):  # night top-ups
            ev.append((t0 + t, int(rng.integers(2, 5))))
    ceil = [(24 * d + 7.0) for d in range(DAYS)]   # 13:00 local each day
    return sorted(ev), ceil


def truth(scn, rng, ev, ceil):
    b = scn["b"]
    r, dropped, out = SAND0, 0.0, []
    blocked = scn.get("blocked", [])
    rate = scn["air"] / 100
    for t, n in ev:
        is_blocked = any(a <= t < z for a, z in blocked)
        dm = 0.0
        if not is_blocked:
            for _ in range(n):
                dm += POCKET * b * fill(r - dm) * max(0.0, 1 + rng.normal(0, POCKET_JITTER))
        dm = min(dm, r)
        r -= dm
        dropped += dm
        out.append(dict(t=t, n=n, dm=dm, r=r, dropped=dropped,
                        obs=dm + rng.normal(0, SIGMA_DOSE)))
    ce = []
    for t in ceil:
        dr = sum(o["dm"] for o in out if o["t"] < t)
        y = math.log((M0 - dr) / M0) - math.log(lift_factor(rate * t / 24) / lift_factor(0))
        ce.append(dict(t=t, y=y + rng.normal(0, SIGMA_CEIL * math.sqrt(2))))
    return out, ce


class Filter:
    def __init__(self, rng, cal):
        self.rng, self.cal = rng, cal
        self.b = rng.normal(1.0, 0.08, N_PART)
        self.rate = np.clip(rng.normal(*AIR_RATE, N_PART), 0, None) / 100
        self.r = np.full(N_PART, SAND0)
        self.blocked = np.zeros(N_PART, bool)
        self.w = np.full(N_PART, 1 / N_PART)

    def dose(self, n, obs):
        rng = self.rng
        start = ~self.blocked & (rng.random(N_PART) < 0.02)
        clear = self.blocked & (rng.random(N_PART) < 0.2)
        self.blocked = (self.blocked | start) & ~clear
        dm = np.zeros(N_PART)
        r = self.r.copy()
        for _ in range(n):
            d = self.cal * self.b * fill(r) * np.clip(1 + rng.normal(0, POCKET_JITTER, N_PART), 0, None)
            d = np.where(self.blocked, 0.0, d)
            r -= d
            dm += d
        self.r = np.clip(r, 0, None)
        self._weigh(np.exp(-0.5 * ((obs - dm) / SIGMA_DOSE) ** 2))

    def ceiling(self, t, y):
        pred = np.log((M0 - (SAND0 - self.r)) / M0) - np.log(lift_factor(self.rate * t / 24) / lift_factor(0))
        self._weigh(np.exp(-0.5 * ((y - pred) / (SIGMA_CEIL * math.sqrt(2))) ** 2))

    def _weigh(self, like):
        self.w *= like + 1e-300
        self.w /= self.w.sum()
        if 1 / np.sum(self.w ** 2) < N_PART / 2:
            pos = (np.arange(N_PART) + self.rng.random()) / N_PART
            idx = np.minimum(np.searchsorted(np.cumsum(self.w), pos), N_PART - 1)
            self.b = self.b[idx] + self.rng.normal(0, 0.004, N_PART)
            self.rate = np.clip(self.rate[idx] + self.rng.normal(0, 0.0003, N_PART), 0, None)
            self.r, self.blocked = self.r[idx], self.blocked[idx]
            self.w = np.full(N_PART, 1 / N_PART)

    def summary(self):
        o = np.argsort(self.r)
        c = np.cumsum(self.w[o])
        q = lambda p: float(self.r[o][min(np.searchsorted(c, p), N_PART - 1)])
        return float(np.sum(self.w * self.r)), q(0.05), q(0.95), float(np.sum(self.w * self.blocked)), \
            float(np.sum(self.w * self.b))


SCENARIOS = [
    dict(key="nominal", name="Nominal: bench-calibrated sand", b=1.0, air=1.0),
    dict(key="damp", name="Sand packs 12 % lighter in flight", b=0.88, air=1.0),
    dict(key="bridge", name="Hopper bridges for 3 h on day 2", b=1.0, air=1.0, blocked=[(24 * 2 + 11.5, 24 * 2 + 14.5)]),
    dict(key="air", name="Fast air ingress (2.5 %/day)", b=0.94, air=2.5),
]


def run(scn, seed=7):
    rng = np.random.default_rng(seed)
    ev, ceil = schedule(rng)
    tr, ce = truth(scn, rng, ev, ceil)
    cal = POCKET * (1 + rng.normal(0, CAL_ERR))
    f = Filter(rng, cal)
    rc = SAND0
    rows, ci, detect = [], 0, None
    for o in tr:
        while ci < len(ce) and ce[ci]["t"] <= o["t"]:
            f.ceiling(ce[ci]["t"], ce[ci]["y"])
            ci += 1
        for _ in range(o["n"]):
            rc = max(0.0, rc - cal * fill(rc))
        f.dose(o["n"], o["obs"])
        mean, lo, hi, pb, b = f.summary()
        in_block = any(a <= o["t"] < z for a, z in scn.get("blocked", []))
        if in_block and detect is None and pb > 0.8:
            detect = o["t"] - scn["blocked"][0][0]
        rows.append(dict(t=o["t"], true=o["r"], count=rc, est=mean, lo=lo, hi=hi, pb=pb, b=b))
    return rows, detect


def checkpoint(rows, t):
    return min(rows, key=lambda r: abs(r["t"] - t))


def reserve_check(rows, reserve=20.0):
    """When each estimator says 'reserve reached', how much sand is really left?"""
    out = {}
    for k in ("count", "est"):
        hit = next((r for r in rows if r[k] <= reserve), None)
        out[k] = hit["true"] if hit else None
    hit = next((r for r in rows if r["lo"] <= reserve), None)   # cautious: 5 % chance it is already below
    out["lo"] = hit["true"] if hit else None
    return out


def svg(results, path):
    W, H, PW, PH, ML, MT = 680, 545, 290, 175, 50, 50
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="system-ui,sans-serif" font-size="11">',
         '<rect width="100%" height="100%" fill="white"/>']
    for i, (scn, rows, _) in enumerate(results):
        ox, oy = ML + (i % 2) * (PW + 50), MT + (i // 2) * (PH + 70)
        X = lambda t: ox + t / (24 * DAYS) * PW
        Y = lambda g: oy + PH - g / 260 * PH
        s.append(f'<text x="{ox}" y="{oy - 10}" font-size="12" font-weight="500">{scn["name"]}</text>')
        s.append(f'<rect x="{ox}" y="{oy}" width="{PW}" height="{PH}" fill="none" stroke="#ccc"/>')
        for g in (0, 100, 200):
            s.append(f'<text x="{ox - 6}" y="{Y(g) + 4}" text-anchor="end" fill="#666">{g}</text>')
        for d in range(DAYS + 1):
            s.append(f'<text x="{X(24 * d)}" y="{oy + PH + 14}" text-anchor="middle" fill="#666">{d}</text>')
        for a, z in scn.get("blocked", []):
            s.append(f'<rect x="{X(a)}" y="{oy}" width="{X(z) - X(a)}" height="{PH}" fill="#fde68a" opacity="0.6"/>')
        band = [(X(r["t"]), Y(r["hi"])) for r in rows] + [(X(r["t"]), Y(r["lo"])) for r in reversed(rows)]
        s.append('<polygon fill="#99f6e4" opacity="0.6" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in band) + '"/>')
        for k, col, dash in (("true", "#111", ""), ("count", "#d97706", ' stroke-dasharray="5 3"'), ("est", "#0f766e", "")):
            pts = " ".join(f"{X(r['t']):.1f},{Y(r[k]):.1f}" for r in rows)
            s.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.6"{dash} points="{pts}"/>')
    ly = H - 22
    s.append(f'<text x="{ML}" y="16" fill="#666">grams of sand left (y) against days since launch (x)</text>')
    for k, (lab, col) in enumerate((("true", "#111"), ("hall counts only", "#d97706"),
                                    ("counts + altitude filter", "#0f766e"), ("filter 90 % band", "#99f6e4"),
                                    ("hopper bridged", "#fde68a"))):
        x = ML + (0, 50, 165, 315, 425)[k]
        s.append(f'<rect x="{x}" y="{ly - 8}" width="14" height="8" fill="{col}"/><text x="{x + 18}" y="{ly}">{lab}</text>')
    s.append("</svg>")
    open(path, "w").write("\n".join(s))


def main():
    os.makedirs(OUT, exist_ok=True)
    results = [(scn, *run(scn)) for scn in SCENARIOS]
    svg(results, os.path.join(OUT, "sand_estimate.svg"))
    L = ["# Sand left without a load cell (generated by `sim/sand_estimate.py`)", "",
         "![sand estimate](sand_estimate.svg)", "",
         "| scenario | day 2 noon: true / counts / filter (90 %) | when 'reserve 20 g' is called, true sand left: counts / filter / filter, cautious | bridging caught after |",
         "|---|---|---|---|"]
    for scn, rows, det in results:
        c = checkpoint(rows, 24 * 2 + 6)
        rc = reserve_check(rows)
        f = lambda v: "never" if v is None else f"{v:.0f} g"
        L.append(f"| {scn['name']} | {c['true']:.0f} / {c['count']:.0f} / {c['est']:.0f} ({c['lo']:.0f}–{c['hi']:.0f}) g "
                 f"| {f(rc['count'])} / {f(rc['est'])} / {f(rc['lo'])} | "
                 f"{'—' if not scn.get('blocked') else ('not caught' if det is None else f'{det * 60:.0f} min')} |")
    L += ["", "Reading the table: 'counts' trusts the hall pulses; 'filter' also uses each dose's altitude response "
          "and the daily ceiling. A reserve call with much more than 20 g truly left wastes ballast; one with less "
          "means the balloon may run dry before it knows.", "",
          f"Assumptions (ASSUMED values to measure on the first flights): pocket scatter {POCKET_JITTER:.0%}, bench "
          f"calibration {CAL_ERR:.0%}, dose-response noise {SIGMA_DOSE} g, daily-ceiling noise {SIGMA_CEIL:.2%}, "
          f"air ingress {AIR_RATE[0]} ± {AIR_RATE[1]} %/day, pockets part-fill below {LOW_LEVEL:.0f} g."]
    open(os.path.join(OUT, "sand_estimate.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
