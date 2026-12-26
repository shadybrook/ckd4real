"""The obstacle layer (layer.py, unchanged) with PX4 flying the drone: PX4 v1.18, its own simulator, OFFBOARD velocity commands. Marks: PX4_MARKS.md

Everything runs on simulated time: PX4 is frozen while the picture is drawn and the layer decides (as in px4/flight.py), so the speed of this machine plays no part.
GNSS off after take-off, PX4 lives on a VIO velocity in the drone's own axes (25 Hz, 0.1 m/s noise, constant error 0.1 m/s 1 sigma per axis) and gets no position at all. The layer
sees PX4's estimated velocity and attitude; the depth picture is drawn from the true pose, 15 a second, and used 0.12 s later (0.1 s picture, 0.02 s computing). Worlds are those of
sim.py, laid out from where the drone hovers, along the way it faces. Nothing stops the drone physically: a collision is a true distance below its radius, and ends the world.
World axes: x ahead, y left, z up.
Usage: python px4_fly.py step                      how PX4 follows velocity steps, against what the layer assumes
       python px4_fly.py fly --worlds 0 20 [--layer yes|no|judged|moving|wires|gentle|all|quick|low] [--fault none|picture] [--things] [--wires SHARE] [--save FILE] [--instance 0] [--mount DEG] [--record DIR]"""
import argparse
import json
import math
import os
import signal
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "px4")]
import extra                                                                     # noqa: E402
import wire_share                                                                # noqa: E402
import sim                                                                       # noqa: E402
from gentle import Gentle2, Gentle3                                              # noqa: E402
from moving import Avoid2                                                        # noqa: E402
from quick import Low3, Quick3                                                         # noqa: E402
from wires import Avoid3                                                         # noqa: E402
from layer import RADIUS, Avoid                                                  # noqa: E402
from sih import M, R_EARTH, Sih                                                  # noqa: E402

PIC_S, AGE_S, SPEED = 1 / 15, 0.12, 2.0
VEHICLE = dict(lag=0.3, rise=6.6, rise_gain=4.0)                                # measured on tuning flights, see PX4_MARKS.md
LAYERS = dict(moving=Avoid2, wires=Avoid3, gentle=Gentle2, all=Gentle3, quick=Quick3, low=Low3)
FLIP, CAM = np.diag([1.0, -1.0, -1.0]), np.array([[0.0, 0, 1], [1, 0, 0], [0, 1, 0]])      # NED to north-west-up; camera (right, down, ahead) to body (ahead, right, down)
PARAMS = dict(EKF2_EV_CTRL=4, EKF2_NOAID_TOUT=2000000, COM_RC_IN_MODE=4, NAV_RCL_ACT=0, NAV_DLL_ACT=0, MIS_TAKEOFF_ALT=5, COM_DISARM_PRFLT=-1, COM_OF_LOSS_T=1.0, MPC_XY_VEL_MAX=12, MPC_XY_CRUISE=8,
              MPC_XY_VEL_P_ACC=4, MPC_XY_VEL_I_ACC=1.5, MPC_TILTMAX_AIR=30)                            # with the standard 1.8 / 0.4 PX4 needs longer to stop at low speed than the layer reckons with, see PX4_MARKS.md


def rot(q):
    w, x, y, z = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


class Drone(Sih):
    """PX4 with a velocity command, its own estimates, and the truth, on simulated time."""

    def __init__(self, extra, instance, seed):
        os.environ["PX4_SIM_SPEED_FACTOR"] = str(SPEED); self.t, self.home, self.v, self.q, self.z, self.new, self.odo, self.mode, self.wind, self.clock, self.qs, self.vs = 0.0, None, None, None, 0.0, [], [], None, None, None, [], []
        self.rng = np.random.default_rng([6, seed]); self.bias = self.rng.normal(0, 0.1, 3); b, w = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0, 5); self.wind = (w * math.cos(b), w * math.sin(b)); super().__init__(dict(PARAMS, SIH_KDV=round(self.rng.uniform(0.2, 0.5), 2), SIH_WIND_N=round(self.wind[0], 2), SIH_WIND_E=round(self.wind[1], 2), **extra), instance)
        for msg in (M.MAVLINK_MSG_ID_LOCAL_POSITION_NED, M.MAVLINK_MSG_ID_ATTITUDE_QUATERNION):
            self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, msg, 1e6 / 50)

    def pump(self):
        for c in (self.cmd, self.sim):
            while (m := c.recv_match(blocking=False)) is not None:
                k = m.get_type()
                if k == "HIL_ACTUATOR_CONTROLS":
                    self.t = m.time_usec / 1e6                                   # HIL_STATE_QUATERNION carries no time; this one precedes it by at most 8 ms
                elif k == "HIL_STATE_QUATERNION":
                    self.home = self.home or (m.lat, m.lon, m.alt); g = math.radians(1e-7) * R_EARTH; r = rot(m.attitude_quaternion); v = np.array([m.vx, m.vy, m.vz]) / 100
                    self.new.append((self.t, np.array([(m.lat - self.home[0]) * g, -(m.lon - self.home[1]) * g * math.cos(math.radians(self.home[0] * 1e-7)), (m.alt - self.home[2]) / 1000]), FLIP @ r, FLIP @ v)); self.vio(r.T @ v + self.bias + self.rng.normal(0, 0.1, 3))
                elif k == "LOCAL_POSITION_NED":
                    s = m.time_boot_ms / 1000; self.v, self.z = FLIP @ np.array([m.vx, m.vy, m.vz]), -m.z
                    if self.clock is not None and s > self.clock:
                        self.vs = [q for q in self.vs if s - q[0] < 0.085] + [(s, self.v)]; self.odo.append((self.v, s - self.clock, (self.v - self.vs[0][1]) / max(s - self.vs[0][0], 0.02)))
                    self.clock = s
                elif k == "ATTITUDE_QUATERNION":
                    self.q = FLIP @ rot((m.q1, m.q2, m.q3, m.q4)); self.qs = self.qs[-15:] + [(m.time_boot_ms / 1000, self.q)]
                elif k == "STATUSTEXT":
                    self.texts.append((round(self.t, 1), m.text))
                elif k == "HEARTBEAT" and m.get_srcComponent() == 1:
                    self.armed = bool(m.base_mode & M.MAV_MODE_FLAG_SAFETY_ARMED); self.mode = m.custom_mode >> 16 & 255

    def vio(self, v):
        nan = float("nan"); c = [0.0] * 21; c[0] = c[6] = c[11] = 0.15 ** 2; self.cmd.mav.odometry_send(int(time.time() * 1e6), M.MAV_FRAME_LOCAL_FRD, M.MAV_FRAME_BODY_FRD, nan, nan, nan, [nan] * 4, *map(float, v), nan, nan, nan, [nan] * 21, c, 0, M.MAV_ESTIMATOR_TYPE_VIO, 100)

    def go(self, v, yaw):
        self.cmd.mav.set_position_target_local_ned_send(0, self.id, 1, M.MAV_FRAME_LOCAL_NED, 2503, 0, 0, 0, float(v[0]), -float(v[1]), -float(v[2]), 0, 0, 0, -float(yaw), 0)

    def run(self, seconds, decide=None):
        """Simulated seconds; decide(t) every PIC_S with PX4 frozen, may end it by returning True."""
        end, nxt, wall, last = self.t + seconds, self.t, time.time(), self.t
        while self.t < end:
            self.pump()
            if self.t != last:
                wall, last = time.time(), self.t
            elif time.time() - wall > 30:
                raise RuntimeError("PX4 stopped")
            if decide and self.t >= nxt and self.new:
                nxt = max(nxt + PIC_S, self.t - PIC_S); os.kill(self.proc.pid, signal.SIGSTOP)
                try:
                    self.pump(); stop = decide(self.t)
                finally:
                    os.kill(self.proc.pid, signal.SIGCONT)
                if stop:
                    return
            time.sleep(0.0003)

    def up(self):
        """Take off, change to OFFBOARD, switch GNSS off."""
        while self.home is None or self.v is None:
            self.pump(); time.sleep(0.001)
        self.run(5)
        for _ in range(30):
            self.command(M.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, float("nan"), float("nan"), float("nan"), float("nan")); self.command(M.MAV_CMD_COMPONENT_ARM_DISARM, 1); self.run(1)
            if self.armed:
                break
        if not self.armed:
            raise RuntimeError("did not arm: " + str(self.texts[-4:]))
        still = lambda t: self.go(np.zeros(3), 0.0); self.run(12); self.run(1, still); self.command(M.MAV_CMD_DO_SET_MODE, 1, 6); self.run(2, still); self.param("EKF2_GPS_CTRL", 0); self.run(5, still)
        if self.mode != 6:
            raise RuntimeError(f"not in OFFBOARD but {self.mode}")

    def settle(self, height):
        """Stop, take up heading 0 as PX4 believes it, take the height. The true height is used here only, between worlds."""
        ok = [0]

        def f(t):
            n = self.new[-1]; self.new = [n]; self.odo = []; a = self.q[:, 0]; self.go(np.array([0, 0, np.clip(0.8 * (height - n[1][2]), -1.5, 1.5)]), 0.0); ok[0] = ok[0] + 1 if np.linalg.norm(n[3]) < 0.5 and abs(n[1][2] - height) < 0.2 and abs(math.atan2(a[1], a[0])) < 0.05 else 0; return ok[0] >= 15
        self.run(30, f); return ok[0] >= 15 and self.mode == 6


def step(a):
    d = Drone(dict(q.split("=") for q in a.set), a.instance, a.seed)
    try:
        d.up(); print("wind", np.round(d.wind, 1), "messages:", d.texts[-3:])
        for v in (2.0, 5.0, 8.0):
            print("settled", d.settle(5.0)); d.new = []; h = d.q[:, 0]; d.run(4, lambda t: d.go(np.array([v, 0, 0]), 0.0)); n = d.new; d.new = []; d.run(4, lambda t: d.go(np.zeros(3), 0.0)); m = d.new; f = n[0][2][:, 0] * (1, 1, 0); f /= np.linalg.norm(f); V, T = np.array([q[3] @ f for q in n]), np.array([q[0] - n[0][0] for q in n]); Y, Q, Z = np.array([(q[1] - m[0][1]) @ f for q in m]), np.array([q[3] @ f for q in m]), np.array([q[1][2] for q in n + m])
            g = lambda x: round(float(T[np.argmax(V > x * v)]), 2) if (V > x * v).any() else None; L = Avoid(); L.tick([v, 0, 0], 0.01); w = L.way(np.zeros((1, 3)))[0]; print(f"{v} m/s: 10 / 50 / 90 % after {g(.1)} / {g(.5)} / {g(.9)} s, at most {V.max():.2f}; truth {len(n) / 4:.0f} a second; stop: {Y.max():.2f} m, the layer expects {float(np.max(w[..., 0])):.2f} m; most backwards {Q.min():.2f} m/s; height within {np.abs(Z - Z[0]).max():.2f} m")
    finally:
        d.close()


class Things(extra.Moving):
    """Twenty things that move (extra.py), on PX4's clock instead of one step per question."""

    def when(self, t):
        self.t = t; self.place()

    def gap(self, p):
        return extra.Base.gap(self, p)


class Strung(wire_share.Part):
    """Wires, of whose points the camera reports a share (wire_share.py)."""
    def caught(self, p):
        a, b = self.wire[:, :3], self.wire[:, 3:6]; d = b - a; t = np.clip(((p - a) * d).sum(1) / (d ** 2).sum(1), 0, 1); return float((np.linalg.norm(a + t[:, None] * d - p, axis=1) - self.wire[:, 6]).min()) < RADIUS + 0.1


class Both(Things, Strung):
    """Wires and twenty things that move."""
    def gap(self, p):
        return extra.Wires.gap(self, p)


class Recorder:
    """Stands in front of a layer and keeps everything it is told and answers, to go through a flight again without PX4 (replay.py)."""

    def __init__(self, layer):
        self.layer, self.tape = layer, []

    def tick(self, v, dt, acc=None):
        self.tape.append(("tick", np.asarray(v, float), dt, None if acc is None else np.asarray(acc, float))); self.layer.tick(v, dt, acc)

    def see(self, depth, r_wc, age):
        self.tape.append(("see", np.asarray(depth, np.float32), np.asarray(r_wc, float), age)); self.layer.see(depth, r_wc, age)

    def command(self, want, ok=True):
        c = self.layer.command(want, ok); self.tape.append(("command", np.asarray(want, float), ok, np.asarray(c[0], float))); return c

    def __getattr__(self, k):
        return getattr(self.layer, k)


def world(d, seed, use, fault, vehicle=VEHICLE, new=None, things=False, record=None, wires=None):
    Strung.share = wires or 0.0; w = (Both if things and wires else Things if things else Strung if wires else sim.World)(seed); rng = np.random.default_rng([78, seed]); settled = d.settle(w.height); n = d.new[-1]; o = n[1] * (1, 1, 0); f = n[2][:, 0]; b = math.atan2(f[1], f[0]); C = np.array([[math.cos(b), math.sin(b), 0], [-math.sin(b), math.cos(b), 0], [0, 0, 1]]); plan = sim.LONG / w.speed; start, t_f, z0 = d.t, rng.uniform(0.2, 0.6) * plan, d.z - n[1][2]; L = LAYERS.get(new, Avoid)(**(vehicle or {})); L = Recorder(L) if record else L; zero = n[0]; S = dict(at=zero, look=0.0, near=9.9, was=C @ (n[1] - o), hit=False, done=False); pics, ms, track = [], [], []

    def f(t):
        for q in d.new[1:]:
            p = C @ (q[1] - o)
            for x in (0.25, 0.5, 0.75, 1.0):
                if S["hit"]:
                    break
                if things:
                    w.when(S["at"] + x * (q[0] - S["at"]) - zero)
                S["near"] = min(S["near"], w.gap(S["was"] + x * (p - S["was"])))
            S["was"] = p; S["at"] = q[0]; S["what"] = S.get("what") or (("moving" if np.linalg.norm(w.ball[len(w.fixed):, :3] - p, axis=1).min() < RADIUS + 0.45 else "rest") if things and S["near"] < RADIUS else ""); S["what"] = "wire" if wires and S["near"] < RADIUS and not S["hit"] and w.caught(p) else S["what"]; S["hit"] |= S["near"] < RADIUS; S["done"] |= p[0] >= sim.LONG
        for v, dt, acc in d.odo:
            L.tick(v, dt, acc if vehicle else None)
        d.odo = []; n = d.new[-1]; d.new = [n]; p, v = S["was"], C @ n[3]; want = np.array([w.speed, 0.0, np.clip(0.8 * (w.height - (d.z - z0)), -1, 1)]); cmd = want
        if use:
            if not (fault == "picture" and t_f <= t - start < t_f + 2):
                if things:
                    w.when(n[0] - zero)
                S.setdefault("seen", []).append((n[0] - zero, p.copy())); pics.append((n[0], w.depth(p, C @ n[2] @ CAM, rng), min(d.qs, key=lambda q: abs(q[0] - n[0]))[1] @ CAM))      # attitude of the moment of the picture
            c0 = time.perf_counter()
            while pics and d.clock - pics[0][0] >= AGE_S - 1e-3:
                q = pics.pop(0); L.see(q[1], q[2], d.clock - q[0])
            cmd, y = L.command(want); S["look"] = S["look"] if y is None else y; ms.append(round(1000 * (time.perf_counter() - c0), 2))
        d.go(cmd, S["look"]); track.append([round(float(q), 3) for q in (t - start, *p, *v, *cmd, *(C @ d.v), *(C @ d.q[:, 2]))]); return S["hit"] or S["done"] or d.mode != 6
    d.run(3 * plan + 10, f)
    if record:
        import gzip
        import pickle
        with gzip.open(Path(record) / f"{seed}.pkl.gz", "wb", 3) as g:
            pickle.dump(dict(tape=L.tape, seen=S.get("seen", []), track=track, hit=bool(S["hit"])), g)
    return dict(seed=seed, kind=w.kind, speed=round(w.speed, 2), hit=bool(S["hit"]), done=bool(S["done"]), t=round(d.t - start, 2), plan=round(plan, 2), near=round(float(S["near"]), 3), at=[round(float(q), 1) for q in S["was"]], ms=ms, track=track, settled=bool(settled), mode=d.mode, **(dict(what=S.get("what", ""), turned=getattr(L, "turned", 0), risked=getattr(L, "risked", 0)) if new or things else {}))


def fly(a):
    R, d, n = [], None, 0
    try:
        for s in range(*a.worlds):
            if d is None or n >= 20:                                             # a fresh PX4, another wind and another velocity error every 20 worlds
                if d is not None:
                    d.close()
                d, n = Drone(dict(q.split("=") for q in a.set), a.instance, s), 0; d.up()
            r = world(d, s, a.layer != "no", a.fault, None if a.layer == "judged" else VEHICLE, a.layer, a.things, a.record, a.wires); n += 1; R.append(r); print(r["seed"], r["kind"], "HIT " + r.get("what", "") if r["hit"] else "arrived" if r["done"] else "stopped", "closest", round(r["near"] - RADIUS, 2), "t", r["t"], "" if r["settled"] else "NOT SETTLED", "" if r["mode"] == 6 else f"LEFT OFFBOARD {r['mode']} {d.texts[-3:]}", flush=True)
            if not r["settled"] or r["mode"] != 6:
                n = 99
    finally:
        if d is not None:
            d.close()
        if a.save:
            json.dump(R, open(a.save, "w"))
    sim.table(R); print("no hover at the start or left OFFBOARD:", [r["seed"] for r in R if not r["settled"] or r["mode"] != 6])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("step", "fly")); ap.add_argument("--worlds", type=int, nargs=2, default=(0, 3)); ap.add_argument("--layer", default="yes"); ap.add_argument("--fault", default="none"); ap.add_argument("--things", action="store_true"); ap.add_argument("--wires", type=float, help="share of a wire's points the camera reports"); ap.add_argument("--save"); ap.add_argument("--instance", type=int, default=0); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--set", nargs="*", default=[]); ap.add_argument("--record", help="folder for everything the layer is told, see replay.py"); ap.add_argument("--mount", type=float, default=0.0, help="degrees the camera looks up from the body's own ahead"); a = ap.parse_args()
    if a.mount:
        m = math.radians(a.mount); CAM[:] = [[0, math.sin(m), math.cos(m)], [1, 0, 0], [0, math.cos(m), -math.sin(m)]]
    (step if a.what == "step" else fly)(a)
