"""Sand ballast hopper + rotary-pocket doser, 3D-printable (PETG or ASA, not PLA:
PLA goes brittle in the -50 C float air).

    pip install manifold3d numpy          # CAD kernel, no OpenSCAD needed
    python3 cad/doser.py                  # -> cad/stl/*.stl, cad/preview.html, prints dose and mass

How it works (positive displacement, fails closed):

    hopper (sand)                 sand sits on the rotor; motor off = nothing flows
        |  offset outlet
    [ rotor, 4 pockets ]  <- N20 gear-motor (D-shaft) turns it; each pocket fills
        |  outlet 180 deg away       under the hopper and empties over the outlet
    spout -> sand falls          one magnet per pocket passes a hall sensor, so the board
                                 counts every pocket it emptied (sim/sand_estimate.py turns
                                 counts + altitude into grams left, with no load cell)

Prints: hopper body (with top stator and rotor chamber), rotor, bottom plate (outlet,
motor clip, hall-sensor pocket), lid. Three M2 x 10 screws close the chamber.
All dimensions in mm. Change the parameters below and rerun.
"""
from __future__ import annotations

import math
import os
import struct

import numpy as np
from manifold3d import Manifold

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stl")

# ---------------------------------------------------------------- parameters
SAND_G = 250.0          # ballast to carry
SAND_RHO = 1.55         # g/cm^3, dry sieved sand (0.3-0.6 mm) bulk density
FILL_MARGIN = 1.20      # hopper volume / sand volume
WALL = 0.8              # printed wall: two 0.4 mm perimeters
R_HOP = 32.0            # hopper inner radius
CONE_ANGLE = 55.0       # steepest-side wall angle from horizontal (> 34 deg repose + margin)
ROTOR_R = 22.0          # rotor radius
ROTOR_H = 8.0           # rotor thickness = pocket depth
POCKETS = 4
POCKET_D = 8.0
POCKET_R = 14.0         # pocket circle radius (hopper outlet sits over one pocket)
CLEAR = 0.25            # rotor-to-chamber clearance (radial and axial)
SHAFT_D, SHAFT_FLAT = 3.0, 2.5   # N20 D-shaft
N20_W, N20_H, N20_L = 12.0, 10.0, 24.0  # N20 gearbox + motor body
MAGNET_D, MAGNET_H, MAGNET_R = 3.0, 1.5, 19.0
MAGNETS = POCKETS      # one magnet per pocket: the hall counts every dose, not every turn
SCREW_D, SCREW_R = 2.2, ROTOR_R + 4.0   # M2 clearance on a bolt circle
FLOOR = 1.6             # stator plate thickness
SEG = 96


def cyl(h, r, r2=None, seg=SEG):
    return Manifold.cylinder(h, r, r if r2 is None else r2, seg)


def at(m, x=0.0, y=0.0, z=0.0):
    return m.translate((x, y, z))


# ---------------------------------------------------------------- geometry
def hopper_body():
    """Hopper + top stator (with the inlet over one pocket) + rotor chamber walls."""
    v_need = SAND_G / SAND_RHO * 1000 * FILL_MARGIN          # mm^3
    outlet_r = POCKET_D / 2 - 0.5
    # funnel: hull of the hopper circle and the small offset outlet circle
    drop = (R_HOP + POCKET_R) * math.tan(math.radians(CONE_ANGLE))   # steepest side sets the height
    zc = ROTOR_H + CLEAR + FLOOR                              # funnel starts on top of the stator
    funnel_in = Manifold.batch_hull([at(cyl(0.01, outlet_r), POCKET_R, 0, zc),
                                     at(cyl(0.01, R_HOP), 0, 0, zc + drop)])
    v_cone = funnel_in.volume()
    h_cyl = max(10.0, (v_need - v_cone) / (math.pi * R_HOP ** 2))
    top = zc + drop + h_cyl
    inner = funnel_in + at(cyl(h_cyl + 1, R_HOP), 0, 0, zc + drop - 0.01)
    outer = Manifold.batch_hull([at(cyl(0.01, outlet_r + WALL + 3), POCKET_R, 0, zc - FLOOR),
                                 at(cyl(0.01, R_HOP + WALL), 0, 0, zc + drop)])
    outer = outer + at(cyl(h_cyl, R_HOP + WALL), 0, 0, zc + drop - 0.01)
    # rotor chamber ring + flange for the screws
    chamber_r = ROTOR_R + CLEAR
    ring = cyl(zc, chamber_r + 1.6) - at(cyl(ROTOR_H + CLEAR + 0.01, chamber_r), 0, 0, -0.01)
    for k in range(3):   # screw bosses instead of a solid flange
        a = 2 * math.pi * k / 3 + math.pi / 2
        ring = ring + at(cyl(ROTOR_H + CLEAR, 3.2, seg=32), SCREW_R * math.cos(a), SCREW_R * math.sin(a), 0)
    inlet = at(cyl(FLOOR + 0.2, outlet_r), POCKET_R, 0, ROTOR_H + CLEAR - 0.1)
    body = (outer + ring) - inner - inlet
    # cut the screw holes and two hanging ears near the top
    for k in range(3):
        a = 2 * math.pi * k / 3 + math.pi / 2
        body -= at(cyl(zc + 0.2, SCREW_D / 2, seg=24), SCREW_R * math.cos(a), SCREW_R * math.sin(a), -0.1)
    for sgn in (-1, 1):
        ear = at(Manifold.cube((8, 4, 10), True), 0, sgn * (R_HOP + WALL + 2), top - 5)
        hole = at(Manifold.cylinder(10, 1.5, 1.5, 24).rotate((90, 0, 0)), 0, sgn * (R_HOP + WALL + 2) + 5, top - 5)
        body = body + ear - hole
    return body, top, v_need, funnel_in.volume() + math.pi * R_HOP ** 2 * h_cyl


def rotor():
    r = cyl(ROTOR_H, ROTOR_R)
    for k in range(POCKETS):
        a = 2 * math.pi * k / POCKETS
        r -= at(cyl(ROTOR_H + 0.2, POCKET_D / 2), POCKET_R * math.cos(a), POCKET_R * math.sin(a), -0.1)
    d = cyl(ROTOR_H + 0.2, SHAFT_D / 2 + 0.1, seg=32) ^ at(Manifold.cube((SHAFT_D + 1, SHAFT_FLAT + 0.1, ROTOR_H + 0.2), True), SHAFT_D / 2 - SHAFT_FLAT / 2 - 0.05, 0, ROTOR_H / 2)
    r -= at(d, 0, 0, -0.1)
    for k in range(MAGNETS):            # magnets between pockets, underside, same polarity up
        a = math.pi / POCKETS + 2 * math.pi * k / MAGNETS
        r -= at(cyl(MAGNET_H + 0.1, MAGNET_D / 2 + 0.1, seg=24), MAGNET_R * math.cos(a), MAGNET_R * math.sin(a), -0.1)
    return r


def bottom_plate():
    """Closes the chamber: outlet 180 deg from the inlet, N20 clip and shaft hole,
    hall-sensor pocket under the magnet track."""
    p = cyl(FLOOR, ROTOR_R + CLEAR + 1.6)
    for k in range(3):
        a2 = 2 * math.pi * k / 3 + math.pi / 2
        p = p + at(cyl(FLOOR, 3.2, seg=32), SCREW_R * math.cos(a2), SCREW_R * math.sin(a2), 0)
    out_r = POCKET_D / 2 + 0.5
    p -= at(cyl(FLOOR + 0.2, out_r), -POCKET_R, 0, -0.1)
    spout = at(cyl(8, out_r + WALL), -POCKET_R, 0, -8) - at(cyl(8.2, out_r), -POCKET_R, 0, -8.1)
    p = p + spout
    p -= at(cyl(FLOOR + 0.2, SHAFT_D / 2 + 0.5, seg=32), 0, 0, -0.1)
    clip_o = at(Manifold.cube((N20_W + 2 * WALL, N20_H + 2 * WALL, 12), True), 0, 0, -6)
    clip_i = at(Manifold.cube((N20_W + 0.3, N20_H + 0.3, 12.2), True), 0, 0, -6.05)
    p = p + (clip_o - clip_i)
    # hall sensor (SOT-23 on a 10 x 6 mm breakout) sits in a shallow pocket under the magnet path
    a = math.pi / POCKETS
    # pocket from below, 1.0 mm deep, leaving 1.0 mm of floor between sensor and magnet
    p = p - at(Manifold.cube((10.4, 6.4, 1.0), True), MAGNET_R * math.cos(a), MAGNET_R * math.sin(a), 0.49)
    for k in range(3):
        a2 = 2 * math.pi * k / 3 + math.pi / 2
        p -= at(cyl(FLOOR + 0.2, SCREW_D / 2, seg=24), SCREW_R * math.cos(a2), SCREW_R * math.sin(a2), -0.1)
    return p


def lid():
    l = cyl(1.2, R_HOP + WALL) + at(cyl(4, R_HOP - 0.2) - at(cyl(4.2, R_HOP - 0.2 - WALL), 0, 0, -0.1), 0, 0, -4)
    return l - at(cyl(2, 1.5, seg=24), 0, 0, -0.5)   # vent so pressure equalises on ascent


# ---------------------------------------------------------------- output
def write_stl(m, name):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    t = np.asarray(mesh.tri_verts)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".stl")
    with open(path, "wb") as fh:
        fh.write(b"balloon-net doser " + name.encode()[:60].ljust(62))
        fh.write(struct.pack("<I", len(t)))
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        n = np.cross(b - a, c - a)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("a", "<f4", 3), ("b", "<f4", 3), ("c", "<f4", 3), ("x", "<u2")])
        rec["n"], rec["a"], rec["b"], rec["c"] = n, a, b, c
        fh.write(rec.tobytes())
    return path, v, t


def preview(parts, path, title="Sand ballast doser", caption="Sand ballast hopper + rotary doser (exploded). Drag to rotate.", zoff=60):
    """Self-contained exploded-view HTML (canvas, flat shading, drag to rotate)."""
    data = []
    for name, (v, t, col) in parts.items():
        data.append({"n": name, "c": col, "v": np.round(v, 2).ravel().tolist(), "t": t.ravel().tolist()})
    import json
    html = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>__TITLE__</title>
<style>body{margin:0;background:#0b1220;color:#e2e8f0;font:14px system-ui}#c{display:block;margin:auto;cursor:grab}
#l{position:absolute;left:12px;top:10px}</style></head><body><div id="l">__CAPTION__<br>
<span id="k"></span></div><canvas id="c" width="900" height="760"></canvas><script>
const P=__DATA__;const cv=document.getElementById('c'),g=cv.getContext('2d');let ay=0.6,ax=-0.45,drag=null,auto=true;
document.getElementById('k').innerHTML=P.map(p=>`<span style="color:${p.c}">&#9632; ${p.n}</span>`).join(' &nbsp; ');
cv.onmousedown=e=>{drag=[e.clientX,e.clientY];auto=false};onmouseup=()=>drag=null;
onmousemove=e=>{if(!drag)return;ay+=(e.clientX-drag[0])*0.01;ax+=(e.clientY-drag[1])*0.01;drag=[e.clientX,e.clientY]};
function hex(c,f){const n=parseInt(c.slice(1),16);return`rgb(${(n>>16&255)*f|0},${(n>>8&255)*f|0},${(n&255)*f|0})`}
function frame(){if(auto)ay+=0.004;g.fillStyle='#0b1220';g.fillRect(0,0,cv.width,cv.height);
const ca=Math.cos(ay),sa=Math.sin(ay),cx=Math.cos(ax),sx=Math.sin(ax),tris=[];
for(const p of P){const v=p.v,t=p.t,q=[];for(let i=0;i<v.length;i+=3){let x=v[i],y=v[i+1],z=v[i+2]-ZOFF;
let X=x*ca-y*sa,Y=x*sa+y*ca;let Y2=Y*cx-z*sx,Z2=Y*sx+z*cx;q.push([X,Y2,Z2])}
for(let i=0;i<t.length;i+=3){const a=q[t[i]],b=q[t[i+1]],c=q[t[i+2]];
const ux=b[0]-a[0],uy=b[1]-a[1],uz=b[2]-a[2],vx=c[0]-a[0],vy=c[1]-a[1],vz=c[2]-a[2];
const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx,nl=Math.hypot(nx,ny,nz)||1;
const lit=0.35+0.65*Math.abs((nx*0.3-ny*0.8+nz*0.5)/nl);tris.push([(a[1]+b[1]+c[1])/3,a,b,c,hex(p.c,lit)])}}
tris.sort((m,n)=>m[0]-n[0]);const s=3.6,ox=cv.width/2,oy=cv.height/2;
for(const [d,a,b,c,col] of tris){g.beginPath();g.moveTo(ox+a[0]*s,oy-a[2]*s);g.lineTo(ox+b[0]*s,oy-b[2]*s);
g.lineTo(ox+c[0]*s,oy-c[2]*s);g.closePath();g.fillStyle=col;g.strokeStyle=col;g.fill();g.stroke()}requestAnimationFrame(frame)}frame();
</script></body></html>"""
    open(path, "w").write(html.replace("__DATA__", json.dumps(data)).replace("__TITLE__", title).replace("__CAPTION__", caption).replace("ZOFF", str(zoff)))


if __name__ == "__main__":
    body, top, v_need, v_have = hopper_body()
    parts = {"hopper_body": (body, "#38bdf8", 0), "rotor": (rotor(), "#f59e0b", -14),
             "bottom_plate": (bottom_plate(), "#a78bfa", -30), "lid": (lid(), "#94a3b8", top + 14)}
    PETG = 1.27  # g/cm^3, printed at ~100 % for walls this thin
    total = 0.0
    shown = {}
    for name, (m, col, dz) in parts.items():
        path, v, t = write_stl(m, name)
        g = m.volume() / 1000 * PETG * (0.45 if name == "rotor" else 1.0)  # rotor: 3 walls + 20 % infill
        total += g
        vv = v.copy()
        vv[:, 2] += dz
        shown[name] = (vv, t, col)
        print(f"{name:13s} {g:5.1f} g  {len(t):6d} triangles  -> {os.path.relpath(path, HERE)}")
    preview(shown, os.path.join(HERE, "preview.html"))
    pocket_cm3 = math.pi * (POCKET_D / 2) ** 2 * ROTOR_H / 1000
    dose = pocket_cm3 * SAND_RHO
    print(f"printed parts: {total:.0f} g PETG (plus N20 motor ~10 g, {MAGNETS} magnets, hall board, 3 screws)")
    print(f"hopper: needs {v_need / 1000:.0f} cm^3 for {SAND_G:.0f} g sand, has {v_have / 1000:.0f} cm^3; overall height {top + 8:.0f} mm")
    print(f"dose: {dose:.2f} g per pocket (= per hall count), {dose * POCKETS:.2f} g per revolution")
    for rpm in (5, 8, 15):
        print(f"  N20 at {rpm:2d} rpm -> {dose * POCKETS * rpm / 60:.2f} g/s")
