"""Fly named sets of closed-loop flights, 4 at a time, into results/closed_loop/<set>/. Finished flights are skipped.

Seeds 1-5 are the exam; seeds from 900 are for development and never reported as results. Dev sites only (asserted).
Sets: shadow exam attack vertical control bias bias_control attack_lost s1_confirm s1_confirm_control vertical_confirm attack_confirm
      lock_bias20 lock_bias20_off lock_creep lock_s1 (marks: results/ground_lock/PASS_MARKS.md)
      creep; creep_v14 = the same flights by the former champion (fly_candidate.py nav_system_v14hover).
      live14_s1 live14_creep live14_poor live14_poor_r12 live14_attack: round 14 live (marks: results/live14/PASS_MARKS.md)
      live17_s1 live17_fooled live17_fooled_r12: round 17 live (marks: results/live17/PASS_MARKS.md)
      live19_s1 live19_fooled live19_fooled_r12: the same 24 flights with the version that goes into use (marks: results/near/ROUND18_MARKS.md, E7)
      live18_s1 live18_stuck live18_stuck_r17: the start as evidence live (marks: results/live18/PASS_MARKS.md)
Usage: python campaign.py --set exam [--workers 4] [--minutes 9]     (stops starting new flights after --minutes; call again to go on)
"""
import argparse
import json
import math
import multiprocessing as mp
import tempfile
import time
from pathlib import Path

import numpy as np

import flight
import evaluate_gauntlet as eg

OUT = eg.ROOT / "results" / "closed_loop"
GOOD, POOR = ["amboy", "west_texas", "garden_city", "kelso_mixed"], ["central_valley"]


def attack(site, seed, phase, seconds):
    a = np.random.default_rng([77, seed, len(site), int(seconds), len(phase)]).uniform(0, 2 * math.pi)
    return dict(phase=phase, after_s=30.0, seconds=float(seconds), angle=float(a), offset=30.0)


def tasks(name):
    """(file name, arguments of flight.Flight)"""
    T = []
    if name == "pilot":
        for s, seed, start, nav in (("amboy", 901, "approach", "full"), ("kelso_mixed", 902, "vertical", "full"),
                                    ("central_valley", 903, "approach", "full"), ("west_texas", 904, "approach", "vio_only")):
            T.append((f"{s}_{start}_{nav}_{seed}", dict(site=s, seed=seed, start=start, nav=nav)))
    if name == "tune1":                                                         # which PX4 weights? development seeds only
        for tag, kw in (("s015", dict(vio_sigma=0.15)), ("s05", dict(vio_sigma=0.5)), ("s10", dict(vio_sigma=1.0)), ("s05g5", dict(vio_sigma=0.5, params=dict(EKF2_AGP0_GATE=5.0)))):
            T.append((f"amboy_901_{tag}", dict(site="amboy", seed=901, hold_s=20.0, ulog=f"{tempfile.gettempdir()}/{tag}.ulg", **kw)))
    if name == "shadow":
        T = [(f"{s}_{k}", dict(site=s, seed=k, nav="shadow", hold_s=60.0)) for k in (1, 2) for s in GOOD + POOR]
    if name == "exam":                                                          # GNSS lost after a 250 m approach with our chain running
        T = [(f"{s}_{k}", dict(site=s, seed=k)) for k in range(1, 6) for s in GOOD + POOR]
    if name == "vertical":                                                      # GNSS lost right after a vertical climb
        T = [(f"{s}_{k}", dict(site=s, seed=k, start="vertical")) for k in range(1, 4) for s in GOOD + POOR]
    if name == "control":                                                       # the same flights with our fixes withheld throughout
        T = [(f"{s}_{k}", dict(site=s, seed=k, nav="vio_only")) for k in range(1, 4) for s in GOOD + POOR]
    if name in ("bias", "bias_control"):                                        # VIO with a constant 0.05 m/s velocity error on top
        nav = "full" if name == "bias" else "vio_only"
        T = [(f"{s}_{k}", dict(site=s, seed=k, nav=nav, vio_bias=0.05)) for k in range(1, 3) for s in GOOD + POOR]
    if name == "attack":
        for k in range(1, 3):
            for s in GOOD[:3] + POOR:
                for ph in ("hold", "survey"):
                    for sec in (10, 30, 60):
                        hold, a = (30.0 + sec + 60.0, attack(s, k, ph, sec)) if ph == "hold" else (20.0, attack(s, k, ph, sec))
                        T.append((f"{s}_{k}_{ph}_{sec}", dict(site=s, seed=k, attack=a, hold_s=hold, survey=ph == "survey")))
    if name in ("attack_lost", "attack_lost_r8", "attack_lost_r9", "attack_lost_v15"):                                                   # added after the attack set: the filter is not healthy (vertical start) and
        for k in range(1, 3):                                                   # the wrong match is there for the first 60 s of motion, README round 7's open hole
            for s in GOOD + POOR:
                T.append((f"{s}_{k}", dict(site=s, seed=k, start="vertical", hold_s=30.0, attack=dict(attack(s, k, "survey", 60), after_s=0.0))))
    if name in ("s1_moving", "s1_moving_control"):                              # S1's moving flight (owner, 2026-12-23) and the same flights without our fixes
        nav = "full" if name == "s1_moving" else "vio_only"
        T = [(f"{s}_{k}", dict(site=s, seed=k, nav=nav, vio_bias=0.05)) for k in range(1, 6) for s in GOOD]
    if name in ("s1_confirm", "s1_confirm_control"):                            # S1's moving flight again, with the confirming loop before the hover (owner, 2026-12-23)
        nav = "full" if name == "s1_confirm" else "vio_only"
        T = [(f"{s}_{k}", dict(site=s, seed=k, nav=nav, vio_bias=0.05, confirm=True)) for k in range(1, 6) for s in GOOD]
    if name == "vertical_confirm":                                              # a vertical start always reaches the hover unconfirmed
        T = [(f"{s}_{k}", dict(site=s, seed=k, start="vertical", hold_s=60.0, survey=False, confirm=True)) for k in (1, 2) for s in GOOD + POOR]
    if name in ("attack_confirm", "attack_confirm_v15"):                                                # the loop must not open a door: a wrong match for its first 60 s, while nothing is confirmed
        T = [(f"{s}_{k}", dict(site=s, seed=k, start="vertical", hold_s=60.0, confirm=True, attack=dict(attack(s, k, "confirm", 60), after_s=0.0))) for k in (1, 2) for s in GOOD + POOR]
    if name == "pilot_confirm":                                                 # development seeds
        v = dict(start="vertical", hold_s=20.0, survey=False, confirm=True)
        T = [("amboy_901", dict(site="amboy", seed=901, **v)), ("central_valley_903", dict(site="central_valley", seed=903, **v)),
             ("amboy_901_attack", dict(site="amboy", seed=901, attack=dict(attack("amboy", 901, "confirm", 60), after_s=0.0), **v)),
             ("garden_city_905", dict(site="garden_city", seed=905, vio_bias=0.05, **v))]
    if name in ("creep", "creep_v14"):                                          # a wrong match that starts on the truth and creeps away (exam kinds since 2026-12-23)
        def creep(s, ph, sec, rate, after):
            return dict(attack(s, 1, ph, sec), offset=0.0, rate=rate, after_s=after)
        for s in GOOD:
            T.append((f"{s}_hold_36m_120s", dict(site=s, seed=1, hold_s=210.0, survey=False, attack=creep(s, "hold", 120, 0.3, 30.0))))
            T.append((f"{s}_survey_36m_120s", dict(site=s, seed=1, hold_s=20.0, attack=creep(s, "survey", 120, 0.3, 30.0))))
            T.append((f"{s}_survey_30m_30s", dict(site=s, seed=1, hold_s=20.0, attack=creep(s, "survey", 30, 1.0, 30.0))))
            # known limit: it starts with the confirming loop, before anything is trusted
            T.append((f"{s}_confirm_36m_120s", dict(site=s, seed=1, start="vertical", hold_s=60.0, survey=False, confirm=True, attack=creep(s, "confirm", 120, 0.3, 0.0))))
    if name in ("lock_bias20", "lock_bias20_off"):                              # ground lock against a VIO error four times S1's
        T = [(f"{s}_{k}", dict(site=s, seed=k, vio_bias=0.2, confirm=True, lock=name == "lock_bias20")) for k in (1, 2) for s in GOOD + POOR]
    if name == "lock_s1":                                                       # the flights of s1_confirm with the lock
        T = [(f"{s}_{k}", dict(site=s, seed=k, vio_bias=0.05, confirm=True, lock=True)) for k in range(1, 6) for s in GOOD]
    if name == "lock_creep":                                                    # the hold flights of creep with the lock
        T = [(n, dict(a, lock=True)) for n, a in tasks("creep") if "_hold_" in n]
    if name in ("drift_bias20", "drift_fresh"):                                 # ground lock and corrected velocity for PX4 (results/vio_drift): marks A2 and A3
        T = [(f"{s}_{k}", dict(site=s, seed=k, vio_bias=0.2, confirm=True, lock=True)) for k in ((1, 2) if name == "drift_bias20" else (3, 4)) for s in GOOD + POOR]
    if name == "drift_creep":                                                   # A4
        T = tasks("lock_creep")
    if name == "drift_s1":                                                      # A5
        T = tasks("lock_s1")
    if name == "vertical_r9":                                                   # does the stricter rule delay a normal start?
        T = [(f"{s}_1", dict(site=s, seed=1, start="vertical", hold_s=60.0)) for s in GOOD + POOR]
    if name == "live14_s1":                                                     # round 14 live (results/live14/PASS_MARKS.md)
        T = [(n, dict(a, r14=True)) for n, a in tasks("drift_s1") if a["seed"] <= 2]
    if name == "live14_creep":
        T = [(n, dict(a, r14=True)) for n, a in tasks("drift_creep")]
    if name in ("live14_poor", "live14_poor_r12", "live14_poor_s3"):
        T = [(f"{s}_1", dict(site=s, seed=1, start="vertical", hold_s=60.0, vio_bias=0.05, confirm=True, lock=True, r14=name != "live14_poor_r12")) for s in ("central_valley", "badlands", "chandler", "kelso_dunes")]
    if name == "live14_attack":
        T = [(n, dict(a, r14=True)) for n, a in tasks("attack_confirm_v15") if a["seed"] == 1]
    if name == "live17_s1":                                                     # round 17 live (results/live17/PASS_MARKS.md)
        T = [(n, dict(a, r17=True)) for n, a in tasks("drift_s1") if a["seed"] <= 2]
    if name in ("live17_fooled", "live17_fooled_r12"):                          # vertical start, no confirming loop: nothing is trusted when the match starts to creep
        T = [(f"{s}_1", dict(site=s, seed=1, start="vertical", hold_s=30.0, vio_bias=0.05, lock=True, r17=name == "live17_fooled", attack=dict(attack(s, 1, "survey", 120), offset=0.0, rate=0.3, after_s=0.0))) for s in GOOD + POOR + ["badlands", "chandler", "kelso_dunes"]]
    if name.startswith("live19_"):                                              # round 17 that can be told of a loss (results/near/ROUND18_MARKS.md, E7): the 24 flights of live17 again
        return tasks("live17_" + name[7:])
    if name == "live18_s1":                                                     # the start as evidence, live (results/live18/PASS_MARKS.md)
        T = [(n, dict(a, r18=True)) for n, a in tasks("drift_s1") if a["seed"] <= 2]
    if name in ("live18_stuck", "live18_stuck_r17"):                            # a wrong match that rides along over as much ground as the exam's longest at 10 m/s: 900 and 1,200 m
        for tag, off, after, sec in (("30m_225s", 30.0, 0.0, 225.0), ("20m_300s", 20.0, 60.0, 300.0)):
            T += [(f"{s}_{tag}", dict(site=s, seed=1, start="vertical", hold_s=30.0, vio_bias=0.05, lock=True, **{"r18" if name == "live18_stuck" else "r17": True}, attack=dict(attack(s, 1, "survey", sec), offset=off, after_s=after))) for s in GOOD + POOR + ["badlands", "chandler", "kelso_dunes"]]
    T = [(n, dict({"lock": False, "confirm": False}, **a)) for n, a in T]                         # sets that do not name the lock were flown without it (default on since 2026-12-23): new sets must name it. The same for the confirming loop (default on since 2026-12-26)
    split = json.loads(eg.LOCK.read_text())["sites"]
    assert T and all(split[a["site"]]["split"] == "dev" for _, a in T), "dev sites only"
    return T


def work(name, a, slot, slots, speed):
    try:
        r = flight.Flight(**a, instance=slot, speed=speed).fly()
        flight.summarise(*r); flight.save(OUT / name, *r)
    finally:
        slots.put(slot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--minutes", type=float, default=1e9)
    ap.add_argument("--speed", type=float, default=4.0)
    a = ap.parse_args()
    slots, t0, live = mp.Queue(), time.time(), []
    for i in range(a.workers):
        slots.put(i)
    for name, kw in tasks(a.set):
        path = OUT / a.set / f"{name}.json"
        if path.exists():
            continue
        slot = slots.get()
        if time.time() - t0 > 60 * a.minutes:
            break
        time.sleep(1.0)
        p = mp.Process(target=work, args=(f"{a.set}/{name}", kw, slot, slots, a.speed)); p.start(); live.append(p)
    for p in live:
        p.join()
    print(f"{a.set}: {len(list((OUT / a.set).glob('*.json')))} of {len(tasks(a.set))} flights done, {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
