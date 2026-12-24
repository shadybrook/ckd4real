"""Odometry lost (results/lost/PASS_MARKS.md). A frame with odo_lost: the step into it is not valid. bridge() lays the last speed over such steps; estimator.run_filter widens the position, uses nothing and forgets
what rests on the odometry path; watch() runs a test on each stretch with odometry by itself. Without a lost frame each returns what it was given, or what the test gives on the whole flight."""
import numpy as np

SPEED_MPS, STRIP_M, FROM_S, TO_S = 3.0, 400.0, 3.0, 1.0                          # 1 sigma of the assumed speed; path a strip is made of (seq_match.SeqConfig.length_m); the speed is taken 3 to 1 s before the loss


def bridge(frames):
    if not any(f.get("odo_lost") for f in frames):
        return frames
    out, pos, good, v, was = [], np.array([frames[0]["odo_x"], frames[0]["odo_y"]], float), [], np.zeros(2), False
    for i, f in enumerate(frames):
        if i:
            p = frames[i - 1]; dt = f["t"] - p["t"]; d = np.array([f["odo_x"] - p["odo_x"], f["odo_y"] - p["odo_y"]])
            if f.get("odo_lost"):
                if not was:
                    q = [g for g in good if FROM_S >= p["t"] - g[0] >= TO_S] or good[:1]; v = np.sum([g[1] for g in q], axis=0) / sum(g[2] for g in q) if q else np.zeros(2)
                d = v * dt
            else:
                good = [g for g in good if f["t"] - g[0] <= 2 * FROM_S] + [(f["t"], d, dt)]
            was = bool(f.get("odo_lost")); pos = pos + d
        out.append(dict(f, odo_x=float(pos[0]), odo_y=float(pos[1])))
    return out


def watch(test, frames, out, gates):
    if not any(f.get("odo_lost") for f in frames):
        return test(frames, out, gates)
    res, i = list(out), 0
    while i < len(frames):
        j = i
        while j < len(frames) and not frames[j].get("odo_lost"):
            j += 1
        if j > i:
            res[i:j] = test(frames[i:j], out[i:j], gates)
        i = j + 1
    return res
