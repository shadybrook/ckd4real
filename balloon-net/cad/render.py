"""Render the printed parts to pictures (setup: python3 -m venv cad/.venv && cad/.venv/bin/pip install -r cad/requirements.txt):
    cad/.venv/bin/python cad/render.py cad/stl cad/doser_render.png
    cad/.venv/bin/python cad/render.py cad/stl cad/valve_render.png valve
"""
import sys, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from stl import mesh
d = sys.argv[1]
LS = matplotlib.colors.LightSource(225, 35)
def load(n): return mesh.Mesh.from_file(f"{d}/{n}.stl").vectors.copy()
MODE = sys.argv[3] if len(sys.argv) > 3 else "doser"
def draw(ax, items, elev, azim):
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for v, col in items:
        lo = np.minimum(lo, v.reshape(-1, 3).min(0)); hi = np.maximum(hi, v.reshape(-1, 3).max(0))
        ax.add_collection3d(Poly3DCollection(v, facecolors=col, edgecolors=col, linewidths=0, shade=True, lightsource=LS))
    ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
    ax.set_box_aspect(hi - lo, zoom=1.0); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
def valve():
    B, R, C, K, S = (load(n) for n in ("valve_base", "valve_rotor", "valve_cage", "valve_clamp_ring", "valve_neck_spigot"))
    R[:, :, 2] += 10; C[:, :, 2] += 26
    fig = plt.figure(figsize=(13, 7), dpi=120)
    gs = fig.add_gridspec(2, 3, width_ratios=[1.2, 1, 1])
    ax = fig.add_subplot(gs[:, 0], projection="3d")
    K2 = K.copy(); K2[:, :, 2] -= 8
    draw(ax, [(C, "#a78bfa"), (R, "#f59e0b"), (B, "#60a5fa"), (K2, "#9ca3af")], 22, -60)
    ax.set_title("Film mount, exploded: cage + N20, rotor, base, clamp ring", fontsize=11)
    ax = fig.add_subplot(gs[0, 1], projection="3d"); draw(ax, [(load("valve_base"), "#60a5fa")], 65, -60)
    ax.set_title("Base: 3 ports, seal land, eyelets", fontsize=11)
    ax = fig.add_subplot(gs[0, 2], projection="3d"); draw(ax, [(load("valve_rotor"), "#f59e0b")], 65, -60)
    ax.set_title("Rotor: turns 60 deg to open/close, magnet", fontsize=11)
    ax = fig.add_subplot(gs[1, 1], projection="3d"); draw(ax, [(load("valve_cage"), "#a78bfa")], -30, -60)
    ax.set_title("Cage from below: hall pocket, posts", fontsize=11)
    ax = fig.add_subplot(gs[1, 2], projection="3d"); draw(ax, [(S, "#34d399")], 18, -60)
    ax.set_title("Neck spigot (latex balloons): barbs", fontsize=11)
    plt.tight_layout(); plt.savefig(sys.argv[2], bbox_inches="tight"); sys.exit()
if MODE == "valve":
    valve()
H, R, P, L = load("hopper_body"), load("rotor"), load("bottom_plate"), load("lid")
z0 = H[:, :, 2].min()
R[:, :, 2] += z0 - R[:, :, 2].max() - 14
P[:, :, 2] += R[:, :, 2].min() - P[:, :, 2].max() - 14
L[:, :, 2] += H[:, :, 2].max() - L[:, :, 2].min() + 14
fig = plt.figure(figsize=(13, 7.5), dpi=120)
gs = fig.add_gridspec(2, 3, width_ratios=[1.2, 1, 1])
ax = fig.add_subplot(gs[:, 0], projection="3d"); draw(ax, [(H, "#60a5fa"), (R, "#f59e0b"), (P, "#a78bfa"), (L, "#9ca3af")], 15, -60)
ax.set_title("Exploded: hopper, rotor, motor plate (lid not shown)", fontsize=11)
ax = fig.add_subplot(gs[0, 1], projection="3d"); draw(ax, [(load("rotor"), "#f59e0b")], 60, -60)
ax.set_title("Rotor: 4 pockets x 0.62 g, 4 magnets underneath", fontsize=11)
ax = fig.add_subplot(gs[0, 2], projection="3d"); draw(ax, [(load("bottom_plate"), "#a78bfa")], 55, -60)
ax.set_title("Motor plate: N20 pocket + spout", fontsize=11)
Hh = load("hopper_body"); Hh = Hh[Hh[:, :, 1].max(axis=1) <= 0.3]
ax = fig.add_subplot(gs[1, 1:], projection="3d"); draw(ax, [(Hh, "#60a5fa")], 8, -90)
ax.set_title("Hopper cut in half: funnel steeper than sand's slide angle, offset outlet", fontsize=11)
plt.tight_layout(); plt.savefig(sys.argv[2], bbox_inches="tight")
