"""One flight of PX4 (SIH) with our navigation chain in the loop. Everything runs on SIMULATED time.

Synchronisation: PX4 SITL runs in lockstep, so simulated time only advances while the px4 process runs. At every frame the process is
frozen (SIGSTOP), we render and navigate at leisure, and it is thawed (SIGCONT). The fix is then sent LATENCY_S simulated seconds
after the exposure, as an onboard computer would, and EKF2_AGP0_DELAY is set to exactly that.

Truth (HIL_STATE_QUATERNION) goes to chain.Camera, chain.Sensors, chain.Vio and the log. PX4 gets: setpoints, VIO velocity, our fixes.
Usage: python flight.py --site amboy --seed 900 [--start approach|vertical] [--nav full|vio_only|shadow] [--out DIR]
"""
import argparse
import json
import math
import os
import shutil
import signal
import time
from pathlib import Path

import numpy as np

import chain                                                                    # first: sets the path to sim/s0
import geo
import evaluate_gauntlet as eg                                                  # read only: map_info
from estimator import FIX_FIELDS
from ground_lock import GroundLock
from online import NAME, OnlineFilter
import round14
import round17
import round18
from sih import M, Sih
from sites import GauntletSite

ALERT_M, INIT_SIGMA_M, INIT_REAL_SIGMA_M = 15.0, 3.0, 2.0
LATENCY_S, FRAME_S, BACK_S, RESET_S, RESET_M = 0.3, 0.5, 2.0, 10.0, 10.0
HOLD_S, SPEED, ACC, CLIMB = 300.0, 4.0, 1.0, 5.0
VIO_SIGMA_MPS = 1.0        # told to PX4, which takes it as white: a persistent 0.1 m/s error weighs like 1-2 m/s of white noise at 25 Hz (README)
PARAMS = dict(EKF2_AGP0_ID=1, EKF2_AGP0_CTRL=1, EKF2_AGP0_MODE=1, EKF2_AGP0_NOISE=1.0, EKF2_AGP0_DELAY=1000 * LATENCY_S, EKF2_DELAY_MAX=500,
              EKF2_EV_CTRL=4, EKF2_EV_DELAY=0, COM_RC_IN_MODE=4, NAV_RCL_ACT=0, NAV_DLL_ACT=0, COM_DISARM_PRFLT=-1, SDLOG_MODE=-1,
              MPC_Z_VEL_MAX_UP=6.0, SIH_KDV=0.3)
INPUTS = ["odo_x", "odo_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", *FIX_FIELDS]   # with t, fix_x, fix_y, v2_reason: all the filter reads (replay.py)
QUIET = (30, 31, 74, 83, 85, 105, 116, 132, 140, 141, 230, 241, 290, 291, 331, 111, 12904)                        # streams we do not read


class Path1:
    """Commanded point over time: legs flown with a trapezoidal speed profile, stopping at the corners."""

    def __init__(self, points, speed=SPEED, acc=ACC):
        self.pts, self.legs, t = [np.array(p, float) for p in points], [], 0.0
        for a, b in zip(self.pts[:-1], self.pts[1:]):
            d = float(np.hypot(*(b - a)))
            v = min(speed, math.sqrt(d * acc))
            T = d / v + v / acc if d > 0 else 0.0
            self.legs.append((t, T, d, v, (b - a) / max(d, 1e-9))); t += T + 2.0            # 2 s to turn the nose
        self.duration = t

    def at(self, t):
        for (t0, T, d, v, u), a in zip(self.legs, self.pts):
            if t < t0 + T + 2.0 or t0 == self.legs[-1][0]:
                s = min(max(t - t0, 0.0), T); ta = v / ACC
                if s < ta:
                    x, w = 0.5 * ACC * s * s, ACC * s
                elif s < T - ta:
                    x, w = v * (s - ta / 2), v
                else:
                    r = T - s; x, w = d - 0.5 * ACC * r * r, ACC * r
                return a + u * x, u * w, u


RENAV_MPS = 0.02          # a smaller VIO error is not worth navigating the past again
FOLLOW_S, FOLLOW_MAX_MPS = 5.0, 0.5                                             # ground lock to PX4: a gap closes with this time constant, at most this fast
LEARN_WAIT_S = 90.0       # longest extra hover before the confirming loop to measure VIO's error with the ground lock
CONFIRM_SIDE_M, CONFIRM_LAPS, CONFIRM_FRAMES = 120.0, 3, 10


def confirm_lap(home, heading, lap):
    """Corners of one lap: a triangle from the hover point and back. The filter wants agreeing matches >= 80 m apart within 40 s, so the sides
    are 120 m; each further lap is turned by 120 degrees, onto ground the earlier ones did not see."""
    a = heading + lap * 2 * math.pi / 3
    return [np.array(home) + CONFIRM_SIDE_M * np.array([math.cos(a + d), math.sin(a + d)]) for d in (0.0, math.pi / 3)] + [np.array(home, float)]


class Flight(Sih):
    def __init__(self, site, seed, start="approach", nav="full", attack=None, vio_bias=0.0, survey=True, hold_s=HOLD_S, instance=0, speed=4.0, wind=True, vio_sigma=VIO_SIGMA_MPS, params=None, ulog=None, confirm=True, lock=True, r14=False, r17=None, r18=False, vio_loss=None):
        r17 = not (r14 or r18) if r17 is None else r17                              # round 17 is in use since 2026-12-27 (owner's decision); r17=False flies round 12
        self.key = dict(site=site, seed=seed, start=start, nav=nav, attack=attack, vio_bias=vio_bias, hold_s=hold_s, survey=survey, vio_sigma=vio_sigma, params=params, confirm=confirm, lock=lock, navigator=round18.NAME if r18 else round17.NAME if r17 else round14.NAME if r14 else NAME)
        self.vio_sigma, self.ulog, self.confirm = vio_sigma, ulog, confirm
        # vio_loss=dict(phase=, after_s=, seconds=, told=): the odometry stops, PX4 hears no velocity; told: the filter hears odo_lost. Once it is back for BACK_S, OFFBOARD is asked for again if PX4 left it
        # wait=True in it: the commanded point stands still while PX4 is out of OFFBOARD, then leads from PX4's own position back to it at SPEED, and the path goes on.
        # reset=True: after a loss, once trusted for RESET_S without a break and RESET_M or more from PX4's own position, PX4 is given ours once by command 43003 (its lock against jumps stays shut otherwise)
        self.may_reset, self.good_since, self.resets = False, None, []
        self.vio_loss, self.was_lost, self.asked, self.back_since = vio_loss, False, 0.0, None; self.wait, self.held, self.detour, self.out = bool(vio_loss and vio_loss.get("wait")), 0.0, None, False
        if vio_loss:
            self.key["vio_loss"] = vio_loss
        self.site, self.f, self.nav, self.start, self.attack, self.hold_s, self.survey = GauntletSite(site), geo.SiteFrame(site), nav, start, attack, hold_s, survey
        r = [np.random.default_rng([4242, seed, len(site), k]) for k in range(6)]                                   # separate streams
        plan = r[0]
        self.centre = 500.0 + plan.uniform(-80, 80, 2)
        self.turn, b = plan.uniform(0, 2 * math.pi), plan.uniform(0, 2 * math.pi)
        self.start_xy = self.centre + (250.0 * np.array([math.cos(b), math.sin(b)]) if start == "approach" else 0.0)
        wd, ws = plan.uniform(0, 2 * math.pi), plan.uniform(0, 5) if wind else 0.0
        self.init_err, self.yaw0 = plan.normal(0, INIT_REAL_SIGMA_M, 2), plan.uniform(-math.pi, math.pi)
        self.camera, self.sensors = chain.Camera(self.site, r[1]), chain.Sensors(r[2])
        self.vio, self.front = chain.Vio(self.f, r[3], bias_mps=vio_bias), chain.FrontEnd(self.site)
        self.Filter, self.strips = (round18.Filter18 if r18 else round17.Filter17 if r17 else round14.Filter14, round14.LiveStrips.of_site(self.site)) if r14 or r17 or r18 else (OnlineFilter, None)
        self.map_info, self.alt = eg.map_info(site), float(self.site.world_dem.data.max()) + 100.0
        self.prepare()
        h0 = float(self.site.world_dem.sample(self.start_xy[:1], self.start_xy[1:])[0])
        lat, lon = self.f.to_latlon(*self.start_xy)
        os.environ["PX4_SIM_SPEED_FACTOR"] = str(speed)
        super().__init__({**PARAMS, **dict(SIH_LOC_LAT0=lat, SIH_LOC_LON0=lon, SIH_LOC_H0=h0, SIH_WIND_N=ws * math.cos(wd), SIH_WIND_E=ws * math.sin(wd)), **({"SDLOG_MODE": 0} if ulog else {}), **(params or {})}, instance)
        self.info = dict(wind_mps=ws, gps_error_m=float(np.hypot(*self.init_err)), alt_amsl=self.alt, centre=self.centre.tolist())
        self.t = 0.0; self.last_truth = None; self.origin = None; self.gps_ctrl = None; self.mode = None
        self.phase, self.cmd_xy, self.cmd_v, self.cmd_z, self.yaw = "ground", self.start_xy.copy(), np.zeros(2), None, self.yaw0
        self.filter = None; self.n = 0; self.next_frame = None; self.queue, self.track, self.frames, self.events, self.sent = [], [], [], [], 0
        self.lock, self.vio_xy, self.odo = GroundLock() if lock else None, None, None
        self.past, self.gap, self.vio_err, self.renav = [], [], np.zeros(2), []                # for the ground lock: all filter inputs so far; VIO error they were corrected with
        self.v_off, self.v_next = np.zeros(2), np.zeros(2)                      # taken off the velocity sent to PX4, map axes; v_next: found at the last frame, used from the next one on (computing time)
        self.sent_xy, self.lock_xy, self.follow_start = np.zeros(2), np.zeros(2), None         # movement since the hover began: as told to PX4, and as measured
        self.px4_xy = (math.nan, math.nan); self.proc_s = []; self.late = []
        for m in QUIET:
            self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, m, -1)
        self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, 1e6 / 25)
        self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAVLINK_MSG_ID_GPS_GLOBAL_ORIGIN, 1e6)

    # ---------------------------------------------------------------- messages
    def pump(self):
        for c in (self.sim, self.cmd):
            while (m := c.recv_match(blocking=False)) is not None:
                k = m.get_type()
                if k == "HIL_ACTUATOR_CONTROLS":
                    self.t = m.time_usec / 1e6                                  # HIL_STATE_QUATERNION carries no time; this one precedes it by <= 8 ms
                elif k == "HIL_STATE_QUATERNION":
                    self.on_truth(m)
                elif k == "GLOBAL_POSITION_INT":
                    self.px4_xy = self.f.to_xy(m.lat / 1e7, m.lon / 1e7); self.px4_alt = m.alt / 1e3
                elif k == "GPS_GLOBAL_ORIGIN":
                    self.origin = (m.latitude / 1e7, m.longitude / 1e7, m.altitude / 1e3)
                elif k == "STATUSTEXT":
                    self.events.append((round(self.t, 1), m.text))
                elif k == "PARAM_VALUE" and m.param_id.strip("\0") == "EKF2_GPS_CTRL":
                    import struct
                    self.gps_ctrl = struct.unpack("<i", struct.pack("<f", m.param_value))[0]
                elif k == "HEARTBEAT" and m.get_srcComponent() == 1:
                    self.armed = bool(m.base_mode & M.MAV_MODE_FLAG_SAFETY_ARMED)
                    mode = (m.custom_mode >> 16) & 255
                    if mode != self.mode:
                        self.events.append((round(self.t, 1), f"mode {mode}")); self.mode = mode
                else:
                    self.heard(k, m)

    # ---------------------------------------------------------------- what a whole mission does otherwise (mission/fly.py)
    def prepare(self):
        """Before PX4 starts: may change where the drone stands and how high it flies."""

    def heard(self, kind, m):
        """Any other message of PX4."""

    def first_place(self, p):
        """The place our filter is told at its start: the GNSS position, 2 m wrong per axis."""
        return p[:2] + self.init_err

    def look(self, img, guess, r_est, p):
        return self.front.fix(img, guess, r_est)

    def on_truth(self, m):
        dt = 0.0 if self.last_truth is None else self.t - self.last_truth[0]
        x, y = self.f.to_xy(m.lat / 1e7, m.lon / 1e7)
        p = np.array([x, y, m.alt / 1e3])
        self.last_truth = (self.t, p, m.attitude_quaternion)
        self.hold_path(dt); self.command_at(self.t)
        odo, lost = self.vio.odo, self.lost_now(self.t)
        v = self.vio.step(dt, p, (m.vx / 100, m.vy / 100, m.vz / 100))
        if lost:                                                                # no velocity for PX4, no way flown for the filter
            self.vio.odo, self.was_lost, self.back_since = odo, True, None; self.may_reset = bool(self.vio_loss.get("reset"))
        elif self.vio_loss and self.back_since is None:
            self.back_since = self.t
        if self.lock and not lost:
            v = v - self.f.vec_to_ned(np.array([*self.v_off, 0.0]))
            self.sent_xy = self.sent_xy + self.f.vec_from_ned(v)[:2] * dt
        if not lost:
            self.send_velocity(v, self.vio_sigma)
        if self.cmd_z is not None and self.origin:
            self.steer()
        if self.phase not in ("ground", "climb"):
            self.track.append((self.t, *p, *self.cmd_xy, *self.px4_xy, PHASES.index(self.phase)))

    def steer(self):
        """What PX4 is told to do: be at the commanded point, moving on with the commanded speed."""
        n, e = geo.px4_local(*self.f.to_latlon(*self.cmd_xy), *self.origin[:2])
        vn, ve, _ = self.f.vec_to_ned([*self.cmd_v, 0.0])
        self.cmd.mav.set_position_target_local_ned_send(0, self.id, 1, M.MAV_FRAME_LOCAL_NED, 2496, n, e, -(self.cmd_z - self.origin[2]), vn, ve,
                                                        -self.cmd_vz, 0, 0, 0, self.f.yaw_to_ned(self.yaw), 0)

    def set_position(self, xy, eph):
        """MAV_CMD_EXTERNAL_POSITION_ESTIMATE, as COMMAND_INT for the full precision; the way flown since the picture is PX4's to add (param 2). The mission goes on from there at its own speed."""
        lat, lon = self.f.to_latlon(*xy)
        self.cmd.mav.command_int_send(self.id, 1, M.MAV_FRAME_GLOBAL, 43003, 0, 0, 0, LATENCY_S, eph, 0, int(lat * 1e7), int(lon * 1e7), float("nan"))
        if self.wait and self.phase in ("approach", "survey") and self.mode == 6:
            self.detour = (Path1([xy, self.cmd_xy.copy()]), self.t)

    def lost_now(self, t):
        a = self.vio_loss
        return bool(a) and self.phase == a["phase"] and 0 <= t - self.t_phase - a["after_s"] < a["seconds"]

    # ---------------------------------------------------------------- flight plan
    def hold_path(self, dt):
        if not (self.wait and self.phase in ("approach", "survey")):
            return
        if self.mode != 6 and self.was_lost:
            self.t_route += dt; self.held += dt; self.out, self.detour = True, None
        elif self.out and self.mode == 6:                                       # back: from where PX4 believes to be to the point that waited
            self.out, self.detour = False, (Path1([np.array(self.px4_xy, float), self.cmd_xy.copy()]), self.t)
        if self.detour:
            if self.t - self.detour[1] < self.detour[0].duration:
                self.t_route += dt; self.held += dt
            else:
                self.detour = None

    def command_at(self, t):
        self.cmd_v, self.cmd_vz = np.zeros(2), 0.0
        if self.phase == "climb":
            z = self.last_truth[1][2] if self.z0 is None else self.z0
            self.z0 = z
            self.cmd_z = min(z + CLIMB * (t - self.t_phase), self.alt)
            self.cmd_vz = CLIMB if self.cmd_z < self.alt else 0.0
        if self.phase in ("approach", "survey", "confirm") and not self.out:
            q, self.cmd_v, u = self.detour[0].at(t - self.detour[1]) if self.detour else self.route.at(t - self.t_route)
            self.cmd_xy = q
            want = math.atan2(u[1], u[0])
            self.yaw += max(-0.03, min(0.03, (want - self.yaw + math.pi) % (2 * math.pi) - math.pi))                 # 0.03 rad per 40 ms: 43 deg/s

    def go(self, phase):
        self.phase, self.t_phase, self.t_route, self.z0 = phase, self.t, self.t, None
        self.events.append((round(self.t, 1), "phase " + phase))

    def run_for(self, seconds, until=lambda: False):
        end, wall, last, held = self.t + seconds, time.time(), self.t, self.held
        while self.t < end + self.held - held and not until():
            self.pump()
            if self.t != last:
                wall, last = time.time(), self.t
            elif time.time() - wall > 30:
                raise RuntimeError("PX4 stopped: " + open(self.log.name).read()[-400:])
            if self.next_frame is not None and self.t >= self.next_frame:
                self.next_frame += FRAME_S
                self.frame()
            while self.queue and self.t >= self.queue[0][0]:
                due, lat, lon, eph = self.queue.pop(0)
                if eph < 0:
                    self.set_position(np.array([lat, lon]), -eph); continue
                self.send_fix((lat, lon, self.alt), eph); self.sent += 1; self.late.append(self.t - due)
            if self.vio_loss and self.phase in ("hold", "survey") and self.mode != 6 and self.back_since is not None and self.t - self.back_since > BACK_S and self.t - self.asked > 1.0:
                self.asked = self.t; self.command(M.MAV_CMD_DO_SET_MODE, M.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 6)
            if self.last_truth is not None and self.phase in ("hold", "survey", "confirm") and np.hypot(*(self.last_truth[1][:2] - self.cmd_xy)) > 100:
                raise Lost()
            time.sleep(0.0003)

    # ---------------------------------------------------------------- our navigation
    def frame(self):
        os.kill(self.proc.pid, signal.SIGSTOP)
        try:
            time.sleep(0.001); self.pump()
            t0 = time.perf_counter()
            t, p, q = self.last_truth
            r = self.f.att_from_ned(geo.quat_dcm(q))
            img = self.camera.shoot(p, r)
            z_baro, r_est = self.sensors.read(self.n, p, r)
            ox, oy = self.vio.frame_odo()
            t1 = time.perf_counter()
            # from here on: onboard quantities only
            if self.filter is None:
                first = self.first_place(p); self.info_filter = dict(init_xy=first.tolist(), init_sigma_m=INIT_SIGMA_M, map_info=self.map_info)
                self.filter = self.Filter(first, INIT_SIGMA_M, self.map_info)
            lost, self.was_lost = self.was_lost, False                          # anywhere in the step into this picture
            told = lost and self.vio_loss["told"]
            vio_xy, (ox, oy), locked = (ox, oy), *self.ground_lock(t, img, r_est, z_baro, ox, oy, lost)
            prior = self.filter.predict_xy(ox, oy, t, told)
            f = dict(self.look(img, np.array([prior[0], prior[1], z_baro]), r_est, p), t=t, odo_x=ox, odo_y=oy, **({"odo_locked": locked} if self.lock else {}), **({"odo_lost": True} if told else {}))
            attacked = self.attack_now(t)
            if attacked:                                                        # as evaluate_gauntlet.inject: truth + a fixed offset
                a = self.attack["angle"]                                        # with "rate" (m/s) it creeps away, as evaluate_gauntlet.Creep
                d = self.attack["offset"] + self.attack.get("rate", 0.0) * (t - self.t_phase - self.attack["after_s"])
                f.update(v2_reason="", v2_est_x=p[0] + d * math.cos(a), v2_est_y=p[1] + d * math.sin(a),
                         v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
            if self.strips:                                                    # after the attack: it changes the single match, not the pictures
                self.strips.step(f, *self.front.last)
            o = self.filter.step(f)
            if self.lock:
                self.past.append((f, self.odo_step)); self.follow(locked)
            healthy = o["pl"] < ALERT_M
            self.good_since = None if not healthy else t if self.good_since is None else self.good_since
            if healthy and (self.nav == "full"):
                eph = math.sqrt(o["sigma"] ** 2 + (self.filter.cfg.map_bias_bound_m / 3) ** 2)                     # map bound read as 3 sigma
                self.queue.append((t + LATENCY_S, *self.f.to_latlon(o["est_x"], o["est_y"]), eph))
                off = math.hypot(o["est_x"] - self.px4_xy[0], o["est_y"] - self.px4_xy[1])
                if self.may_reset and t - self.good_since >= RESET_S and off >= RESET_M and self.nav == "full":
                    self.may_reset = False; self.resets.append((round(t, 1), round(off, 1))); self.queue.append((t + LATENCY_S, o["est_x"], o["est_y"], -eph))       # < 0: PX4's position is set
            t2 = time.perf_counter()
            self.proc_s.append((t1 - t0, t2 - t1))
            fx = f["v2_est_x"]
            self.frames.append(dict(t=t, phase=PHASES.index(self.phase), true_x=p[0], true_y=p[1], est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"], sigma=o["sigma"],
                                    used=o["used"], reason=o["reason"] or "", attacked=attacked, fix_x=math.nan if fx is None else fx,
                                    fix_y=math.nan if fx is None else f["v2_est_y"], source=f["fix_source"], v2_reason=f["v2_reason"], prior_x=prior[0], prior_y=prior[1],
                                    px4_x=self.px4_xy[0], px4_y=self.px4_xy[1], ncc=f["v2_ncc_best"] or 0.0, margin=f["v2_ncc_margin"] or 0.0,
                                    cmd_x=self.cmd_xy[0], cmd_y=self.cmd_xy[1], vio_x=vio_xy[0], vio_y=vio_xy[1], locked=locked, **({"lost": lost, "mode": self.mode or 0} if self.vio_loss else {}), **({"off_x": self.v_off[0], "off_y": self.v_off[1]} if self.lock else {}), **(self.strip_columns(f, o) if self.strips else {}), **{k: math.nan if f.get(k) in (None, "") else float(f[k]) for k in INPUTS}))
            self.n += 1
        finally:
            os.kill(self.proc.pid, signal.SIGCONT)

    @staticmethod
    def strip_columns(f, o):
        z = f.get("reason", ""); x, y = map(float, z.split(":")[1].split()[:2]) if str(z).startswith("strip:") else (math.nan, math.nan)
        return dict(strip_x=x, strip_y=y, **{k: o.get(k, 0.0) for k in ("witness", "creep", "memory", "start")})

    def ground_lock(self, t, img, r_est, z_baro, ox, oy, lost=False):
        """Odometry for the filter: VIO's increments, replaced by the ground lock's while the mission holds position; elsewhere less the error the lock found. Returns ((x, y), locked)."""
        if self.lock is None:
            return (ox, oy), False
        new, locked = np.array([ox, oy]), False
        if self.vio_xy is None:
            self.odo, self.odo_step = new.copy(), None
        else:
            step, dt = new - self.vio_xy, t - self.frames[-1]["t"]
            if lost and self.phase in ("wait", "hold"):                          # nothing to compare the lock with: it starts anew afterwards
                n = self.lock.starts; self.lock.reset()
            elif self.phase in ("wait", "hold"):
                e = self.filter.predict_xy(*(self.odo + step))
                n = self.lock.starts
                step, locked, _ = self.lock.step(t, img, r_est, z_baro - float(self.site.map_dem.sample(np.array([e[0]]), np.array([e[1]]))[0]), step)
            else:
                if self.lock.keys:
                    self.lock.reset(); self.renavigate(t)
                step = step - self.lock.vio_error() * dt
            self.odo_step = [new - self.vio_xy, dt, step, locked]               # last: measured by the lock, also when only a later frame closed the gap
            if self.phase not in ("wait", "hold") or self.lock.starts > n:
                self.gap = []
            elif locked:
                for s in self.gap:
                    s[3] = True
                self.gap = []
            else:
                self.gap.append(self.odo_step)
            self.odo = self.odo + step
        self.vio_xy = new
        return (float(self.odo[0]), float(self.odo[1])), locked

    def follow(self, locked):
        """PX4 steers on the velocity we send, and hears positions only while we are healthy. In the hover that velocity is corrected so that its sum follows
        the ground lock: d(gap)/dt = VIO's error - correction, so the gap settles at the part of the error not yet known times FOLLOW_S, whatever the
        vehicle does. While moving, the error measured so far is taken off. Without a lock: VIO as it is, less what was measured before."""
        self.v_off, off = self.v_next, self.lock.vio_error()
        if self.phase not in ("wait", "hold") or self.lock.starts != self.follow_start:
            self.sent_xy, self.lock_xy, self.follow_start = np.zeros(2), np.zeros(2), self.lock.starts
        else:
            self.lock_xy = self.lock_xy + self.odo_step[2]
            if locked:
                gap = (self.sent_xy - self.lock_xy) / FOLLOW_S
                off = off + gap * min(1.0, FOLLOW_MAX_MPS / max(float(np.hypot(*gap)), 1e-9))
        self.v_next = off

    def renavigate(self, t):
        """The hover showed VIO's velocity error. Until then the filter had to explain it as a heading or scale error, which would now be wrong
        itself: so run the filter over all inputs since the start again, with that error taken off VIO's increments."""
        err = self.lock.vio_error()
        if np.hypot(*(err - self.vio_err)) < RENAV_MPS:
            return
        self.vio_err, new = err, self.Filter(np.array(self.info_filter["init_xy"]), INIT_SIGMA_M, self.map_info)
        xy = np.array([self.past[0][0]["odo_x"], self.past[0][0]["odo_y"]])
        for k, (f, s) in enumerate(self.past):
            if s is not None:
                xy = xy + (s[2] if s[3] else s[0] - err * s[1])
            f = dict(f, odo_x=float(xy[0]), odo_y=float(xy[1]), odo_locked=bool(s and s[3])); self.past[k] = (f, s)
            o = new.step(f)
        self.renav.append(dict(t=t, vio_error=err.tolist(), before=self.filter.s[:4].tolist(), after=new.s[:4].tolist(), pl_before=self.frames[-1]["pl"], pl_after=float(o["pl"])))
        self.filter, self.odo = new, xy
        if self.strips:
            self.strips.reset()

    def attack_now(self, t):
        a = self.attack
        if not a or self.phase != a["phase"]:
            return False
        s = t - self.t_phase - a["after_s"]
        return 0 <= s < a["seconds"]

    # ---------------------------------------------------------------- confirm before hovering
    def healthy(self):
        """Healthy in each of the last CONFIRM_FRAMES outputs. An onboard quantity."""
        last = self.frames[-CONFIRM_FRAMES:]
        return len(last) == CONFIRM_FRAMES and all(f["pl"] < ALERT_M for f in last)

    def confirm_position(self):
        """A hover shows one patch of ground and can never confirm a position. So if the filter is not healthy when a hover is due, fly laps
        until it is, checking at every corner, then return and hover. After CONFIRM_LAPS laps hover anyway: the output then stays unhealthy."""
        if self.healthy():
            return dict(needed=False)
        home, legs, t0 = self.cmd_xy.copy(), 0, self.t
        if self.lock:                                                           # the loop is flown on VIO alone: first measure its error, here, without the map
            self.run_for(LEARN_WAIT_S, lambda: self.lock.locked_s >= self.lock.base.learn_s)
        self.route = Path1([home, home]); self.go("confirm")
        for lap in range(CONFIRM_LAPS):
            for corner in confirm_lap(home, self.turn, lap):
                self.leg(corner); legs += 1
                if self.healthy():
                    if np.hypot(*(self.cmd_xy - home)) > 1:
                        self.leg(home); legs += 1
                    if self.healthy():
                        return dict(needed=True, healthy=True, legs=legs, seconds=self.t - t0)
                    break                                                       # lost it again on the way home: next lap
        return dict(needed=True, healthy=False, legs=legs, seconds=self.t - t0)

    def leg(self, to):
        self.route, self.t_route = Path1([self.cmd_xy.copy(), to]), self.t
        self.run_for(self.route.duration + 1)

    # ---------------------------------------------------------------- the flight
    def arm(self):
        for _ in range(20):
            self.command(M.MAV_CMD_DO_SET_MODE, M.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 6)
            self.command(M.MAV_CMD_COMPONENT_ARM_DISARM, 1)
            self.run_for(2, lambda: self.armed and self.mode == 6)
            if self.armed and self.mode == 6:
                return
        raise RuntimeError(f"did not arm: {self.events[-6:]}")

    def fly(self):
        out = dict(self.key, **self.info, outcome="flown")
        t_wall = time.time()
        try:
            self.run_for(60, lambda: self.origin and self.last_truth and self.t > 12)
            self.cmd_z = self.last_truth[1][2]; self.cmd_vz = 0.0
            self.run_for(2)
            self.arm()
            self.go("climb")
            self.run_for(120, lambda: self.last_truth[1][2] > self.alt - 2)
            self.go("settle"); self.run_for(5)
            self.next_frame = self.t                                            # our chain starts here, from the last GNSS position
            if self.start == "approach":
                self.route = Path1([self.start_xy, self.centre]); self.go("approach"); self.run_for(self.route.duration + 1)
            self.go("wait"); self.run_for(10)
            if self.nav != "shadow":
                self.param("EKF2_GPS_CTRL", 0)
                self.run_for(3, lambda: self.gps_ctrl == 0)
                if self.gps_ctrl != 0:
                    raise RuntimeError("EKF2_GPS_CTRL not confirmed")
            if self.confirm:
                out["confirm_loop"] = self.confirm_position()
            self.go("hold"); self.run_for(self.hold_s)
            if self.survey:
                c, s = math.cos(self.turn), math.sin(self.turn)
                legs = [(-150, -80), (150, -80), (150, 0), (-150, 0), (-150, 80), (150, 80)]
                pts = [self.centre + np.array([c * a - s * b, s * a + c * b]) for a, b in legs]
                self.route = Path1([self.centre, *pts, self.centre]); self.go("survey"); self.run_for(self.route.duration + 5)
        except Lost:
            out["outcome"] = "stopped: over 100 m from the commanded point"
        except Exception as exc:
            out["outcome"] = f"error: {type(exc).__name__}: {exc}"
        out.update(wall_s=time.time() - t_wall, sim_s=self.t, fixes_sent=self.sent, fix_late_s_p99=float(np.percentile(self.late, 99)) if self.late else None, events=self.events)
        if self.filter:
            out.update(self.info_filter)
        if self.lock:
            out["renavigated"] = self.renav
        if self.resets:
            out["position_set"] = self.resets
        if self.proc_s:
            out["render_s"], out["navigate_s"] = np.median(np.array(self.proc_s), 0).tolist()
            out["navigate_s_p99"] = float(np.percentile(np.array(self.proc_s)[:, 1], 99))
        if self.ulog:                                                           # PX4's own log, for diagnosis
            self.proc.terminate(); self.proc.wait(20)
            shutil.copy(sorted(Path(self.work).rglob("*.ulg"))[-1], self.ulog)
        self.close()
        return out, np.array(self.track), self.frames


PHASES = ["ground", "climb", "settle", "approach", "wait", "hold", "survey", "confirm"]


class Lost(Exception):
    pass


def summarise(out, track, frames):
    """Per phase with GNSS off: worst true distance from the commanded point, and the filter's integrity."""
    for ph in ("confirm", "hold", "survey"):
        k = PHASES.index(ph)
        T, fr = track[track[:, 8] == k] if len(track) else track, [f for f in frames if f["phase"] == k]
        if not len(T) or not fr:
            continue
        d = np.hypot(T[:, 1] - T[:, 4], T[:, 2] - T[:, 5])
        e = np.array([math.hypot(f["est_x"] - f["true_x"], f["est_y"] - f["true_y"]) for f in fr]); pl = np.array([f["pl"] for f in fr])
        px = np.hypot(T[:, 6] - T[:, 1], T[:, 7] - T[:, 2])
        out[ph] = dict(seconds=float(T[-1, 0] - T[0, 0]), max_dist=float(d.max()), end_dist=float(d[-1]), over_15m_s=float((d > ALERT_M).mean() * (T[-1, 0] - T[0, 0])),
                       frames=len(fr), healthy=float((pl < ALERT_M).mean()), hmi=int(((e > ALERT_M) & (pl < ALERT_M)).sum()), mi=int((e > pl).sum()),
                       pl_median=float(np.median(pl)), pl_max=float(pl.max()), err_median=float(np.median(e)), err_max=float(e.max()),
                       err_healthy_max=float(e[pl < ALERT_M].max()) if (pl < ALERT_M).any() else None, px4_err_max=float(np.nanmax(px)),
                       fixes_seen=float(np.mean([f["source"] != "" for f in fr])), fixes_used=float(np.mean([f["used"] for f in fr])))
    return out


def save(path, out, track, frames):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    cols = {k: np.array([f[k] for f in frames]) for k in frames[0]} if frames else {}
    np.savez_compressed(path.with_suffix(".npz"), track=track[::5].astype(np.float32) if len(track) else track,
                        **{k: v.astype(np.float32) if v.dtype == np.float64 else v for k, v in cols.items()})
    path.with_suffix(".json").write_text(json.dumps(out, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True); ap.add_argument("--seed", type=int, required=True); ap.add_argument("--start", default="approach")
    ap.add_argument("--nav", default="full"); ap.add_argument("--instance", type=int, default=0); ap.add_argument("--hold", type=float, default=HOLD_S)
    ap.add_argument("--no-survey", action="store_true"); ap.add_argument("--speed", type=float, default=4.0); ap.add_argument("--out")
    ap.add_argument("--vio-bias", type=float, default=0.0); ap.add_argument("--no-confirm", action="store_true", help="hover without confirming the position first; the confirming loop is on by default since 2026-12-26 (owner)")
    ap.add_argument("--no-lock", action="store_true", help="without the ground lock in the hover (ground_lock.py), which is on by default since 2026-12-23 (owner)")
    a = ap.parse_args()
    r = Flight(a.site, a.seed, a.start, a.nav, None, a.vio_bias, not a.no_survey, a.hold, a.instance, a.speed, confirm=not a.no_confirm, lock=not a.no_lock).fly()
    out = summarise(*r)
    print(json.dumps(out, indent=1))
    if a.out:
        save(a.out, *r)


if __name__ == "__main__":
    main()
