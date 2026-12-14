"""Render trajectory maps (SVG) and a self-contained animation (HTML) from
out/fleet_<tag>_<site>.json. No plotting libraries needed.

  python3 sim/render.py jan2025_mumbai jul2025_mumbai

The India outline here is the coarse statistics polygon from geo.py. Before you
post a map publicly, redraw it on the Survey of India outline.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geo import INDIA  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
LON0, LON1, LAT0, LAT1 = 60.0, 100.0, 5.0, 37.5
S = 20.0
W, H = (LON1 - LON0) * S, (LAT1 - LAT0) * S
COL = {"pico-sp": "#d97706", "tierL-pe-tetroon": "#0891b2", "tierL-high-steer": "#0d9488", "valbal-zp": "#2563eb", "valbal-zp-steer": "#059669",
       "valbal-zp-steer-perfect": "#65a30d", "valbal-zp-fleet": "#7c3aed",
       "valbal-zp-monsoon": "#db2777"}
LABEL = {"pico-sp": "Tier A pico superpressure, ~12 km, no control",
         "tierL-pe-tetroon": "Tier L local PE tetroon + sand doser, ~12 km",
         "tierL-high-steer": "Tier L+ 4.8 m PE tetroon + vent + sand, steering 14.5-19 km",
         "valbal-zp": "Tier B latex + valve/ballast, fixed 16 km",
         "valbal-zp-steer": "Tier B latex + valve/ballast, steering 13-19 km (forecast with error)",
         "valbal-zp-steer-perfect": "Tier B, steering 13-19 km on a perfect forecast",
         "valbal-zp-fleet": "Tier B, fleet-aware steering 13-19 km (spreads out)",
         "valbal-zp-monsoon": "Tier B latex + valve/ballast, steering 4-8.5 km (monsoon shear zone)"}


def xy(lat, lon):
    return (lon - LON0) * S, (LAT1 - lat) * S


def outline_path():
    pts = [xy(la, lo) for lo, la in INDIA]
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"


SKIP_SVG = {"valbal-zp-steer-perfect"}  # near-identical to valbal-zp-steer on a map


def svg(data, name):
    cfgs = [c for c in data["configs"] if c not in SKIP_SVG]
    HH = H + 20 + 17 * len(cfgs)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {HH:.0f}" '
             f'font-family="system-ui,sans-serif">',
             f'<rect width="{W:.0f}" height="{HH:.0f}" fill="#0b1220"/>',
             f'<path d="{outline_path()}" fill="#1e293b" stroke="#64748b" stroke-width="1.2"/>']
    for la in range(10, 36, 5):
        parts.append(f'<line x1="0" x2="{W:.0f}" y1="{xy(la, 0)[1]:.0f}" y2="{xy(la, 0)[1]:.0f}" stroke="#1f2937"/>')
    for cfg in cfgs:
        for tr in data["configs"][cfg]["tracks"]:
            pts = [xy(p[1], p[2]) for p in tr if p[3] > 3000]
            if len(pts) > 1:
                d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
                parts.append(f'<path d="{d}" fill="none" stroke="{COL[cfg]}" stroke-width="1.4" stroke-opacity="0.7"/>')
    site = data.get("site", "mumbai")
    from fleet import SITES  # noqa
    sx, sy = xy(*SITES[site])
    parts.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5" fill="#f43f5e"/>')
    parts.append(f'<text x="{sx + 8:.0f}" y="{sy + 4:.0f}" fill="#f8fafc" font-size="13">{site.title()}</text>')
    y = H + 18
    for cfg in cfgs:
        parts.append(f'<rect x="12" y="{y - 9}" width="14" height="4" fill="{COL[cfg]}"/>'
                     f'<text x="32" y="{y - 4}" fill="#e2e8f0" font-size="12">{LABEL[cfg]}</text>')
        y += 17
    parts.append(f'<text x="{W - 12:.0f}" y="22" text-anchor="end" fill="#f8fafc" font-size="15">'
                 f'{data["tag"]}: one launch/day, real GFS winds</text>')
    parts.append("</svg>")
    p = os.path.join(OUT, f"trajectories_{name}.svg")
    open(p, "w").write("\n".join(parts))
    return p


HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Balloon relay fleet on real GFS winds</title>
<style>body{margin:0;background:#0b1220;color:#e2e8f0;font:14px system-ui,sans-serif}
#bar{padding:8px 12px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
select,button{background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:4px;padding:4px 8px}
canvas{display:block;margin:0 auto;max-width:100%}</style></head><body>
<div id="bar"><b>Balloon relay fleet: one launch a day on real GFS winds</b>
<select id="season"></select><select id="cfg"></select>
<button id="play">Pause</button><span id="clock"></span><span id="stat"></span></div>
<canvas id="c" width="__W__" height="__H__"></canvas>
<script>
const DATA=__DATA__, OUT=__OUTLINE__, S=__S__, LON0=__LON0__, LAT1=__LAT1__;
const COL={"pico-sp":"#f59e0b","tierL-pe-tetroon":"#22d3ee","tierL-high-steer":"#2dd4bf","valbal-zp":"#3b82f6","valbal-zp-steer":"#10b981","valbal-zp-steer-perfect":"#84cc16","valbal-zp-fleet":"#a78bfa","valbal-zp-monsoon":"#ec4899"};
const RCOV={};
const c=document.getElementById('c'),g=c.getContext('2d');
const xy=(la,lo)=>[(lo-LON0)*S,(LAT1-la)*S];
const se=document.getElementById('season'),ce=document.getElementById('cfg');
Object.keys(DATA).forEach(k=>se.add(new Option(k,k)));
function fillCfg(){ce.innerHTML='';Object.keys(DATA[se.value].configs).forEach(k=>ce.add(new Option(k,k)));ce.value='valbal-zp-fleet';reset();}
let t=0,t0=0,t1=0,playing=true;
function reset(){const d=DATA[se.value].configs[ce.value];
 t0=Math.min(...d.tracks.map(tr=>tr[0][0]));t1=Math.max(...d.tracks.map(tr=>tr[tr.length-1][0]));t=t0;}
se.onchange=fillCfg;ce.onchange=reset;
document.getElementById('play').onclick=e=>{playing=!playing;e.target.textContent=playing?'Pause':'Play'};
function pos(tr,t){if(t<tr[0][0]||t>tr[tr.length-1][0])return null;
 let i=Math.floor((t-tr[0][0])/3600);i=Math.min(i,tr.length-2);const a=tr[i],b=tr[i+1],w=(t-a[0])/(b[0]-a[0]);
 return [a[1]+w*(b[1]-a[1]),a[2]+w*(b[2]-a[2]),a[3]+w*(b[3]-a[3])];}
function frame(){const D=DATA[se.value],d=D.configs[ce.value],col=COL[ce.value],r=d.r_cov_km/111.2*S;
 g.fillStyle='#0b1220';g.fillRect(0,0,c.width,c.height);
 g.beginPath();OUT.forEach((p,i)=>{const [x,y]=xy(p[1],p[0]);i?g.lineTo(x,y):g.moveTo(x,y)});g.closePath();
 g.fillStyle='#1e293b';g.fill();g.strokeStyle='#64748b';g.stroke();
 let n=0;
 d.tracks.forEach(tr=>{const P=pos(tr,t);if(!P)return;
  g.beginPath();let first=true;for(const p of tr){if(p[0]>t)break;const [x,y]=xy(p[1],p[2]);first?g.moveTo(x,y):g.lineTo(x,y);first=false}
  g.strokeStyle=col+'66';g.lineWidth=1.2;g.stroke();
  const [x,y]=xy(P[0],P[1]);
  if(P[2]>3500){n++;g.beginPath();g.arc(x,y,r,0,7);g.fillStyle=col+'22';g.fill();g.strokeStyle=col+'88';g.stroke();}
  g.beginPath();g.arc(x,y,3.5,0,7);g.fillStyle='#f8fafc';g.fill();});
 const [mx,my]=xy(D.site[1],D.site[2]);g.beginPath();g.arc(mx,my,5,0,7);g.fillStyle='#f43f5e';g.fill();
 g.fillStyle='#f8fafc';g.font='13px system-ui';g.fillText(D.site[0],mx+8,my+4);
 g.fillText('Circle = ground coverage at SF10, '+d.r_cov_km.toFixed(0)+' km radius',12,c.height-14);
 document.getElementById('clock').textContent=new Date(t*1000).toISOString().slice(0,13).replace('T',' ')+' UTC';
 document.getElementById('stat').textContent=n+' relays aloft';
 if(playing){t+=1800;if(t>t1)t=t0;}requestAnimationFrame(frame);}
fillCfg();frame();
</script>
<p style="padding:0 12px;color:#94a3b8">Coarse India outline for statistics only; it is not a boundary map. Generated by balloon-net/sim/render.py.</p>
</body></html>"""


def html(datasets):
    slim = {}
    for name, d in datasets.items():
        from fleet import SITES  # noqa
        site = d.get("site", "mumbai")
        slim[name] = {"site": [site.title(), *SITES[site]], "configs": {k: {"tracks": v["tracks"], "r_cov_km": v["r_cov_km"]}
                                  for k, v in d["configs"].items()}}
    s = (HTML.replace("__DATA__", json.dumps(slim, separators=(",", ":")))
         .replace("__OUTLINE__", json.dumps(INDIA)).replace("__S__", str(S))
         .replace("__LON0__", str(LON0)).replace("__LAT1__", str(LAT1))
         .replace("__W__", f"{W:.0f}").replace("__H__", f"{H:.0f}"))
    p = os.path.join(OUT, "animation.html")
    open(p, "w").write(s)
    return p


if __name__ == "__main__":
    names = sys.argv[1:] or ["jan2025_mumbai", "jul2025_mumbai"]
    ds = {}
    for n in names:
        f = os.path.join(OUT, f"fleet_{n}.json")
        if os.path.exists(f):
            ds[n] = json.load(open(f))
            print(svg(ds[n], n))
    print(html(ds))
