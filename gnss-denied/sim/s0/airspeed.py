"""Second source of motion when the odometry is lost: the drone's own drag. Marks and assumptions: results/airspeed/PASS_MARKS.md

The accelerometer across the thrust feels only the air: a = -c (v - wind) + bias. While the odometry works, c, the wind and the bias are learnt from it. After the loss the
velocity is carried on from acceleration and attitude, and held by the drag reading plus the wind last known. Per axis (east, north) a filter with velocity, steady wind, gust, tilt error.
Usage: python airspeed.py --flights 0 200 [--wind 3 6 9 12] [--hard] [--save FILE]"""
import argparse
import json
import math

import numpy as np

DT, KEEP, BEFORE, AFTER, H = 0.02, 5, 180.0, 120.0, 100.0                         # simulated at 50 Hz, filtered at 10 Hz; height above ground, m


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
    return dict(v=v[:, KEEP - 1::KEEP], psi=q(psi), body=q(body), acc=q(acc), odo=q(odo))


def learn(f, upto):
    """c, wind and bias of every flight from the last two minutes with odometry."""
    a = max(0, upto - 1200); cp, sp = np.cos(f["psi"][:, a:upto]), np.sin(f["psi"][:, a:upto]); v, b = f["odo"][:, a:upto], f["body"][:, a:upto]; ob = np.stack([cp * v[..., 0] + sp * v[..., 1], -sp * v[..., 0] + cp * v[..., 1]], -1); z, o = np.zeros_like(cp), np.ones_like(cp)
    A = np.concatenate([np.stack([-ob[..., 0], cp, sp, o, z], -1), np.stack([-ob[..., 1], -sp, cp, z, o], -1)], 1); y = np.concatenate([b[..., 0], b[..., 1]], 1); prior = np.array([0.3, 0, 0, 0, 0]); lam = 100 * (0.2 / np.array([0.15, 3, 3, 0.1, 0.1])) ** 2 / 10
    M = A.transpose(0, 2, 1) @ A + np.diag(lam); x = np.linalg.solve(M, (A.transpose(0, 2, 1) @ y[..., None])[..., 0] + lam * prior); res = np.sqrt(((y - (A @ x[..., None])[..., 0]) ** 2).mean(1)); c = np.maximum(x[:, 0], 0.08)
    return c, x[:, 1:3] / c[:, None], x[:, 3:], res / c


def run(f, use=True):
    """Velocity after the loss and what the filter claims (1 sigma). use=False: acceleration and attitude alone."""
    m, n = f["v"].shape[:2]; dt = DT * KEEP; cut = int(BEFORE / dt); c, wind, bias, gust = learn(f, cut); cp, sp = np.cos(f["psi"]), np.sin(f["psi"]); b = f["body"] - bias[:, None]; air = -np.stack([cp * b[..., 0] - sp * b[..., 1], sp * b[..., 0] + cp * b[..., 1]], -1) / c[:, None, None]
    tg, tt, st = 15.0, 60.0, 9.81 * math.radians(0.7); sg = np.clip(gust, 0.2, None); W = np.linalg.norm(wind, axis=1); X = np.zeros((m, 4, 2)); X[:, 0], X[:, 1] = f["odo"][:, 0], wind; P = np.zeros((m, 4, 4)); P[:, 0, 0], P[:, 1, 1], P[:, 2, 2], P[:, 3, 3] = 0.04, 1.0, sg ** 2, st ** 2
    ag, at = math.exp(-dt / tg), math.exp(-dt / tt); F = np.diag([1.0, 1.0, ag, at]); F[0, 3] = -dt; Q = np.zeros((m, 4, 4)); Q[:, 0, 0] = (0.05 * dt) ** 2 + 1e-4 * dt; Q[:, 1, 1] = 2 * (0.15 * W + 0.1) ** 2 / 300.0 * dt; Q[:, 2, 2] = sg ** 2 * (1 - ag ** 2); Q[:, 3, 3] = st ** 2 * (1 - at ** 2); ha, ho = np.array([1.0, -1.0, -1.0, 0.0]), np.array([1.0, 0, 0, 0]); ra = (0.05 / c) ** 2 + (0.1 * np.maximum(W, 3.0)) ** 2 * 0.1; est, sig = np.zeros((m, n, 2)), np.zeros((m, n))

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


def score(first, last, winds, hard=False):
    out = []
    for w in winds:
        f = flights(first, last, w, hard); row = dict(wind=w, flights=last - first)
        for name, use in (("drag", True), ("alone", False)):
            est, sig, cut = run(f, use); e = np.abs(est - f["v"]); row[name] = {str(T): [round(float(np.quantile(e[:, cut + int(T / (DT * KEEP)) - 1], 0.683)), 2), round(float(np.quantile(e[:, cut + int(T / (DT * KEEP)) - 1], 0.95)), 2)] for T in (5, 10, 30, 60, 120)}; k = np.array([cut + int(T / (DT * KEEP)) - 1 for T in (5, 10, 30, 60, 120)]); r = e[:, k] / sig[:, k, None]; row[name]["within 2, 3 claimed"] = [round(float((r < 2).mean()), 4), round(float((r < 3).mean()), 4)]; row[name]["claimed at 60 s, median"] = round(float(np.median(sig[:, k[3]])), 2)
        out.append(row)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--flights", type=int, nargs=2, default=(0, 200)); ap.add_argument("--wind", type=float, nargs="+", default=(3, 6, 9, 12)); ap.add_argument("--hard", action="store_true"); ap.add_argument("--save"); a = ap.parse_args(); R = score(*a.flights, a.wind, a.hard)
    for r in R:
        print(f"wind {r['wind']:g} m/s, {r['flights']} flights"); [print(f"   {k:6s}", r[k]) for k in ("drag", "alone")]
    if a.save:
        json.dump(R, open(a.save, "w"), indent=1)
