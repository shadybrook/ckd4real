"""Charts for the Board C explainer (static SVG, print medium: no hover layer)."""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img")
BLUE, GRAY, INK, INK2, GRID = "#257de0", "#b4b4b4", "#191919", "#666666", "#e6e6e6"
FONT = "font-family='-apple-system,Helvetica Neue,Helvetica,Arial' "

# Samsung CL31A226KAHNNNE, 25 C, 0.5 Vrms, 120 Hz (weblib curve, read 11 Dec 2026)
bias = [(0, 22.30), (1, 22.38), (2, 20.78), (3, 18.45), (4, 16.04), (5, 13.84), (5.48, 12.89), (6, 11.91), (8, 9.04), (10, 7.06)]
W, H, L, R, T, B = 640, 270, 52, 620, 18, 226
sx = lambda v: L + (R - L) * v / 10
sy = lambda c: B - (B - T) * c / 25
s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>"]
for c in range(0, 26, 5):
    s.append(f"<line x1='{L}' x2='{R}' y1='{sy(c)}' y2='{sy(c)}' stroke='{GRID}' stroke-width='1'/>")
    s.append(f"<text {FONT}x='{L-8}' y='{sy(c)+4}' font-size='12' fill='{INK2}' text-anchor='end'>{c}</text>")
for v in range(0, 11, 2):
    s.append(f"<text {FONT}x='{sx(v)}' y='{B+18}' font-size='12' fill='{INK2}' text-anchor='middle'>{v} V</text>")
s.append(f"<line x1='{L}' x2='{R}' y1='{B}' y2='{B}' stroke='{INK2}' stroke-width='1'/>")
s.append(f"<text {FONT}x='{L-40}' y='{T-4}' font-size='12' fill='{INK2}'>µF</text>")
# operating point
op_v, op_c = 5.17, 13.50
s.append(f"<line x1='{sx(op_v)}' x2='{sx(op_v)}' y1='{T}' y2='{B}' stroke='{INK}' stroke-width='1' stroke-dasharray='4 3'/>")
s.append(f"<text {FONT}x='{sx(op_v)+8}' y='{T+12}' font-size='12' fill='{INK}'>our 5 V rail (5.17 V worst case)</text>")
pts = " ".join(f"{sx(v):.1f},{sy(c):.1f}" for v, c in bias)
s.append(f"<polyline points='{pts}' fill='none' stroke='{BLUE}' stroke-width='2' stroke-linejoin='round'/>")
for v, c in bias:
    s.append(f"<circle cx='{sx(v):.1f}' cy='{sy(c):.1f}' r='4' fill='{BLUE}' stroke='#fff' stroke-width='2'/>")
s.append(f"<circle cx='{sx(op_v):.1f}' cy='{sy(op_c):.1f}' r='5' fill='#fff' stroke='{INK}' stroke-width='2'/>")
s.append(f"<text {FONT}x='{sx(op_v)+10}' y='{sy(op_c)-8}' font-size='12' fill='{INK}' font-weight='600'>13.5 µF left of the 22 µF printed on the part</text>")
s.append(f"<text {FONT}x='{sx(0)+6}' y='{sy(22.3)-10}' font-size='12' fill='{INK2}'>22.3 µF at 0 V</text>")
s.append("</svg>")
open(os.path.join(OUT, "dcbias.svg"), "w").write("\n".join(s))

# Effective capacitance vs requirement
W, H, L, R, T, B = 640, 170, 150, 600, 14, 150
need = 47.8
bars = [("4 capacitors (board in a2bae3d)", 43.7, GRAY), ("5 capacitors (board now)", 54.7, BLUE)]
sx = lambda c: L + (R - L) * c / 60
s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>"]
for c in range(0, 61, 10):
    s.append(f"<line x1='{sx(c)}' x2='{sx(c)}' y1='{T}' y2='{B-14}' stroke='{GRID}' stroke-width='1'/>")
    s.append(f"<text {FONT}x='{sx(c)}' y='{B+2}' font-size='12' fill='{INK2}' text-anchor='middle'>{c} µF</text>")
for i, (lab, val, col) in enumerate(bars):
    y = T + 14 + i * 52
    s.append(f"<text {FONT}x='{L-10}' y='{y+20}' font-size='12' fill='{INK}' text-anchor='end'>{lab.split(' (')[0]}</text>")
    s.append(f"<text {FONT}x='{L-10}' y='{y+35}' font-size='11' fill='{INK2}' text-anchor='end'>({lab.split(' (')[1]}</text>")
    s.append(f"<rect x='{L}' y='{y}' width='{sx(val)-L}' height='34' rx='4' fill='{col}'/>")
    s.append(f"<rect x='{L}' y='{y}' width='6' height='34' fill='{col}'/>")
    if val < need:
        s.append(f"<text {FONT}x='{sx(val)-10}' y='{y+22}' font-size='13' fill='{INK}' font-weight='600' text-anchor='end'>{val} µF</text>")
    else:
        s.append(f"<text {FONT}x='{sx(val)+8}' y='{y+22}' font-size='13' fill='{INK}' font-weight='600'>{val} µF</text>")
s.append(f"<line x1='{sx(need)}' x2='{sx(need)}' y1='{T}' y2='{B-14}' stroke='{INK}' stroke-width='2' stroke-dasharray='5 3'/>")
s.append(f"<text {FONT}x='{sx(need)+6}' y='{T+8}' font-size='12' fill='{INK}' font-weight='600'>needed 47.8 µF</text>")
s.append("</svg>")
open(os.path.join(OUT, "capbar.svg"), "w").write("\n".join(s))
print("ok")
