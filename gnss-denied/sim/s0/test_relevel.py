"""Checks for relevel.py on analytic terrain. Run: python test_relevel.py"""
import numpy as np

from relevel import relevel
from world import Layer

N, RES = 1001, 1.0
Y, X = np.mgrid[0:N, 0:N].astype(np.float32)


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def simulate(h, true, prior, axis, half=40.0):
    """A perfect matcher: returns its fix for a camera at `true` when the image is flattened from `prior`."""
    dem = Layer(h, RES)

    def hit(c, d):
        g = float(dem.sample(np.array([c[0]]), np.array([c[1]]))[0])
        for _ in range(200):
            q = c + d * (c[2] - g) / -d[2]
            g = 0.5 * g + 0.5 * float(dem.sample(np.array([q[0]]), np.array([q[1]]))[0])
        return q[:2]
    centre, k, s = hit(prior, axis), np.linspace(-1, 1, 11)[1::2] * half, []
    for a in k:
        for b in k:
            x = centre + (a, b)                                       # patch point, flattened from the prior
            ray = np.array([*(x - prior[:2]), float(dem.sample(x[:1], x[1:])[0]) - prior[2]])
            s.append(hit(true, ray) - x)                              # where that ray really lands
    return prior[:2] + np.mean(s, 0), centre, dem


def main():
    axis = np.array([0.35, -0.2, -1.0])
    true, prior = np.array([500.0, 500.0, 420.0]), np.array([525.0, 482.0, 420.0])
    err = lambda p: float(np.hypot(p[0] - 500, p[1] - 500))
    for name, h in (("flat ground", np.full((N, N), 100, np.float32)), ("a 40% slope", 100 + 0.4 * (X - 500)),
                    ("rolling hills", 100 + 40 * np.sin(X / 90) * np.cos(Y / 70))):
        fix, centre, dem = simulate(h.astype(np.float32), true, prior, axis)
        new = relevel(fix, prior, centre, 40.0, dem)
        if name == "flat ground":
            check(err(fix) < 0.01 and err(new) < 0.01, "flat ground: already right, stays right")
        else:
            check(err(fix) > 1.5 and err(new) < 0.25 * err(fix), f"{name}: prior 31 m off, error {err(fix):.1f} -> {err(new):.2f} m")
    fix, centre, dem = simulate((100 + 0.4 * (X - 500)).astype(np.float32), true, true, axis)
    check(err(relevel(fix, true, centre, 40.0, dem)) < 0.05, "prior already right: nothing changes")
    print("RELEVEL CHECKS PASSED")


if __name__ == "__main__":
    main()
