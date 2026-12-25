"""PX4's own simulator (SIH, no graphics, no Gazebo) as a drone we can feed position fixes to.

Starts PX4 v1.18 SITL, talks MAVLink, and knows the simulator's true position. Fixes go in through
GLOBAL_POSITION_SENSOR -> aux_global_position, PX4's input for visual navigation; velocity through ODOMETRY.
"""
import math
import os
import shutil
import subprocess
import tempfile
import time

os.environ["MAVLINK20"] = "1"
from pymavlink import mavutil                                                   # noqa: E402

PX4 = os.environ.get("PX4_DIR", "/home/user/px4/px4-autopilot")
BUILD = f"{PX4}/build/px4_sitl_sih"
M = mavutil.mavlink
R_EARTH = 6378137.0


class Sih:
    def __init__(self, params, instance=0):
        if not 0 <= instance <= 9:
            raise ValueError("PX4 gives all instances above 9 the same port: two flights would mix their messages")
        self.work = tempfile.mkdtemp(prefix="sih_")
        env = dict(os.environ, PX4_SIM_MODEL="sihsim_quadx", PX4_SYS_AUTOSTART="10040", **{f"PX4_PARAM_{k}": str(v) for k, v in params.items()})
        self.log = open(f"{self.work}/px4.log", "w")
        self.proc = subprocess.Popen([f"{BUILD}/bin/px4", "-d", "-i", str(instance), "-w", self.work, f"{BUILD}/etc"], env=env,
                                     stdout=self.log, stderr=subprocess.STDOUT, cwd=self.work)
        self.cmd = mavutil.mavlink_connection(f"udpin:127.0.0.1:{14540 + instance}", source_system=1, source_component=197)
        self.sim = mavutil.mavlink_connection(f"udpin:127.0.0.1:{19410 + instance}")
        self.truth = self.est = self.vel = None
        self.q, self.texts, self.armed, self.t0, self.id = None, [], False, time.time(), instance + 1      # PX4 numbers itself so
        if self.cmd.wait_heartbeat(timeout=30) is None:
            raise RuntimeError("no heartbeat; see " + self.log.name)
        for msg, hz in ((M.MAVLINK_MSG_ID_GLOBAL_POSITION_INT, 20), (M.MAVLINK_MSG_ID_ESTIMATOR_STATUS, 5)):
            self.command(M.MAV_CMD_SET_MESSAGE_INTERVAL, msg, 1e6 / hz)

    def command(self, cmd, *p):
        self.cmd.mav.command_long_send(self.id, 1, cmd, 0, *(list(p) + [0] * (7 - len(p))))

    def param(self, name, value, integer=True):
        raw = mavutil.mavlink.MAV_PARAM_TYPE_INT32 if integer else mavutil.mavlink.MAV_PARAM_TYPE_REAL32
        import struct
        v = struct.unpack("<f", struct.pack("<i", int(value)))[0] if integer else float(value)
        self.cmd.mav.param_set_send(self.id, 1, name.encode(), v, raw)

    def spin(self, seconds, every=None):
        """Receive for `seconds`; call every(t) in between."""
        end = time.time() + seconds
        while time.time() < end:
            for c in (self.sim, self.cmd):
                while (m := c.recv_match(blocking=False)) is not None:
                    k = m.get_type()
                    if k == "HIL_STATE_QUATERNION":
                        self.truth = (m.lat / 1e7, m.lon / 1e7, m.alt / 1e3); self.vel = (m.vx / 100, m.vy / 100, m.vz / 100); self.q = m.attitude_quaternion
                    elif k == "GLOBAL_POSITION_INT":
                        self.est = (m.lat / 1e7, m.lon / 1e7, m.alt / 1e3)
                    elif k == "STATUSTEXT":
                        self.texts.append((time.time() - self.t0, m.text))
                    elif k == "HEARTBEAT" and m.get_srcComponent() == 1:
                        self.armed = bool(m.base_mode & M.MAV_MODE_FLAG_SAFETY_ARMED)
            if every:
                every(time.time())
            time.sleep(0.002)

    @staticmethod
    def shift(p, north, east):
        return p[0] + math.degrees(north / R_EARTH), p[1] + math.degrees(east / R_EARTH / math.cos(math.radians(p[0]))), p[2]

    def offset(self):
        """PX4's position minus the true one, metres (north, east)."""
        a, b = self.est, self.truth
        return math.radians(a[0] - b[0]) * R_EARTH, math.radians(a[1] - b[1]) * R_EARTH * math.cos(math.radians(b[0]))

    def send_fix(self, p, eph):
        self.cmd.mav.global_position_sensor_send(self.id, 1, 1, int(time.time() * 1e6), 0, 2, 0, int(p[0] * 1e7), int(p[1] * 1e7), float("nan"), p[2], eph, 3.0)

    def send_velocity(self, v, sigma, quality=100):
        nan, cov = float("nan"), [float("nan")] * 21
        vc = [0.0] * 21; vc[0] = vc[6] = vc[11] = sigma ** 2
        self.cmd.mav.odometry_send(int(time.time() * 1e6), M.MAV_FRAME_LOCAL_NED, M.MAV_FRAME_LOCAL_NED, nan, nan, nan, [nan] * 4,
                                   v[0], v[1], v[2], nan, nan, nan, cov, vc, 0, M.MAV_ESTIMATOR_TYPE_VIO, quality)

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.log.close(); self.cmd.close(); self.sim.close()
        shutil.rmtree(self.work, ignore_errors=True)
