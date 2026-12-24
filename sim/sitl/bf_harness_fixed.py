#!/usr/bin/env python3
"""Run Betaflight's own SITL harness (src/test/sitl/sitl_harness.py) with its FDM packet fixed to match the
firmware it ships with (pinned e1187fd). Betaflight's files are not edited; three module globals are overridden.

The harness was written for an older SITL bridge. At e1187fd the firmware's own headers define:
  rz   sitl_attitude.h  q = Rz(-pi/2) * M          harness pre-rotated by Rz(-pi/2): heading read 180 deg off
  yaw  sitl_gyro.h      yaw = -wz_FRD (FRD: CW +)   harness sent -yaw_cw: yaw feedback inverted, the quad spins
  acc  sitl_gyro.h      Gazebo: keep X, negate Y, Z harness negated all three: forward specific force inverted
  hover SITL target.h   AP_HOVER_THROTTLE 1530 us   harness model hovers at ~0.30 (the old 1275 default): holds sit 1 m high
Symptom with the stock harness: after AUTOPILOT engages the quad tilts the wrong way, spins and crashes
(evidence/board-c/sitl/DIAGNOSIS.md). Turn individual fixes off with --fix none, or --fix rz,yaw,acc for ablation.

    python3 -I sim/sitl/bf_harness_fixed.py <path/to/sitl_harness.py> --binary <SITL> --scenario <name> [...]
"""
import importlib.util
import math
import sys

harness = sys.argv.pop(1)
FIX = ["rz", "yaw", "acc", "hover"]
if "--fix" in sys.argv:
    i = sys.argv.index("--fix")
    FIX = [f for f in sys.argv[i + 1].split(",") if f != "none"]
    del sys.argv[i:i + 2]

spec = importlib.util.spec_from_file_location("sitl_harness", harness)
h = importlib.util.module_from_spec(spec)
sys.modules["sitl_harness"] = h
spec.loader.exec_module(h)

if "rz" in FIX:
    h.K_RZ_NEG90 = (math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))        # Rz(+pi/2); the name is the harness's
if "yaw" in FIX:
    for cls in (h.MotionModel, h.WingMotionModel):
        _br = cls.body_rates
        cls.body_rates = lambda self, _br=_br: (lambda r: [r[0], r[1], -r[2]])(_br(self))   # emitted -(-cw) = cw
if "acc" in FIX:
    _qri = h.quat_rotate_inv
    h.quat_rotate_inv = lambda q, v: (lambda r: (-r[0], r[1], r[2]))(_qri(q, v))          # emitted X = +f_x
if "hover" in FIX:  # the harness model hovers near 0.30 thrust (~1275-1300 us); the Gazebo-bridge SITL build
    # defaults ap_hover_throttle to 1530 us (the Gazebo iris), so the altitude I-term saturates 1 m off target
    _obc = h.base_config
    h.base_config = lambda extra: _obc(extra) + ["set ap_hover_throttle = 1275"]
print("[fixed-harness] fixes applied:", ",".join(FIX) or "none", flush=True)

sys.argv = [harness] + sys.argv[1:]
h.main()
