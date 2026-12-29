"""One whole mission of PX4 (SIH) from an uploaded plan: take-off without GNSS, survey, way home, landing; our software on from the ground up. Marks: results/mission/PLAN_AND_MARKS.md
Ways: A motion sensing only (our map positions are worked out and logged, PX4 never hears them), B motion and map matching (the version in use), D GNSS as the reference, our software only looks on.
The drone really stands start_off metres beside the plan's take-off point; our filter and PX4 are told the plan's. Truth enters only through the simulated sensors (px4/chain.py) and the log.
Usage: python fly.py --plan FILE --site NAME --way B --seed 1 [--start b] [--off 10] [--only start] [--out DIR]"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "px4"), str(ROOT / "sim" / "s0"), str(ROOT / "mission")]
import india_height as H                                                         # noqa: E402  first: work folders and thread limits
import numpy as np                                                               # noqa: E402
import attitude                                                                  # noqa: E402
import flight                                                                    # noqa: E402
import geo                                                                       # noqa: E402
import plan as P                                                                 # noqa: E402
from decisions import DecisionLog                                                # noqa: E402
from weather import LiveWeather                                              # noqa: E402
from sih import M                                                                # noqa: E402

flight.PHASES += ["descent", "landing"]
NO_GNSS = dict(SENS_EN_GPSSIM=0, EKF2_GPS_CTRL=0, EKF2_HGT_REF=0, EKF2_NOAID_TOUT=2500000, EKF2_EV_QMIN=1, COM_POS_FS_EPH=-1.0)      # the simulated GNSS receiver is not even there
MATCH_ABOVE_M, SEES_ABOVE_M = 60.0, 30.0                                         # no map matching under 60 m above ground (smallest patch 50 m); under 30 m the photos' pixels are too coarse for any picture
UP_MPS, FOLLOW_MPS, DOWN_MPS, HAND_OVER_M = 3.0, 2.0, 1.5, 15.0                  # climb; how fast the height follows the ground; descent; from there PX4 lands by itself
AUTO_LAND = (4, 6)                                                               # PX4 main and sub mode
COLS = ["t", "x", "y", "z", "vn", "ve", "vd", "tilt_deg", "cmd_x", "cmd_y", "cmd_z", "px4_x", "px4_y", "px4_alt", "px4_sigma", "leg", "phase", "px4_yaw_off_deg"]


class Refused:
    """PX4's lock against jumps. After a stretch without trust PX4 has drifted further than it believes and refuses our position for good. Says when it may be set once (flight.may_reset; it is then done after
    RESET_S of unbroken trust, if the two are RESET_M or more apart): only if PX4 heard nothing for DARK_S or more, and never further than it can have drifted since the two last agreed."""
    DARK_S, DRIFT_MPS = 30.0, 0.1                                                # twice the steady error the motion sensing is assumed to have

    def __init__(self):
        self.agreed = self.dark_since = None; self.longest = 0.0

    def step(self, t, trusted, apart):
        self.agreed = t if self.agreed is None else self.agreed
        if not trusted:
            self.dark_since = t if self.dark_since is None else self.dark_since; self.longest = max(self.longest, t - self.dark_since)
        else:
            self.dark_since = None
            if apart < flight.RESET_M:
                self.agreed, self.longest = t, 0.0
        return self.longest >= self.DARK_S and apart <= flight.RESET_M + self.DRIFT_MPS * (t - self.agreed)


class Mission(flight.Flight):
    def __init__(self, site, plan, seed, way="B", start="c", off=10.0, vio_bias=0.05, instance=0, wind=True, params=None, speed=4.0, only=None, ulog=None, back_door=None, weather=None, loop_home=False, reset=False):
        self.air = weather and LiveWeather(weather, 900000 + seed)
        self.back_door, self.loop_home, self.refused = back_door, loop_home, Refused() if reset else None; self.plan, self.way, self.how, self.off, self.only = plan, way, start, off, only; self.decided, self.full, self.leg_no, self.px4_sigma, self.px4_alt, self.landed, self.cmd_vz, self.t_cmd, self.px4_yaw = DecisionLog(), [], -1, math.nan, math.nan, None, 0.0, None, math.nan
        super().__init__(site, seed, nav=dict(A="vio_only", B="full", D="shadow")[way], vio_bias=vio_bias, instance=instance, wind=wind, speed=speed, ulog=ulog, params={**({} if way == "D" else NO_GNSS), **({} if not self.air else self.wind()), **(params or {})}); self.key.update(second_way=flight.chain.OPEN_WITHOUT_YEARS, loop_home=loop_home, reset=reset, weather=weather, draws=self.air and self.air.q, plan=plan["name"], way=way, start=start, start_off_m=off)
        if self.air:
            self.info["wind_mps"] = self.air.q.get("wind_mps", 0.0)
        see = (lambda p, r: self.air.shoot(self.site, self.camera.cam, self.last_truth[0], self.camera.rng)) if self.air else self.camera.shoot; self.camera.shoot = lambda p, r: see(p, r) if p[2] - self.ground(self.site.world_dem, p) >= SEES_ABOVE_M else None
        self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAVLINK_MSG_ID_ESTIMATOR_STATUS, 5e5); self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAVLINK_MSG_ID_EXTENDED_SYS_STATE, 2e5); self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAVLINK_MSG_ID_ATTITUDE, 4e4)

    ground = staticmethod(lambda dem, p: float(dem.sample(np.array([p[0]]), np.array([p[1]]))[0]))

    def wind(self):
        a = np.random.default_rng([98, self.air.k]).uniform(0, 2 * math.pi); w = self.air.q.get("wind_mps", 0.0); return dict(SIH_WIND_N=w * math.cos(a), SIH_WIND_E=w * math.sin(a))

    def prepare(self):
        if self.air:                                                             # the slow drift of the barometer, on top of its usual error
            read = self.sensors.read; self.sensors.read = lambda i, p, r: (lambda z, e: (z + self.air.baro_m(self.t), e))(*read(i, p, r))
        self.told, self.land_at = (np.array(self.f.to_xy(*self.plan[k]), float) for k in ("takeoff", "landing")); self.legs = P.legs(self.plan, self.f, self.camera.cam); a = np.random.default_rng([99, self.key["seed"]]).uniform(0, 2 * math.pi)
        self.start_xy = self.told + self.off * np.array([math.cos(a), math.sin(a)]); self.alt = self.ground(self.site.map_dem, self.told) + self.plan["height_m"]; way = [self.start_xy, *(q for l in self.legs for q in (l.a, l.b))]
        if not P.on_map(way, self.site.map_tex.data.shape[0] * self.site.map_tex.res, 60.0 + 40.0):
            raise ValueError("plan refused: the route leaves the map")

    # ------------------------------------------------------------ messages
    def heard(self, kind, m):
        if kind == "ESTIMATOR_STATUS":
            self.px4_sigma = m.pos_horiz_accuracy
        elif kind == "ATTITUDE":
            self.px4_yaw = m.yaw
        elif kind == "EXTENDED_SYS_STATE":
            if m.landed_state != self.landed:
                self.landed = m.landed_state; self.events.append((round(self.t, 1), f"landed state {m.landed_state}"))

    def on_truth(self, m):
        super().on_truth(m); p, q = self.last_truth[1], m.attitude_quaternion
        if self.air:
            self.air.saw(self.t, p, self.f.att_from_ned(geo.quat_dcm(q)))
        self.full.append((self.t, *p, m.vx / 100, m.vy / 100, m.vz / 100, math.degrees(math.acos(max(-1.0, min(1.0, 1 - 2 * (q[1] ** 2 + q[2] ** 2))))), *self.cmd_xy, math.nan if self.cmd_z is None else self.cmd_z, *self.px4_xy, self.px4_alt, self.px4_sigma, self.leg_no, flight.PHASES.index(self.phase), P.wrap(math.degrees(self.px4_yaw - math.atan2(2 * (q[0] * q[3] + q[1] * q[2]), 1 - 2 * (q[2] ** 2 + q[3] ** 2))))))

    # ------------------------------------------------------------ what is commanded
    def command_at(self, t):
        super().command_at(t); dt = 0.0 if self.t_cmd is None else t - self.t_cmd; self.t_cmd = t
        if self.phase == "climb":
            self.cmd_z = min(self.z0 + UP_MPS * (t - self.t_phase), self.alt); self.cmd_vz = UP_MPS if self.cmd_z < self.alt else 0.0
        elif self.phase == "survey":                                             # a constant height above the ground below, from the map on board
            d = self.ground(self.site.map_dem, self.cmd_xy) + self.plan["height_m"] - self.cmd_z; s = float(np.clip(d, -FOLLOW_MPS * dt, FOLLOW_MPS * dt)); self.cmd_z += s; self.cmd_vz = s / dt if dt else 0.0
        elif self.phase == "descent":
            self.cmd_z -= DOWN_MPS * dt; self.cmd_vz = -DOWN_MPS

    # ------------------------------------------------------------ our software
    def first_place(self, p):
        return self.told.copy()

    def look(self, img, guess, r_est, p):
        h = guess[2] - self.ground(self.site.map_dem, guess)
        if img is not None and h >= MATCH_ABOVE_M:
            return super().look(img, guess, r_est, p)
        self.front.last = ("too_low", guess, r_est); f = dict(v2_reason="too_low", fix_source="", **{f"v2_{k}": None for k in ("est_x", "est_y", "raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m")})
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, max(h, 1.0)).ravel().tolist())); return f

    def frame(self):
        if self.refused and self.frames:
            f = self.frames[-1]; self.may_reset = self.refused.step(f["t"], f["pl"] < flight.ALERT_M, math.hypot(f["est_x"] - f["px4_x"], f["est_y"] - f["px4_y"]))
        n = len(self.resets); super().frame(); f = self.frames[-1]
        if len(self.resets) > n:
            self.decided.add(f["t"], "PX4's position set to ours", apart_m=self.resets[-1][1])
        f.update(leg=self.leg_no, px4_sigma=self.px4_sigma); self.decided.frame(f["t"], f, f["reason"] or f["v2_reason"] or ("no fix" if not f["source"] else "not needed"))

    # ------------------------------------------------------------ the mission
    def tell_px4(self):
        """PX4's place on the ground, without GNSS: a nothing (its first position comes from us in the air), b the origin of its map from the plan, c our command 43003 with 3 m, d the origin and then 43003 with 10 m."""
        lat, lon = self.plan["takeoff"]; h = self.ground(self.site.map_dem, self.told)
        if self.how in "bd":
            self.cmd.mav.set_gps_global_origin_send(self.id, int(lat * 1e7), int(lon * 1e7), int(h * 1000)); self.run_for(1)
        if self.how in "cd":
            self.cmd.mav.command_int_send(self.id, 1, M.MAV_FRAME_GLOBAL, 43003, 0, 0, 0, 0.0, 3.0 if self.how == "c" else 10.0, 0, int(lat * 1e7), int(lon * 1e7), float("nan") if self.how == "d" else h); self.decided.add(self.t, "43003", accuracy_m=3.0 if self.how == "c" else 10.0)
        if self.how == "a":
            self.origin = (lat, lon, h)                                          # only for our own set points, until PX4 has one

    def fly(self):
        out, t0 = dict(self.key, **self.info, outcome="flown"), time.time()
        try:
            self.run_for(60, lambda: self.last_truth and self.t > 12)
            if self.way != "D":
                self.tell_px4()
            self.run_for(20, lambda: self.origin); out["origin"] = self.origin
            if not self.origin:
                raise RuntimeError("PX4 has no origin")
            self.cmd_xy = self.told.copy() if self.way != "D" else self.start_xy.copy(); self.cmd_z = self.last_truth[1][2] if math.isnan(self.px4_alt) else self.px4_alt; self.next_frame = self.t; self.run_for(2); self.arm(); self.decided.add(self.t, "armed")
            self.go("climb"); self.z0 = self.cmd_z; self.run_for(120, lambda: self.cmd_z >= self.alt); self.run_for(3); self.go("wait"); self.run_for(10)
            if self.way == "B":
                out["confirm_loop"] = self.confirm_position(); self.decided.add(self.t, "confirming loop", **out["confirm_loop"])
            if self.way == "D":                                                  # it knows that it stands beside the plan's point: first to the route
                self.route = flight.Path1([self.cmd_xy.copy()] * 2); self.go("confirm"); self.leg(self.told)
            if self.only == "start":
                self.go("hold"); self.run_for(30)
                if self.back_door:                                               # a test only: what one wrong command 43003 in the air does
                    x, y = np.array(self.px4_xy) + [self.back_door, 0.0]; lat, lon = self.f.to_latlon(x, y); out["before_door"] = np.hypot(*(np.array(self.px4_xy) - self.last_truth[1][:2])); self.cmd.mav.command_int_send(self.id, 1, M.MAV_FRAME_GLOBAL, 43003, 0, 0, 0, 0.0, 3.0, 0, int(lat * 1e7), int(lon * 1e7), float("nan")); self.run_for(1); out["after_door"] = np.hypot(*(np.array(self.px4_xy) - self.last_truth[1][:2]))
                self.run_for(30)
            else:
                self.survey_and_home(out)
        except flight.Lost:
            out["outcome"] = "stopped: over 100 m from the commanded point"
        except Exception as e:
            out["outcome"] = f"error: {type(e).__name__}: {e}"
        out.update(wall_s=time.time() - t0, sim_s=self.t, fixes_sent=self.sent, resets=self.resets, events=self.events, late_s_p99=float(np.percentile(self.late, 99)) if self.late else None)
        if self.ulog:
            self.proc.terminate(); self.proc.wait(20); import shutil; shutil.copy(sorted(Path(self.work).rglob("*.ulg"))[-1], self.ulog)
        self.close(); return out, np.array(self.full), self.frames

    def survey_and_home(self, out):
        turns = P.turns(self.legs)
        for i, l in enumerate(self.legs):
            self.leg_no = i; self.decided.leg(self.t, i, l, turns[i - 1] if i else None); self.route = flight.Path1([self.cmd_xy.copy(), l.b], self.plan["speed_mps"]); self.go("survey"); self.run_for(self.route.duration + 1)
        self.leg_no = -1; self.go("hold"); self.run_for(10)
        if self.loop_home and self.way == "B" and not self.healthy():                 # never down on a position it does not trust, if laps over home can still confirm it
            out["home_loop"] = self.confirm_position(); self.decided.add(self.t, "confirming loop over home", **out["home_loop"]); self.go("hold"); self.run_for(10)
        f = self.frames[-1]; out["trusted_before_descent"] = bool(f["pl"] < flight.ALERT_M); self.decided.add(self.t, "descent", trusted=out["trusted_before_descent"]); self.go("descent")
        self.run_for(200, lambda: self.cmd_z - self.ground(self.site.map_dem, self.land_at) <= HAND_OVER_M); self.go("landing"); self.decided.add(self.t, "PX4 lands")
        for _ in range(5):
            self.command(M.MAV_CMD_DO_SET_MODE, M.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, *AUTO_LAND); self.run_for(1, lambda: self.mode == AUTO_LAND[0])
            if self.mode == AUTO_LAND[0]:
                break
        self.run_for(120, lambda: not self.armed); self.decided.add(self.t, "disarmed" if not self.armed else "not disarmed"); out["disarmed"] = not self.armed


def judge(m, out, T, F):
    """What the truth says: along the whole mission, per leg, the turns, the landing, what was seen."""
    c = {k: T[:, i] for i, k in enumerate(COLS)}; ph = lambda *n: np.isin(c["phase"], [flight.PHASES.index(x) for x in n]); col = lambda k: np.array([f[k] for f in F], float); e, pl, trust = np.hypot(col("est_x") - col("true_x"), col("est_y") - col("true_y")), col("pl"), col("pl") < flight.ALERT_M
    first = np.flatnonzero(trust); px = np.hypot(c["px4_x"] - c["x"], c["px4_y"] - c["y"]); at = np.interp(col("t"), c["t"], np.nan_to_num(px, nan=1e6)); air = col("phase") > 0
    out["all"] = dict(frames=len(F), trusted=float(trust[air].mean()), hazardous=int((trust & (e > flight.ALERT_M)).sum()), misleading=int((e > pl).sum()), error_trusted_max=float(e[trust].max()) if trust.any() else None, first_trusted_s=float(col("t")[first[0]] - c["t"][ph("climb")][0]) if len(first) else None, px4_error_max=float(np.nanmax(px)), px4_error_end=float(px[-1]))
    if len(first):
        t1 = col("t")[first[0]]; k = (c["t"] >= t1) & (px <= 3 * c["px4_sigma"]); out["all"]["px4_within_3_sigma_after_s"] = float(c["t"][k][0] - t1) if k.any() else None; q = np.searchsorted(c["t"], t1 + 60); out["all"]["px4_error_60s_after"] = float(px[min(q, len(px) - 1)])
    if (c["leg"] >= 0).any() and m.only is None:
        tracks = [T[c["leg"] == i][:, 1:3] for i in range(len(m.legs))]; out["legs"] = [dict(kind=l.kind, far_m=float(P.off_route(m.legs, i, q).max()), trusted=float(trust[col("leg") == i].mean())) if len(q) else dict(kind=l.kind, flown=False) for i, (l, q) in enumerate(zip(m.legs, tracks))]
        out["far_m"] = max(l["far_m"] for l in out["legs"] if "far_m" in l); out["turns"] = P.turns_flown(m.legs, tracks); s = [i for i, l in enumerate(m.legs) if l.kind in ("line", "cross")]; k = np.isin(col("leg"), s); xy = np.stack([col("true_x"), col("true_y")], 1)[k]
        area = [m.f.to_xy(*q) for q in m.plan["area"]]; out["seen"] = P.seen(area, xy, [m.legs[int(i)].heading for i in col("leg")[k]], m.camera.cam, m.plan["height_m"]); out["trusted_survey"] = float(trust[k].mean())
    if out.get("disarmed"):
        g = m.ground(m.site.world_dem, T[-1, 1:3]); k = np.flatnonzero(ph("landing") & (c["z"] - g > 0.05)); i = k[-1]; out["landing"] = dict(off_m=float(np.hypot(*(T[-1, 1:3] - m.land_at))), sideways_mps=float(np.hypot(c["vn"][i], c["ve"][i])), down_mps=float(c["vd"][i]), tilt_deg=float(c["tilt_deg"][i]), read_at_m=float(c["z"][i] - g))
    return out


def save(path, m, out, T, F):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True); cols = {k: np.array([f[k] for f in F]) for k in F[0]} if F else {}
    np.savez_compressed(path.with_suffix(".npz"), track=T[::5].astype(np.float32), end=T[-250:].astype(np.float32), **{k: v.astype(np.float32) if v.dtype == np.float64 else v for k, v in cols.items()}); path.with_suffix(".json").write_text(json.dumps(out, indent=1, default=float)); m.decided.save(path.with_suffix(".log.jsonl"))


def one(site, plan, seed, way, out=None, **more):
    m = Mission(site, plan, seed, way, **more); o, T, F = m.fly(); o = judge(m, o, T, F) if F and not o["outcome"].startswith("error") else o
    if out:
        save(out, m, o, T, F)
    return o


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plan", required=True); ap.add_argument("--site", required=True); ap.add_argument("--way", default="B", choices=list("ABD")); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--start", default="c", choices=list("abcd")); ap.add_argument("--off", type=float, default=10.0); ap.add_argument("--bias", type=float, default=0.05); ap.add_argument("--only", choices=["start"]); ap.add_argument("--instance", type=int, default=0); ap.add_argument("--out"); ap.add_argument("--ulog"); ap.add_argument("--loop-home", action="store_true", help="laps over home before the descent if the position is not trusted"); ap.add_argument("--reset", action="store_true", help="set PX4's position once after a stretch without trust, if it refuses ours"); ap.add_argument("--weather", choices=["day", "hard", "monsoon", "winter", "summer", "dusk"])
    ap.add_argument("--sites", default=str(H.WORK.parent / "swarm_work_private" / "sites")); a = ap.parse_args(); geo.SITES = flight.eg.SITES = Path(a.sites); import frontend, sites; sites.SITES_DIR = frontend.SITES_DIR = Path(a.sites)
    print(json.dumps(one(a.site, P.read(a.plan), a.seed, a.way, a.out, start=a.start, off=a.off, vio_bias=a.bias, only=a.only, instance=a.instance, ulog=a.ulog, weather=a.weather, loop_home=a.loop_home, reset=a.reset), indent=1, default=float))


if __name__ == "__main__":
    main()
