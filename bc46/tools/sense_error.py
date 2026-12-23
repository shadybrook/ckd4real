"""How wrong does the INA186 read because its inputs tap copper that carries the motor current? 23 Dec 2026. A model, not a gate.
    <KiCad python> tools/kpy.py tools/sense_error.py <board.kicad_pcb> [shunt R1] [amp U1] [grid mm 0.1]
Resistive solve of the real filled copper of VBAT (shunt pad 2 -> amp IN-) and VBAT_IN (battery pad -> shunt pad 1, amp IN+), all layers,
via barrels 18 um. The shunt pad is one potential (solder and a solid terminal). By reciprocity one solve per net gives the error for any
load: inject 1 A at the amp pin, ground the shunt pad, read the voltage at each FET drain. Copper at 20 C, 1 oz outer 35 um, inner 61 um."""
import ctypes, math, os, subprocess, sys, tempfile, time
T0 = time.time()
import numpy as np, pcbnew, shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
F = sys.argv[1]; SH = sys.argv[2] if len(sys.argv) > 2 else "R1"; AMP = sys.argv[3] if len(sys.argv) > 3 else "U1"; G = float(sys.argv[4]) if len(sys.argv) > 4 else 0.1
RHO, RSH = 1.72e-5, 0.25                               # ohm mm; shunt mohm
C = r"""
#include <math.h>
#include <stdlib.h>
/* CG on n cells: link lists a,b,g ; fixed cells (V=0) ; rhs */
int cg(int n,int m,const int*a,const int*b,const double*g,const char*fix,const double*rhs,double*x,int maxit,double tol){
 double*d=calloc(n,8),*r=calloc(n,8),*p=calloc(n,8),*q=calloc(n,8),*z=calloc(n,8);
 for(int i=0;i<m;i++){d[a[i]]+=g[i];d[b[i]]+=g[i];}
 double rz=0,r0=0;for(int i=0;i<n;i++){x[i]=0;if(fix[i]||d[i]==0)continue;r[i]=rhs[i];z[i]=r[i]/d[i];p[i]=z[i];rz+=r[i]*z[i];}r0=rz;int k;
 for(k=0;k<maxit&&rz>tol*tol*r0;k++){for(int i=0;i<n;i++)q[i]=d[i]*p[i];
  for(int i=0;i<m;i++){q[a[i]]-=g[i]*p[b[i]];q[b[i]]-=g[i]*p[a[i]];}
  double pq=0;for(int i=0;i<n;i++){if(fix[i])q[i]=0;pq+=p[i]*q[i];}double al=rz/pq,nz=0;
  for(int i=0;i<n;i++){if(fix[i]||d[i]==0)continue;x[i]+=al*p[i];r[i]-=al*q[i];z[i]=r[i]/d[i];nz+=r[i]*z[i];}
  double be=nz/rz;rz=nz;for(int i=0;i<n;i++)p[i]=fix[i]||d[i]==0?0:z[i]+be*p[i];}
 return k;}
"""
td = tempfile.mkdtemp(); open(td + "/c.c", "w").write(C); subprocess.check_call(["clang", "-O3", "-ffast-math", "-shared", "-o", td + "/c.so", td + "/c.c"]); lib = ctypes.CDLL(td + "/c.so")
b = pcbnew.LoadBoard(F); mm = lambda v: v / 1e6 - 100
CU = [l for l in b.GetEnabledLayers().CuStack()]; Z = []; z = 0
import re
st = re.search(r"\(stackup(.*?)\(copper_finish", open(F).read(), re.S); th = {}
if st:
    for nm, t in re.findall(r'\(layer "([^"]+)"[^()]*(?:\(type "[^"]*"\)\s*)(?:\(color "[^"]*"\)\s*)?\(thickness ([\d.]+)', st.group(1)):
        th[nm] = float(t)
    for nm in th:
        if nm.endswith(".Cu"): Z.append(z)
        if not nm.endswith("Mask"): z += th[nm]
if len(Z) != len(CU): Z = [1.6 * i / (len(CU) - 1) for i in range(len(CU))]; print("no stack-up in the file: even spacing used")


def polys(ps):
    o = []
    for i in range(ps.OutlineCount()):
        c = ps.Outline(i); q = [(mm(c.CPoint(k).x), mm(c.CPoint(k).y)) for k in range(c.PointCount())]
        h = [[(mm(ps.Hole(i, j).CPoint(k).x), mm(ps.Hole(i, j).CPoint(k).y)) for k in range(ps.Hole(i, j).PointCount())] for j in range(ps.HoleCount(i))]
        if len(q) > 2: o.append(Polygon(q, h).buffer(0))
    return o


bb = b.GetBoardEdgesBoundingBox(); W, H = mm(bb.GetRight()), mm(bb.GetBottom())


def grid(g):
    global G, NX, NY, X, Y
    G = g; NX, NY = int(W / G) + 1, int(H / G) + 1; X, Y = np.meshgrid((np.arange(NX) + .5) * G, (np.arange(NY) + .5) * G)


grid(G)


def solve(net, gpad, ipad):
    """1 A into ipad, gpad at 0 V: the voltage (V per A) of every cell, and a sampler for a pad."""
    M = np.zeros((len(CU), NY, NX), bool); via = []
    for i, l in enumerate(CU):
        s = [q for z in b.Zones() if z.GetNetname() == net and not z.GetIsRuleArea() and z.HasFilledPolysForLayer(l) for q in polys(z.GetFilledPolysList(l))]
        for t in b.GetTracks():
            if t.GetNetname() == net and t.IsOnLayer(l):
                p = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(p, l, 0, 5000, pcbnew.ERROR_INSIDE); s += polys(p)
        for f in b.GetFootprints():
            for p0 in f.Pads():
                if p0.GetNetname() == net and p0.IsOnLayer(l):
                    p = pcbnew.SHAPE_POLY_SET(); p0.TransformShapeToPolygon(p, l, 0, 5000, pcbnew.ERROR_INSIDE); s += polys(p)
        if s:
            u = unary_union(s); shapely.prepare(u); M[i] = shapely.contains_xy(u, X, Y)
    N = int(M.sum()); ix = np.full(M.shape, -1); ix[M] = np.arange(N); A, Bn, Gs = [], [], []
    for i in range(len(CU)):
        g = (0.035 if i in (0, len(CU) - 1) else 0.061) / RHO
        for p, q in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
            k = M[i][p] & M[i][q]; A.append(ix[i][p][k]); Bn.append(ix[i][q][k]); Gs.append(np.full(k.sum(), g))
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA" or t.GetNetname() != net: continue
        x, y, r = mm(t.GetPosition().x), mm(t.GetPosition().y), t.GetDrillValue() / 2e6; c = (X - x) ** 2 + (Y - y) ** 2 <= max(r, G * .75) ** 2; last = None
        for i in range(len(CU)):
            k = c & M[i]
            if not k.any(): continue
            if last is not None:
                j = c & M[last] & M[i]
                if j.any(): A.append(ix[last][j]); Bn.append(ix[i][j]); Gs.append(np.full(j.sum(), math.pi * 2 * r * .018 / (RHO * (Z[i] - Z[last])) / j.sum()))
            last = i
    A, Bn, Gs = np.concatenate(A).astype(np.int32), np.concatenate(Bn).astype(np.int32), np.concatenate(Gs)

    def cells(p0):
        l = CU.index(p0.GetPrincipalLayer()); p = pcbnew.SHAPE_POLY_SET(); p0.TransformShapeToPolygon(p, CU[l], 0, 5000, pcbnew.ERROR_INSIDE); u = unary_union(polys(p))
        return ix[l][shapely.contains_xy(u, X, Y) & M[l]]
    fix = np.zeros(N, np.int8); fix[cells(gpad)] = 1; rhs = np.zeros(N); c = cells(ipad); rhs[c] = 1 / len(c); x = np.zeros(N)
    P = lambda a, t: a.ctypes.data_as(ctypes.POINTER(t))
    k = lib.cg(N, len(A), P(A, ctypes.c_int), P(Bn, ctypes.c_int), P(Gs, ctypes.c_double), P(fix, ctypes.c_char), P(rhs, ctypes.c_double), P(x, ctypes.c_double), 20000, ctypes.c_double(1e-6))
    if k >= 20000: print("NOT CONVERGED on %s: the amp pin is cut off on this grid; use a finer one" % net); sys.stdout.flush(); os._exit(1)
    if os.getenv('SE_T'): print(net, N, 'cells', k, 'iterations', round(time.time() - T0, 1), 's', flush=True)
    return x, cells, k


def pad(ref, num=None, net=None):
    return [p for p in b.FindFootprintByReference(ref).Pads() if (num is None or p.GetNumber() == num) and (net is None or p.GetNetname() == net) and p.IsOnCopperLayer()]


s1, s2 = pad(SH, "1")[0], pad(SH, "2")[0]; nin, nout = s1.GetNetname(), s2.GetNetname()
x, cells, k = solve(nout, s2, pad(AMP, net=nout)[0]); Q = {}
for f in b.GetFootprints():
    if f.GetReference().startswith("Q"):
        v = [x[cells(p)].mean() for p in f.Pads() if p.GetNetname() == nout and p.IsOnCopperLayer() and len(cells(p))]
        if v: Q[f.GetReference()] = (np.mean(v) * 1e3, mm(f.GetPosition().x), mm(f.GetPosition().y))
grid(0.05)
x2, cells2, k2 = solve(nin, s1, pad(AMP, net=nin)[0])
src = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == nin and p.IsOnCopperLayer() and f.GetReference() not in (SH, AMP) and p.GetSize().x > 2e6]
plus = np.mean([x2[cells2(p)].mean() for p in src]) * 1e3 if src else float("nan")
cor = {}
for r, (v, px, py) in Q.items(): cor.setdefault(("front" if py < H / 2 else "back") + (" left" if px < W / 2 else " right"), []).append(v)
minus = np.mean([v for v, _, _ in Q.values()]); tot = plus + minus
print("solved: %d and %d iterations, %d FET drains, battery pads %s" % (k, k2, len(Q), [p.GetParentFootprint().GetReference() for p in src]))
print("extra resistance seen: IN+ side %+.4f mohm, IN- side %+.4f mohm (shunt %.2f mohm)" % (plus, minus, RSH))
print("reading with all motors equal: %+.1f %% (constant part, ibata_scale can take it out)" % (100 * tot / RSH))
E = {c: plus + np.mean(v) for c, v in cor.items()}
print("one motor alone: " + ", ".join("%s %+.1f %%" % (c, 100 * v / RSH) for c, v in sorted(E.items())))
sp = max(abs(v - tot) for v in E.values()) / (RSH + tot) * 100; dT = 60 * .0039 * tot / (RSH + tot) * 100
print("left after calibration: %.1f %% worst case by which motor draws, %+.1f %% when the copper is 60 K warmer" % (sp, dT)); sys.stdout.flush(); os._exit(0)
