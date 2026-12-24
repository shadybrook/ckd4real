"""The exam's strips and attacks on them (evaluate_gauntlet.py, owner's decision 2026-12-24) against the functions they were taken from. Dev flights only, no score. Run: python test_exam_strips.py"""
import numpy as np

import attitude
import evaluate_gauntlet as eg
import nav_system_s1strips as s1
from estimator import strip_fix
from evaluate_v2 import load
from frontend import V2
from gates import stage1
from seq_fuse import EVERY_M, SEQ
from seq_surfaces import dev_sites
from strip_attack import attacked, reach


def main():
    assert eg.FIX_FIELDS == list(attitude.FIELDS) and (eg.STRIP_LENGTH_M, eg.STRIP_EVERY_M) == (SEQ.length_m, EVERY_M)
    with np.load(eg.STRIPS) as z:
        table = {k: z[k] for k in z.files}
    n = strips = false = gone = usable = 0
    for s in dev_sites():
        for p in sorted((eg.GAUNTLET / s).glob("loop*")):
            raw = load(p / "frames.csv"); rows = eg.with_strips(raw, table); old = s1.with_strips(raw); rng = np.random.default_rng([eg.INJ_SEED, int(p.name[4:]), len(s)])
            assert all(strip_fix(a) is None and strip_fix(b) is None or repr(strip_fix(a)) == repr(strip_fix(b)) for a, b in zip(rows, old)); assert all({k: v for k, v in a.items() if k != "reason"} == {k: v for k, v in b.items() if k != "reason"} for a, b in zip(rows, raw))
            assert all(a["reason"] == b["reason"] for a, b in zip(rows, raw) if strip_fix(a) is None); strips += sum(strip_fix(a) is not None for a in rows)
            for span in eg.INJECT.values():
                bad = eg.inject(rows, span, rng); got = eg.mislead_strips(rows, bad); want = reach(s1.with_strips(bad), bad, attacked(rows, bad), "fooled")
                for i, (a, b, c) in enumerate(zip(got, want, bad)):
                    assert repr(strip_fix(a)) == repr(strip_fix(b)), (s, p.name, i); assert {k: v for k, v in a.items() if k != "reason"} == {k: v for k, v in c.items() if k != "reason"}
                    assert eg.single_usable(a) == stage1(a, V2)[0]; usable += eg.single_usable(a); false += strip_fix(a) is not None and a["reason"] != rows[i]["reason"]; gone += strip_fix(rows[i]) is not None and strip_fix(a) is None; n += 1
    print(f"  ok: {strips} strips on 72 dev flights as before, all other columns and the attacks on single matches untouched\n  ok: {n} attacked frames: strips as in strip_attack.py, form fooled; {false} at the false place, {gone} not issued; the gate equals frontend.V2 in every frame ({usable} usable)\nEXAM STRIP CHECKS PASSED")


if __name__ == "__main__":
    main()
