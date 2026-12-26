"""What the software decided, second by second: planned leg, commanded turn, which system was trusted, why a map position was used or refused. One JSON line per entry. The truth is not in it; whether a decision was right is worked out afterwards."""
import json

LIMIT_M, FRESH_S = 15.0, 5.0


class DecisionLog:
    def __init__(self):
        self.rows, self.state, self.last_used = [], None, None

    def add(self, t, what, **more):
        self.rows.append(dict(t=round(float(t), 2), what=what, **more))

    def leg(self, t, number, leg, turn_deg=None):
        self.add(t, "leg", number=number, kind=leg.kind, heading_deg=round(leg.heading, 1), length_m=round(leg.length, 1), **({} if turn_deg is None else dict(turn_deg=round(turn_deg, 1), way="left" if turn_deg > 0 else "right")))

    def frame(self, t, out, reason=None, lost=False):
        """out: the navigator's answer. An entry only when something changes: trusted or not, on what, and why not."""
        if out["used"]:
            self.last_used = t
        fresh = self.last_used is not None and t - self.last_used <= FRESH_S; ok = out["pl"] < LIMIT_M
        now = dict(trusted=bool(ok), on=("map and motion" if fresh else "motion alone" if not lost else "last speed") if ok else "nothing", match="used" if out["used"] else "refused: " + (reason or "no answer"))
        if now != self.state:
            self.add(t, "trust", est=[round(float(out["est_x"]), 1), round(float(out["est_y"]), 1)], level_m=round(min(float(out["pl"]), 9999.0), 1), **now); self.state = now

    def save(self, path):
        with open(path, "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in self.rows)
