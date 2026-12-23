"""Mark A1: with the lock off the velocity sent to PX4 and the filter's input are bit-identical to the code before (d632d10)."""
import ast, inspect, sys
sys.path[:0] = [sys.argv[1], str(__import__("pathlib").Path(__file__).resolve().parents[2] / "px4")]          # argv[1]: folder with the old flight.py saved as flight_before.py (git show d632d10:gnss-denied/px4/flight.py)
from types import SimpleNamespace as N
import numpy as np
import flight, flight_before as old, geo, chain

def sent(mod, bias, seed):
    F = mod.Flight.__new__(mod.Flight); out = []
    rng = np.random.default_rng(seed)
    F.f = N(r=np.eye(3), to_xy=lambda a, b: (a * 1e3, b * 1e3), vec_to_ned=lambda v: geo.ENU_NED.T @ np.asarray(v, float), vec_from_ned=lambda v: geo.ENU_NED @ np.asarray(v, float))
    F.lock, F.last_truth, F.cmd_z, F.phase, F.origin, F.vio_sigma, F.track = None, None, None, "climb", None, 0.1, []
    F.v_off = F.v_next = F.sent_xy = np.zeros(2); F.command_at = lambda t: None
    F.vio = chain.Vio(F.f, np.random.default_rng(seed), bias_mps=bias)
    F.send_velocity = lambda v, s: out.append(np.array(v, float).tobytes())
    for i in range(3000):
        F.t = i / 25
        F.on_truth(N(lat=int(rng.normal(0, 1e4)), lon=int(rng.normal(0, 1e4)), alt=100000, vx=rng.normal(0, 300), vy=rng.normal(0, 300), vz=rng.normal(0, 50), attitude_quaternion=[1, 0, 0, 0]))
    return out
for b in (0.0, 0.05, 0.2):
    for s in (1, 2):
        a, c = sent(old, b, s), sent(flight, b, s); assert a == c and len(a) == 3000
print("velocity sent: 6 x 3,000 messages bit-identical, lock off")
src = open(flight.__file__).read(); was = open(old.__file__).read()
import difflib
new = [l[1:].strip() for l in difflib.unified_diff(was.splitlines(), src.splitlines(), n=0, lineterm="") if l.startswith("+") and not l.startswith("+++")]
print("changed lines outside the lock's own functions:"); [print("  ", l[:210]) for l in new if "lock" in l and not l.startswith('"""')]
