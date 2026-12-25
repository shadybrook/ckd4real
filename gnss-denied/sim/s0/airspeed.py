"""Second source of motion when the odometry is lost: the drone's own drag. Marks and assumptions: results/airspeed/PASS_MARKS.md

The accelerometer across the thrust feels only the air: a = -c (v - wind) + bias. While the odometry works, c, the wind and the bias are learnt from it. After the loss the
velocity is carried on from acceleration and attitude, and held by the drag reading plus the wind last known. Per axis (east, north) a filter with velocity, steady wind, gust, tilt error.
Usage: python airspeed.py --flights 0 200 [--wind 3 6 9 12] [--hard] [--save FILE]"""
import argparse
import json
import math

import numpy as np

DT, KEEP, BEFORE, AFTER, H = 0.02, 5, 180.0, 120.0, 100.0                         # simulated at 50 Hz, filtered at 10 Hz; height above ground, m
WIDER = 1.3                                                                      # claimed error times this: drag and offset are taken as known by the filter, which they are not


def dryden(wind_20ft, height_m, airspeed, n, rng):
    """Along and across gust, low-altitude Dryden (MIL-F-8785C), as in realism.py of the weather branch, for many flights at once: (flights, n, 2)."""
    h = min(max(height_m, 3.05), 304.8) / 0.3048; q = 0.177 + 0.000823 * h; s = 0.1 * wind_20ft / q ** 0.4; L = h / q ** 1.2 * 0.3048; m = len(airspeed); out = np.zeros((m, n, 2)); a = np.exp(-airspeed / L * DT); b = np.sqrt(1 - a * a)
    for c in range(2):
        x, y = rng.standard_normal(m), np.zeros(m)
        for i in range(n):
            y = a * y + (1 - a) * x; x = a * x + b * rng.standard_normal(m); out[:, i, c] = s * (x if c == 0 else (math.sqrt(3) * x + (1 - math.sqrt(3)) * y) / math.sqrt(2))
    return out


def slow(m, n, sigma, tau, rng):
    a = math.exp(-DT / tau); b = sigma * math.sqrt(1 - a * a); x = sigma * rng.standard_normal((m, 2)); out = np.zeros((m, n, 2))
    for i in range(n):
        x = a * x + b * rng.standard_normal((m, 2)); out[:, i] = x
    return out


def flights(first, last, wind, hard=False):
    """Truth and sensors of flights first..last-1 in this wind class."""
    k = 2.0 if hard else 1.0; rng = np.random.default_rng([91, first, last, int(10 * wind), int(hard)]); m, n = last - first, int((BEFORE + AFTER) / DT); t = np.arange(n) * DT
    speed = rng.uniform(4, 10, m); psi = np.zeros((m, n))
    for i in range(m):                                                           # legs of 15 to 60 s with turns of 60 to 120 degrees at 20 deg/s
        p, at = rng.uniform(0, 2 * math.pi), 0.0
        rate = np.zeros(n)
        while at < t[-1]:
            at += rng.uniform(15, 60); d = math.radians(rng.uniform(60, 120)) * rng.choice((-1, 1)); T = abs(d) / math.radians(20); rate[(t >= at) & (t < at + T)] = math.copysign(math.radians(20), d); at += T
        psi[i] = p + np.cumsum(rate) * DT
    b = rng.uniform(0, 2 * math.pi, m); W = wind * np.stack([np.cos(b), np.sin(b)], 1)[:, None] + slow(m, n, 0.15 * k * wind, 300.0, rng); g = dryden(wind, H, np.hypot(speed, wind), n, rng); cb, sb = np.cos(b)[:, None], np.sin(b)[:, None]; g = np.stack([g[..., 0] * cb - g[..., 1] * sb, g[..., 0] * sb + g[..., 1] * cb], -1)
    c1, c2 = rng.uniform(0.2, 0.5, m)[:, None, None], rng.uniform(0, 0.02, m)[:, None, None]; v = speed[:, None, None] * np.stack([np.cos(psi), np.sin(psi)], -1); x, dv = np.zeros((m, 2)), np.zeros((m, 2)); D = np.zeros((m, n, 2))
    for i in range(n):                                                           # gusts push it, its own control brings it back (as in realism.py)
        dv = dv + DT * (c1[:, 0] * g[:, i] - 1.4 * dv - x); x = x + DT * dv; D[:, i] = dv
    v = v + D; air = v - W - g; drag = -(c1 + c2 * np.linalg.norm(air, axis=-1, keepdims=True)) * air; cp, sp = np.cos(psi), np.sin(psi)
    body = np.stack([cp * drag[..., 0] + sp * drag[..., 1], -sp * drag[..., 0] + cp * drag[..., 1]], -1) + rng.normal(0, math.hypot(0.05, 9.81 * math.radians(0.5)), (m, 1, 2)) + rng.normal(0, 0.1, (m, n, 2))   # sensor offset, thrust 0.5 deg off, vibration
    acc = np.gradient(v, DT, axis=1) + slow(m, n, 9.81 * math.radians(0.7 * k), 60.0, rng) + rng.normal(0, 0.1, (m, n, 2))                                                                                 # tilt known to 0.7 deg
    e, r = rng.normal(0, 0.015, (m, 1, 1)), rng.normal(0, math.radians(1.5), m)[:, None]; odo = (1 + e) * np.stack([np.cos(r) * v[..., 0] - np.sin(r) * v[..., 1], np.sin(r) * v[..., 0] + np.cos(r) * v[..., 1]], -1) + rng.normal(0, 0.1, (m, n, 2))
    q = lambda a: a[:, :n // KEEP * KEEP].reshape(m, n // KEEP, KEEP, *a.shape[2:]).mean(2)
    cut = int(BEFORE / DT); truth = dict(c1=c1[:, 0, 0], c2=c2[:, 0, 0], wind=W[:, cut], total=(W + g)[:, KEEP - 1::KEEP], slow=W[:, KEEP - 1::KEEP])      # for studies of the limits only, never given to the filter
    return dict(truth=truth, v=v[:, KEEP - 1::KEEP], psi=q(psi), body=q(body), acc=q(acc), odo=q(odo))


def model(p, cp, sp, v):
    """Reading across the thrust (forward, left) for drag c1 + c2 |air|, wind, offset: p = c1, c2, wind east, wind north, offset forward, offset left."""
    a = v - p[:, None, 2:4]; k = p[:, 0, None] + p[:, 1, None] * np.linalg.norm(a, axis=-1)
    return np.stack([-k * (cp * a[..., 0] + sp * a[..., 1]) + p[:, 4, None], -k * (-sp * a[..., 0] + cp * a[..., 1]) + p[:, 5, None]], -1)


PRIOR, WIDE = np.array([0.3, 0.01, 0.0, 0.0, 0.0, 0.0]), np.array([0.15, 0.01, 10.0, 10.0, 0.1, 0.1])


def learn(f, upto):
    """Drag, wind and offset of every flight from the last two minutes with odometry (Gauss-Newton, priors above), and what is left over."""
    a = max(0, upto - 1200); cp, sp, v, y = np.cos(f["psi"][:, a:upto]), np.sin(f["psi"][:, a:upto]), f["odo"][:, a:upto], f["body"][:, a:upto]; m = len(v); p = np.tile(PRIOR, (m, 1)); lam = 10 * (0.3 / WIDE) ** 2      # ten readings in a row count as one
    for _ in range(8):
        r = (y - model(p, cp, sp, v)).reshape(m, -1); J = np.stack([(model(p + h * np.eye(6)[k], cp, sp, v) - model(p, cp, sp, v)).reshape(m, -1) / h for k, h in enumerate((1e-4, 1e-4, 1e-3, 1e-3, 1e-4, 1e-4))], -1)
        p = p + np.linalg.solve(J.transpose(0, 2, 1) @ J + np.diag(lam), J.transpose(0, 2, 1) @ r[..., None] + (lam * (PRIOR - p))[..., None])[..., 0]; p[:, 0] = np.maximum(p[:, 0], 0.08); p[:, 1] = np.clip(p[:, 1], 0, 0.03)
    left = np.sqrt((((y - model(p, cp, sp, v)) ** 2).mean((1, 2)))); s = np.linalg.norm(v - p[:, None, 2:4], axis=-1).mean(1); return p[:, :2], p[:, 2:4], p[:, 4:], left / (p[:, 0] + 2 * p[:, 1] * s)


def airspeed(b, c):
    """Air velocity (forward, left) from the reading without offset: solves c1 s + c2 s2 = |b|."""
    n = np.linalg.norm(b, axis=-1, keepdims=True); c1, c2 = c[:, None, None, 0], np.maximum(c[:, None, None, 1], 1e-6); s = (-c1 + np.sqrt(c1 ** 2 + 4 * c2 * n)) / (2 * c2); return -b * s / np.maximum(n, 1e-9)


def run(f, use=True):
    """Velocity after the loss and what the filter claims (1 sigma). use=False: acceleration and attitude alone."""
    m, n = f["v"].shape[:2]; dt = DT * KEEP; cut = int(BEFORE / dt); c, wind, bias, gust = learn(f, cut); cp, sp = np.cos(f["psi"]), np.sin(f["psi"]); b = airspeed(f["body"] - bias[:, None], c); air = np.stack([cp * b[..., 0] - sp * b[..., 1], sp * b[..., 0] + cp * b[..., 1]], -1)
    tg, tt, st = 15.0, 60.0, 9.81 * math.radians(0.7); sg = np.clip(gust, 0.2, None); W = np.linalg.norm(wind, axis=1); X = np.zeros((m, 4, 2)); X[:, 0], X[:, 1] = f["odo"][:, 0], wind; P = np.zeros((m, 4, 4)); P[:, 0, 0], P[:, 1, 1], P[:, 2, 2], P[:, 3, 3] = 0.04, 1.0, sg ** 2, st ** 2
    ag, at = math.exp(-dt / tg), math.exp(-dt / tt); F = np.diag([1.0, 1.0, ag, at]); F[0, 3] = -dt; Q = np.zeros((m, 4, 4)); Q[:, 0, 0] = (0.05 * dt) ** 2 + 1e-4 * dt; Q[:, 1, 1] = 2 * (0.15 * W + 0.1) ** 2 / 300.0 * dt; Q[:, 2, 2] = sg ** 2 * (1 - ag ** 2); Q[:, 3, 3] = st ** 2 * (1 - at ** 2); ha, ho = np.array([1.0, -1.0, -1.0, 0.0]), np.array([1.0, 0, 0, 0]); ra = (0.05 / c[:, 0]) ** 2 + (0.1 * np.maximum(W, 3.0)) ** 2 * 0.1; est, sig = np.zeros((m, n, 2)), np.zeros((m, n))

    def meas(X, P, h, z, r):
        S = np.einsum("i,mij,j->m", h, P, h) + r; K = P @ h / S[:, None]; return X + K[..., None] * (z - np.einsum("i,mij->mj", h, X))[:, None], P - K[..., None] * (P @ h)[:, None]
    for i in range(n):
        X = F @ X; X[:, 0] += f["acc"][:, i] * dt; P = F @ P @ F.T + Q
        if use:
            X, P = meas(X, P, ha, air[:, i], ra)
        if i < cut:
            X, P = meas(X, P, ho, f["odo"][:, i], 0.15 ** 2)
        est[:, i], sig[:, i] = X[:, 0], np.sqrt(P[:, 0, 0])
    return est, sig, cut


def score(first, last, winds, hard=False, block=200):
    """Pooled over blocks of flights. Carried off: distance the summed velocity error makes, what is left when the drone holds its place with this velocity."""
    out, dt, T = [], DT * KEEP, (5, 10, 30, 60, 120)
    for w in winds:
        row, got = dict(wind=w, flights=last - first), {}
        for a in range(first, last, block):
            f = flights(a, min(a + block, last), w, hard)
            for name, use in (("drag", True), ("alone", False)):
                est, sig, cut = run(f, use); k = np.array([cut + int(round(t / dt)) - 1 for t in T]); d = est - f["v"]; got.setdefault(name, []).append((np.abs(d[:, k]), WIDER * sig[:, k], np.linalg.norm(np.cumsum(d[:, cut:], 1)[:, [int(round(t / dt)) - 1 for t in (30, 60)]] * dt, axis=-1)))
        for name, g in got.items():
            e, sig, off = (np.concatenate(x) for x in zip(*g)); r = e / sig[..., None]
            row[name] = dict(error_68={str(t): round(float(np.quantile(e[:, i], 0.683)), 3) for i, t in enumerate(T)}, error_95={str(t): round(float(np.quantile(e[:, i], 0.95)), 2) for i, t in enumerate(T)}, within_3=round(float((r < 3).mean()), 4), within_2=round(float((r < 2).mean()), 4),
                             within_3_at={str(t): round(float((r[:, i] < 3).mean()), 4) for i, t in enumerate(T)}, claimed_60=round(float(np.median(sig[:, 3])), 2), carried_off_30_60={"median": np.round(np.median(off, 0), 1).tolist(), "95 %": np.round(np.quantile(off, 0.95, 0), 1).tolist()})
        out.append(row)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--flights", type=int, nargs=2, default=(0, 200)); ap.add_argument("--wind", type=float, nargs="+", default=(3, 6, 9, 12)); ap.add_argument("--hard", action="store_true"); ap.add_argument("--save"); a = ap.parse_args(); R = score(*a.flights, a.wind, a.hard)
    for r in R:
        print(f"wind {r['wind']:g} m/s, {r['flights']} flights"); [print(f"   {k:6s}", r[k]) for k in ("drag", "alone")]
    if a.save:
        json.dump(R, open(a.save, "w"), indent=1)
