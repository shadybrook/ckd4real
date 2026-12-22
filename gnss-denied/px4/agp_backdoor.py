"""Does PX4 let in a position fix it has been rejecting, once it has rejected it long enough?

Hover, switch GNSS off, feed good fixes (2 Hz, 1 m noise) as visual navigation, then a wrong match stuck 40 m away.
Read in v1.18 source: after 7 s without an accepted fix, EKF2_AGP0_MODE 0 (Automatic, the default) resets the position
ONTO the rejected fix; mode 1 (Dead-reckoning) does so only if nothing else, e.g. VIO velocity, is aiding.
Usage: python agp_backdoor.py --mode 0 [--vio] [--instance 0]
"""
import argparse
import math

import numpy as np

from sih import M, Sih


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", type=int, required=True); ap.add_argument("--vio", action="store_true"); ap.add_argument("--instance", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(1)
    s = Sih(dict(EKF2_AGP0_ID=1, EKF2_AGP0_CTRL=1, EKF2_AGP0_MODE=a.mode, EKF2_AGP0_NOISE=1.0, EKF2_EV_CTRL=4 if a.vio else 0,
                 COM_RC_IN_MODE=4, NAV_RCL_ACT=0, NAV_DLL_ACT=0, MIS_TAKEOFF_ALT=30, COM_DISARM_PRFLT=-1), a.instance)
    try:
        wrong, last = [None], dict(fix=0.0, vel=0.0)

        def feed(t):
            if s.truth is None:
                return
            if t - last["fix"] >= 0.5:
                last["fix"] = t
                n, e = rng.normal(0, 1, 2) + (wrong[0] or (0, 0))
                s.send_fix(s.shift(s.truth, n, e), 1.0)
            if a.vio and t - last["vel"] >= 1 / 30:
                last["vel"] = t
                s.send_velocity(np.array(s.vel) + rng.normal(0, 0.1, 3), 0.15)
        for _ in range(20):
            s.spin(1, feed)
            if s.truth and s.est and not s.armed:
                s.command(M.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, float("nan"), float("nan"), float("nan"), float("nan"))
                s.command(M.MAV_CMD_COMPONENT_ARM_DISARM, 1)
            if s.armed:
                break
        if not s.armed:
            print("did not arm:", s.texts[-8:]); return
        s.spin(20, feed)
        print(f"mode {a.mode}, VIO velocity {'on' if a.vio else 'off'}: airborne {s.truth[2] - 0:.0f} m AMSL, PX4 error {math.hypot(*s.offset()):.1f} m with GNSS")
        s.param("EKF2_GPS_CTRL", 0)
        e = []
        for _ in range(15):
            s.spin(1, feed); e.append(math.hypot(*s.offset()))
        print(f"  GNSS off, good visual fixes for 15 s: PX4 error median {np.median(e):.1f}, max {max(e):.1f} m")
        wrong[0] = (0.0, 40.0)
        out = []
        for k in range(40):
            s.spin(1, feed); out.append(s.offset()[1])
        jump = next((k + 1 for k, x in enumerate(out) if x > 20), None)
        print(f"  wrong match stuck 40 m east for 40 s: " + (f"PX4 JUMPED TO IT after {jump} s" if jump else "PX4 never followed it")
              + f"; error at 5/10/20/40 s: {out[4]:.0f} / {out[9]:.0f} / {out[19]:.0f} / {out[39]:.0f} m")
        print("  PX4 messages:", [t for _, t in s.texts][-6:])
    finally:
        s.close()


if __name__ == "__main__":
    main()
