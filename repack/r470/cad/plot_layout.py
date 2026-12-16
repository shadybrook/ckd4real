"""Plot the editable placement and routed tracks with a separate RF harness view."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
import sexpdata

from build_layout import ORIGIN, transform

ROOT = Path(__file__).resolve().parents[1]
INK = "#163146"
MUTED = "#4b6977"
TEAL = "#16746a"

def match(node, key):
    return [item for item in node if isinstance(item, list) and item and str(item[0]) == key]

with (ROOT / "cad" / "Quad-FC-RevB.kicad_pcb").open() as file:
    board = sexpdata.load(file)
footprints = {}
for footprint in match(board, "footprint"):
    reference = next(value[2] for value in match(footprint, "property") if value[1] == "Reference")
    footprints[reference] = footprint

def location(footprint):
    _, x, y, *angles = match(footprint, "at")[0]
    return x - ORIGIN[0], y - ORIGIN[1], next(iter(angles), 0)

fig, (pcb, setup) = plt.subplots(1, 2, figsize=(14.2, 7.8), width_ratios=(1.07, 1), layout="constrained")
fig.suptitle("Rev B flight controller and radio installation", fontsize=22, fontweight="bold", color=INK)
pcb.add_patch(FancyBboxPatch((-2,-2),46,46,boxstyle="round,pad=0,rounding_size=0.2",
                            fc="#123c3b", ec="#102b30", lw=1.3))
for trace in match(board, "segment"):
    first, last = match(trace, "start")[0], match(trace, "end")[0]
    front = match(trace,"layer")[0][1] == "F.Cu"
    width = match(trace,"width")[0][1]
    pcb.plot((first[1]-90,last[1]-90),(first[2]-70,last[2]-70),
             color=("#d7b876" if front else "#598e91"), lw=width*3, alpha=.75 if front else .8,
             solid_capstyle="round",zorder=3 if front else 2)
for via in match(board, "via"):
    _,x,y = match(via,"at")[0][:3]
    pcb.add_patch(Circle((x-90,y-70),.22,fc="#d4ba83", ec="#173c42", lw=.25,zorder=4))
for footprint in footprints.values():
    x, y, angle = location(footprint)
    for pad in match(footprint, "pad"):
        if not any(layer in ("F.Cu", "*.Cu") for layer in match(pad, "layers")[0][1:]):
            continue
        _, px, py, *angles = match(pad, "at")[0]
        _, w, h = match(pad, "size")[0]
        dx, dy = transform(px, py, angle)
        if next(iter(angles), 0) % 180:
            w, h = h, w
        if str(pad[3]) == "circle":
            pcb.add_patch(Circle((x+dx,y+dy),w/2,fc="#dac395",ec="none",zorder=4))
        else:
            pcb.add_patch(Rectangle((x+dx-w/2,y+dy-h/2),w,h,fc="#dac395",ec="none",zorder=4))

devices = {
    "U1":(14,14,"H743"), "U2":(3,2.5,"IMU"), "U3":(2,2,"Baro"), "U4":(7.5,5.3,"Log"),
    "U5":(3,3,"LDO"), "U6":(2,1.2,""), "U7":(2.8,1.7,""), "Y1":(5,3.2,"8 MHz"),
    "U9":(2.5,3,"5 V"), "L1":(4,4,"L1"),
    "J1":(8.9,6.0,"USB-C"), "J2":(7.7,3.1,"ESC"), "J3":(7.6,4.1,"CRSF"), "J4":(10,4.1,"GNSS"),
}
for ref, footprint in footprints.items():
    x, y, angle = location(footprint)
    if ref.startswith("H"):
        pcb.add_patch(Circle((x,y),2.7,fc="#466054",ec="none",zorder=5))
        pcb.add_patch(Circle((x,y),2.0,fc="white",ec="#112b30",lw=.85,zorder=6))
    if ref in devices:
        w,h,label = devices[ref]
        if angle%180:
            w,h=h,w
        dark = not ref.startswith('J')
        pcb.add_patch(Rectangle((x-w/2,y-h/2),w,h,fc="#102628" if dark else "#d4dfd9",
                                ec="#789891",lw=.7,alpha=.83,zorder=5))
        if label:
            pcb.text(x,y,label,ha="center",va="center",fontsize=9.2 if ref=="U1" else 6.8,
                     color="white" if dark else "#172f31",zorder=6,fontweight="bold")
pcb.annotate("",(-2,46),(44,46),arrowprops={"arrowstyle":"<->","color":MUTED,"lw":1})
pcb.text(21,47.3,"46 mm outline · 30.5 mm square hole pattern",ha="center",color=MUTED,fontsize=10.3)
pcb.annotate("Front edge",(21,-2),(21,-5),ha="center",va="bottom",color=INK,
             arrowprops={"arrowstyle":"-","color":INK})
pcb.text(3.6,.05,"REV B",color="#e8f0e9",ha="center",fontsize=8,fontweight="bold")
pcb.set_xlim(-5,47)
pcb.set_ylim(48.5,-7)
pcb.set_aspect("equal")
pcb.set_title("Current placement · top and bottom routes",loc="left",color=INK,fontweight="bold",fontsize=12)
pcb.axis("off")

setup.set_xlim(0,1)
setup.set_ylim(0,1)
setup.axis("off")
setup.set_title("Receiver wiring and antenna mounting",loc="left",color=INK,fontweight="bold",fontsize=12)

def box(x,y,w,h,title,color="#eef4f4"):
    setup.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.015,rounding_size=0.025",
                                  fc=color,ec="#ccdddd",lw=1))
    setup.text(x+.025,y+h-.045,title,color=INK,fontsize=11,fontweight="bold",va="center")
box(.03,.51,.37,.38,"J3 on flight controller")
box(.53,.51,.39,.38,"External CRSF receiver")
top_offsets=[.78,.72,.66,.60]
labels_left=["1   GND","2   5 V receiver supply","3   FC TX","4   FC RX"]
labels_right=["GND","5 V","Receiver RX","Receiver TX"]
for y,left,right in zip(top_offsets,labels_left,labels_right):
    setup.text(.06,y,left,va="center",color=INK,fontsize=10)
    setup.text(.58,y,right,va="center",color=INK,fontsize=10)
    setup.plot([.40,.53],[y,y],color=TEAL,lw=1.35)
setup.annotate("",(.73,.42),(.73,.51),arrowprops={"arrowstyle":"-","color":TEAL,"lw":1.35})
setup.annotate("",(.85,.42),(.85,.51),arrowprops={"arrowstyle":"-","color":TEAL,"lw":1.35})
setup.plot([.65,.81],[.42,.42],color=TEAL,lw=2)
setup.plot([.85,.85],[.35,.47],color=TEAL,lw=2)
setup.text(.03,.432,"Attach the 2.4 GHz antennas to the receiver’s coax jacks.",color=INK,fontsize=10.2,va="center")
setup.text(.03,.368,"Mount active elements clear of carbon and propellers.",color=MUTED,fontsize=10.1)
setup.text(.03,.32,"Secure the coax to the frame close to the receiver.",color=MUTED,fontsize=10.1)
box(.03,.105,.89,.15,"J4 · GNSS and compass")
setup.text(.06,.138,"Use a patch-antenna module and mount its patch facing the sky.",color=MUTED,fontsize=10)
setup.text(.03,.03,"Signal interfaces shown. Check the exact harness pinout and supply limits.",color=MUTED,fontsize=9.6)
fig.savefig(ROOT / "output" / "rev-b-compact-layout.png",dpi=160)
