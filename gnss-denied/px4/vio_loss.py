"""What does PX4 itself do when the odometry is lost in flight? Marks: results/vio_loss/PASS_MARKS.md

Hover at 30 m in steady wind, GNSS off, good fixes and VIO velocity for 15 s. Then our fixes stop, and the VIO velocity
  running      goes on, running away by 0.1 m/s every second, and nobody tells PX4 (control)
  quality      goes on in the same way, marked quality 0, with EKF2_EV_QMIN = 1
  silent       stops
  gaps         stays good, with a gap of 0.4 s every 5 s, and our fixes go on (must NOT set anything off)
  alone        stays good, with a gap of 0.8 s every 5 s, without our fixes
Usage: python vio_loss.py --case silent --tout 1.0 --seed 1 [--instance 0]      prints one line of JSON"""
import argparse
import json
import math
import time

import numpy as np

from sih import M, Sih

VALID = M.ESTIMATOR_POS_HORIZ_ABS | M.ESTIMATOR_VELOCITY_HORIZ


class Watch(Sih):
    """Also writes down PX4's own verdict on its position and its flight mode, whenever they change."""
    flags, mode = None, None

    def __init__(self, *a):
        self.seen = []; super().__init__(*a)
        for name in ("sim", "cmd"):
            c = getattr(self, name); old = c.recv_match

            def recv(blocking=False, old=old, **k):
                m = old(blocking=blocking, **k)
                if m is not None and m.get_type() == "ESTIMATOR_STATUS" and m.flags != self.flags:
                    self.flags = m.flags; self.seen.append((time.time(), "flags", m.flags))
                if m is not None and m.get_type() == "HEARTBEAT" and m.get_srcComponent() == 1 and m.custom_mode != self.mode:
                    self.mode = m.custom_mode; self.seen.append((time.time(), "mode", (m.custom_mode >> 16 & 255, m.custom_mode >> 24 & 255)))
                return m
            c.recv_match = recv


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--case", choices=("running", "quality", "silent", "gaps", "alone"), required=True); ap.add_argument("--tout", type=float, default=5.0); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--instance", type=int, default=0); a = ap.parse_args()
    rng = np.random.default_rng(a.seed); b = rng.uniform(0, 2 * math.pi); w = rng.uniform(2, 5); wind = (w * math.cos(b), w * math.sin(b)); side = rng.uniform(0, 2 * math.pi)
    s = Watch(dict(EKF2_AGP0_ID=1, EKF2_AGP0_CTRL=1, EKF2_AGP0_MODE=1, EKF2_AGP0_NOISE=1.0, EKF2_EV_CTRL=4, EKF2_EV_QMIN=1 if a.case == "quality" else 0, EKF2_NOAID_TOUT=int(a.tout * 1e6), COM_RC_IN_MODE=4, NAV_RCL_ACT=0, NAV_DLL_ACT=0,
                   MIS_TAKEOFF_ALT=30, COM_DISARM_PRFLT=-1, SIH_WIND_N=round(wind[0], 2), SIH_WIND_E=round(wind[1], 2)), a.instance)
    out = dict(case=a.case, tout=a.tout, seed=a.seed, wind=[round(q, 2) for q in wind])
    try:
        cut, last = [None], dict(fix=0.0, vel=0.0)

        def feed(t):
            if s.truth is None:
                return
            lost = cut[0] is not None and a.case != "gaps"
            if t - last["fix"] >= 0.5 and not lost:
                last["fix"] = t; s.send_fix(s.shift(s.truth, *rng.normal(0, 1, 2)), 1.0)
            if t - last["vel"] >= 1 / 30:
                last["vel"] = t; v = np.array(s.vel) + rng.normal(0, 0.1, 3)
                if lost and a.case != "alone":
                    if a.case == "silent":
                        return
                    v += 0.1 * (t - cut[0]) * np.array([math.cos(side), math.sin(side), 0])
                elif cut[0] is not None and (t - cut[0]) % 5 < (0.8 if a.case == "alone" else 0.4):
                    return
                s.send_velocity(v, 0.15, 0 if lost and a.case == "quality" else 100)
        for _ in range(20):
            s.spin(1, feed)
            if s.truth and s.est and not s.armed:
                s.command(M.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, float("nan"), float("nan"), float("nan"), float("nan")); s.command(M.MAV_CMD_COMPONENT_ARM_DISARM, 1)
            if s.armed:
                break
        if not s.armed:
            out["error"] = "did not arm: " + str(s.texts[-4:]); return
        s.spin(20, feed); s.param("EKF2_GPS_CTRL", 0); s.spin(15, feed); out["before"] = dict(error=round(math.hypot(*s.offset()), 2), valid=(s.flags or 0) & VALID == VALID, mode=(s.mode >> 16 & 255, s.mode >> 24 & 255))
        p0, n = s.truth, len(s.seen); cut[0] = time.time(); track = []
        for k in range(60 if a.case in ("gaps", "alone") else 30):
            s.spin(1, feed); g = s.truth; track.append([k + 1, round(math.hypot(math.radians(g[0] - p0[0]) * 6378137, math.radians(g[1] - p0[1]) * 6378137 * math.cos(math.radians(p0[0]))), 1), round(g[2] - p0[2], 1)])
        after = [(round(t - cut[0], 2), k, v) for t, k, v in s.seen[n:]]; out["invalid_after"] = next((t for t, k, v in after if k == "flags" and v & VALID != VALID), None); out["left_mode_after"] = next((t for t, k, v in after if k == "mode"), None); out["modes"] = [q for q in after if q[1] == "mode"]; out["track"] = track[4::5]; out["error_end"] = round(math.hypot(*s.offset()), 2); out["texts"] = [(round(t + s.t0 - cut[0], 1), x) for t, x in s.texts if t + s.t0 > cut[0]][:8]
    finally:
        s.close(); print(json.dumps(out))


if __name__ == "__main__":
    main()
