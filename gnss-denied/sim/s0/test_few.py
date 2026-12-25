"""few.py: never lower, silent at the start, refuses a dense run out of barren ground, lets rich ground pass. python test_few.py"""
import nav_system_few1 as nav
from few import watch

G = nav.GATES
f = lambda t, ok: dict(t=t, v2_reason="" if ok else "blank", v2_raw_std=20.0, v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
run = lambda hits: [o["pl"] for o in watch([f(i / 2, h) for i, h in enumerate(hits)], [dict(pl=8.0)] * len(hits), G)]
assert run([True] * 600) == [8.0] * 600                                          # rich ground: nothing changes
p = run([False] * 400 + [True] * 240)                                            # barren for 200 s, then two dense minutes
first = next(i for i in range(400, 640) if p[i] == 8.0); assert p[160:first] == [15.0] * (first - 160) and 60 + 20 <= (first - 400) / 2 <= 60 + 30, first
assert run([False] * 150)[:150] == [8.0] * 150                                   # the first 80 s: nothing older to judge
assert [o["pl"] for o in watch([f(i / 2, False) for i in range(400)], [dict(pl=30.0)] * 400, G)] == [30.0] * 400   # never lower than it was
print("ok: trusted again", (first - 400) / 2, "s after a barren stretch")
