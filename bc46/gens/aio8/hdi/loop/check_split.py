"""BC46 gate split_parity (study/SPLIT.md): the FC and ESC boards, joined through J4, make exactly the
all-in-one's circuit.

    python3 bc46/loop/check_split.py [--json out.json]

Builds the aio, fc and esc netlists from gen/bc46.py (BC46_PART, one process each), joins the two boards' nets
through J4's pins (same pin number = same wire) and checks every all-in-one net:
  - no lost pin: every (ref, pin, net) of the all-in-one exists on the board(s) carrying that ref;
  - no open: all members of an all-in-one net land in one joined net;
  - no short: no joined net holds members of two all-in-one nets.
Allowed differences, and only these: V5 and the buck's own nets are two copies (the ESC board has its own
LMR33630, the 8-pin carries no 5 V); the INA186 VS pin and its bypass cap move from 3V3 to 3V3_ESC; J4 is new.
Exit 0 = PASS.
"""
import json
import os
import subprocess
import sys
from collections import defaultdict

GEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen")
TWO_COPIES = {"V5", "BUCK_SW", "BUCK_FB", "BUCK_VCC", "BUCK_BOOT"}
MOVED = {("U1", "3"): ("3V3", "3V3_ESC"), ("C1", "1"): ("3V3", "3V3_ESC")}
DUMP = ("import json, bc46\n"
        "out = []\n"
        "for p in bc46.PARTS:\n"
        "    for k, v in p['nets'].items():\n"
        "        if k == 'by_name':\n"
        "            out += [[p['ref'], kk, vv] for kk, vv in v.items() if vv]\n"
        "        elif v:\n"
        "            out.append([p['ref'], k, v])\n"
        "print(json.dumps(out))\n")


def pins(part):
    env = dict(os.environ, BC46_PART=part)
    r = subprocess.run([sys.executable, "-c", DUMP], cwd=GEN, env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("bc46.py failed for %s:\n%s" % (part, r.stderr[-2000:]))
    return [tuple(x) for x in json.loads(r.stdout.strip().splitlines()[-1])]


def main():
    aio, fc, esc = pins("aio"), pins("fc"), pins("esc")
    fails = []
    # union-find over (board, net)
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    j4 = {b: {pin: net for ref, pin, net in rows if ref == "J4"} for b, rows in (("fc", fc), ("esc", esc))}
    if j4["fc"] != j4["esc"]:
        fails.append("J4 pin map differs: fc %s, esc %s" % (j4["fc"], j4["esc"]))
    for pin in set(j4["fc"]) & set(j4["esc"]):
        union(("fc", j4["fc"][pin]), ("esc", j4["esc"][pin]))
    on = defaultdict(dict)                       # (ref, pin) -> {board: net}
    for b, rows in (("fc", fc), ("esc", esc)):
        for ref, pin, net in rows:
            on[(ref, pin)][b] = net
            find((b, net))
    aio_net = {(ref, pin): net for ref, pin, net in aio}
    members = defaultdict(list)
    for (ref, pin), net in aio_net.items():
        members[net].append((ref, pin))
    refs_split = {ref for ref, _ in on}
    # lost pins and renamed pins
    for (ref, pin), net in aio_net.items():
        if ref not in refs_split:
            fails.append("lost part %s (pin %s on %s)" % (ref, pin, net))
            continue
        for b, n in on.get((ref, pin), {"-": None}).items():
            want = MOVED.get((ref, pin), (net, net))[1] if b == "esc" else net
            if n != want:
                fails.append("%s.%s on %s board is %s, all-in-one %s" % (ref, pin, b, n, net))
    # opens: members of one all-in-one net in more than one joined net
    for net, mem in sorted(members.items()):
        comps = defaultdict(set)
        for ref, pin in mem:
            if (ref, pin) in MOVED:
                continue
            for b, n in on.get((ref, pin), {}).items():
                comps[find((b, n))].add((ref, pin))
        if len(comps) > 1 and net not in TWO_COPIES:
            fails.append("open: %s splits into %d joined nets %s" % (net, len(comps),
                         [sorted(c)[:4] for c in comps.values()]))
    # shorts: a joined net holding two all-in-one nets
    held = defaultdict(set)
    for (ref, pin), d in on.items():
        if ref == "J4" or (ref, pin) not in aio_net:
            continue
        for b, n in d.items():
            a = aio_net[(ref, pin)]
            if (ref, pin) in MOVED and b == "esc":
                a = MOVED[(ref, pin)][1]
            held[find((b, n))].add(a)
    for comp, nets in held.items():
        if len(nets) > 1:
            fails.append("short: joined net %s holds %s" % (comp, sorted(nets)))
    new = sorted({ref for ref, _ in on} - {ref for ref, _ in aio_net})
    report = {"status": "PASS" if not fails else "FAIL", "aio_pins": len(aio_net), "fc_pins": len(fc),
              "esc_pins": len(esc), "new_parts": new, "j4": j4["fc"], "fails": fails}
    if "--json" in sys.argv:
        json.dump(report, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    print("split_parity %s: %d all-in-one pins, fc %d, esc %d, new parts %s" % (
        report["status"], len(aio_net), len(fc), len(esc), new))
    for f in fails[:40]:
        print("  ", f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
