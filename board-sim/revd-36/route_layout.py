"""Route a review board with explicit outer-layer and via clearances."""

from collections import defaultdict
import heapq
import math

import numpy as np

def distance_transform_edt(free):
    """Chebyshev distance, in cells, to the nearest blocked cell.

    The value is never larger than the Euclidean distance, so a clearance
    test that uses it stays inside the board's spacing rule.
    """
    dist = np.where(np.asarray(free), 1e3, 0.0)
    for _ in range(24):
        padded = np.pad(dist, 1, constant_values=1e3)
        neighborhood = np.stack([
            padded[:-2, 1:-1], padded[2:, 1:-1],
            padded[1:-1, :-2], padded[1:-1, 2:],
            padded[:-2, :-2], padded[:-2, 2:],
            padded[2:, :-2], padded[2:, 2:],
        ])
        dist = np.minimum(dist, neighborhood.min(axis=0) + 1)
    return dist

STEP = .10
N = 400
GRID_START = -1
CLEAR = .167
VIA_RADIUS = .275
DIRECTIONS = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
PRIORITY = ("USB_DP","USB_DM","HSE_IN","HSE_OUT","VCAP","SWCLK","SWDIO","NRST",
            "IMU_MISO","IMU_SCK","IMU_MOSI","IMU_CS","IMU_INT",
            "CRSF_TX","CRSF_RX","M1_CPU","M2_CPU","M3_CPU","M4_CPU","M4","M1","M2","M3",
            "V5_IN","V5_FUSED","V5_AUX","V5_LIM","V5_CORE","GPS_TX","GPS_RX","MAG_SCL","MAG_SDA",
            "FLASH_SCK","ESC_TLM","VMON_ADC","IMON_ADC")

def point(pad):
    return pad["x"], pad["y"]

def grid(p):
    return tuple(round((value-GRID_START)/STEP) for value in p)

def mm(p):
    return tuple(round(index*STEP+GRID_START, 4) for index in p[:2])

def draw(mask, lo_x, lo_y, hi_x, hi_y, shape):
    x0,y0 = max(0,math.floor((lo_x-GRID_START)/STEP)),max(0,math.floor((lo_y-GRID_START)/STEP))
    x1,y1 = min(N-1,math.ceil((hi_x-GRID_START)/STEP)),min(N-1,math.ceil((hi_y-GRID_START)/STEP))
    X,Y = np.ogrid[x0:x1+1,y0:y1+1]
    mask[x0:x1+1,y0:y1+1] |= shape(X*STEP+GRID_START,Y*STEP+GRID_START)

def rect(mask, x, y, w, h, margin=.045):
    w,h = w/2 + margin, h/2 + margin
    draw(mask,x-w,y-h,x+w,y+h,lambda X,Y:(abs(X-x)<=w)&(abs(Y-y)<=h))

def stroke(mask, a, b, radius):
    x1,y1=a
    x2,y2=b
    d=(x2-x1)**2+(y2-y1)**2
    def contains(X,Y):
        k=np.clip(((X-x1)*(x2-x1)+(Y-y1)*(y2-y1))/d,0,1) if d else 0
        return (X-x1-k*(x2-x1))**2+(Y-y1-k*(y2-y1))**2<=radius**2
    draw(mask,min(x1,x2)-radius,min(y1,y2)-radius,max(x1,x2)+radius,max(y1,y2)+radius,contains)

class Router:
    def __init__(self,pads):
        self.traces=[]
        self.vias=[]
        self.pads=defaultdict(list)
        self.copper = defaultdict(lambda: np.zeros((2,N,N),dtype=bool))
        self.route_records=defaultdict(list)
        self.fanout={}
        self.inward={}
        self.unrouted=[]
        self.search_diagnostics=[]
        for pad in pads:
            if pad["net"]:
                self.pads[pad["net"]].append(pad)
            if pad["ref"]=="U1":
                x,y=point(pad)
                if pad["w"]>pad["h"]:
                    self.fanout[(x,y)]=(round(x+math.copysign(pad["w"]/2+.16,x-14.6),2),y)
                else:
                    self.fanout[(x,y)]=(x,round(y+math.copysign(pad["h"]/2+.16,y-19.97),2))
                out=self.fanout[(x,y)]
                self.inward[(x,y)]=(round(2*x-out[0],3),round(2*y-out[1],3))
            layers=(0,1) if pad["kind"] in ("thru_hole","np_thru_hole") else (pad.get("side",0),)
            for layer in layers:
                # Explicit grommet keepout; NPTH connector locations use their actual size.
                if pad["kind"]=="np_thru_hole" and pad["ref"].startswith("H"):
                    stroke(self.copper[pad["net"]][layer],point(pad),point(pad),2.7)
                else:
                    rect(self.copper[pad["net"]][layer],*point(pad),pad["w"],pad["h"])

    def masks(self,net,width):
        occupied=np.zeros((2,N,N),dtype=bool)
        for name,mask in self.copper.items():
            if name!=net:
                occupied |= mask
        d = [distance_transform_edt(~layer) * STEP for layer in occupied]
        trace = [layer >= (width/2+CLEAR) for layer in d]
        vias = (d[0] >= VIA_RADIUS+CLEAR) & (d[1] >= VIA_RADIUS+CLEAR)
        # Never drill into or wick solder from a same-net pad on the study board.
        pad_mask = np.zeros((N,N),dtype=bool)
        for pad in self.pads[net]:
            rect(pad_mask,*point(pad),pad["w"],pad["h"],margin=.02)
        vias &= distance_transform_edt(~pad_mask)*STEP >= VIA_RADIUS+.07
        # Keep separate drill hits clear even when their copper shares a net.
        for _,position in self.vias:
            gx,gy=grid(position)
            x0,x1=max(0,gx-6),min(N,gx+7)
            y0,y1=max(0,gy-6),min(N,gy+7)
            X,Y=np.ogrid[x0:x1,y0:y1]
            vias[x0:x1,y0:y1] &= (X-gx)**2+(Y-gy)**2 >= 6**2
        for mask in (*trace,vias):
            mask[:6,:]=False
            mask[-6:,:]=False
            mask[:,:6]=False
            mask[:,-6:]=False
        return trace,vias

    def store_segment(self,net,layer,start,end,width):
        if math.dist(start,end)<.001:
            return
        self.traces.append((net,layer,start,end,width))
        self.route_records[net].append((layer,round(math.dist(start,end),4)))
        stroke(self.copper[net][layer],start,end,width/2+.025)

    def store_via(self,net,p):
        if any(name==net and math.dist(p,other)<.02 for name,other in self.vias):
            return
        self.vias.append((net,p))
        for layer in (0,1):
            stroke(self.copper[net][layer],p,p,VIA_RADIUS+.025)

    def search(self,a,b,masks,via_mask,max_nodes=17500,front_only=False,existing_vias=(),start_layer=0,goal_layer=0):
        start,goal=(*grid(a),start_layer),(*grid(b),goal_layer)
        sx,sy,_=start
        gx,gy,_=goal
        if not masks[start_layer][sx,sy] or not masks[goal_layer][gx,gy]:
            self.search_diagnostics.append(dict(start=a, goal=b, visited=0, max_nodes=max_nodes,
                                                result="endpoint_blocked",
                                                start_open=bool(masks[0][sx,sy]),
                                                goal_open=bool(masks[0][gx,gy])))
            return None
        existing_vias = set(existing_vias)

        def distance(x,y):
            dx,dy=abs(gx-x),abs(gy-y)
            return max(dx,dy)+.4142*min(dx,dy)

        queue=[(distance(sx,sy),0,start)]
        costs={start:0}
        previous={}
        visited=0
        while queue and visited < max_nodes:
            _,cost,node=heapq.heappop(queue)
            if cost != costs[node]:
                continue
            if node == goal:
                path=[goal]
                while path[-1]!=start:
                    path.append(previous[path[-1]])
                self.search_diagnostics.append(dict(start=a, goal=b, visited=visited,
                                                    max_nodes=max_nodes, result="path_found"))
                return path[::-1]
            visited+=1
            x,y,layer=node
            for dx,dy in DIRECTIONS:
                nx,ny=x+dx,y+dy
                if not (0<=nx<N and 0<=ny<N and masks[layer][nx,ny]):
                    continue
                if dx and dy and not (masks[layer][nx,y] and masks[layer][x,ny]):
                    continue
                neighbor=(nx,ny,layer)
                price=cost+(1.4142 if dx and dy else 1)*(1.03 if layer else 1)
                if price < costs.get(neighbor,math.inf):
                    costs[neighbor]=price
                    previous[neighbor]=node
                    heapq.heappush(queue,(price+distance(nx,ny)*1.09,price,neighbor))
            if not front_only and (via_mask[x,y] or (x,y) in existing_vias) and masks[1-layer][x,y]:
                neighbor=(x,y,1-layer)
                price=cost+20
                if price < costs.get(neighbor,math.inf):
                    costs[neighbor]=price
                    previous[neighbor]=node
                    heapq.heappush(queue,(price+distance(x,y)*1.09,price,neighbor))
        self.search_diagnostics.append(dict(start=a, goal=b, visited=visited, max_nodes=max_nodes,
                                            result="budget_exhausted" if queue else "search_exhausted"))
        return None

    def commit(self,net,points,a,b,width):
        previous_direction=None
        run_start = points[0]
        self.store_segment(net,0,a,mm(run_start),width)
        for current,following in zip(points,points[1:]):
            direction=tuple(v-u for u,v in zip(current,following))
            if direction[2]:
                self.store_segment(net,run_start[2],mm(run_start),mm(current),width)
                self.store_via(net,mm(current))
                run_start=following
                previous_direction=None
            else:
                if previous_direction and previous_direction!=direction:
                    self.store_segment(net,run_start[2],mm(run_start),mm(current),width)
                    run_start=current
                previous_direction=direction
        self.store_segment(net,run_start[2],mm(run_start),mm(points[-1]),width)
        self.store_segment(net,0,mm(points[-1]),b,width)

    def connect(self,net,a,b,width,layer_a=0,layer_b=0):
        masks,vias=self.masks(net,width)
        a0,b0=a,b
        a,b=self.fanout.get(a,a),self.fanout.get(b,b)
        # Hold the clock and IMU routes on the surface where possible.
        surface = (layer_a == layer_b == 0) and (net.startswith("IMU_") or net.startswith("HSE_") or net.startswith("USB_D"))
        existing = [grid(point) for name,point in self.vias if name==net]
        path=self.search(a,b,masks,vias,front_only=surface,existing_vias=existing,start_layer=layer_a,goal_layer=layer_b)
        if not path and surface:
            path=self.search(a,b,masks,vias,existing_vias=existing,max_nodes=35000)
        if not path and (a0 in self.inward or b0 in self.inward):
            inner_a,inner_b=self.inward.get(a0,a),self.inward.get(b0,b)
            for a_try,b_try in ((inner_a,b),(a,inner_b),(inner_a,inner_b)):
                if (a_try,b_try)==(a,b):
                    continue
                path=self.search(a_try,b_try,masks,vias,existing_vias=existing,max_nodes=23000)
                if path:
                    a,b=a_try,b_try
                    break
        if path:
            self.store_segment(net,layer_a,a0,a,width)
            self.commit(net,path,a,b,width)
            self.store_segment(net,layer_b,b,b0,width)
        return bool(path)

    def route_signal(self,net):
        pads=self.pads[net]
        if len(pads)<2:
            return
        endpoints=tuple((p["ref"],p["pin"],point(p), 0 if p["kind"]!="smd" else p.get("side",0)) for p in pads)
        bonded=[endpoints[0]]
        pending=list(endpoints[1:])
        rejected=set()
        width=.20 if net in {"V5_IN","V5_FUSED","V5_CORE"} else .15
        while pending:
            candidates=[
                (math.dist(a[2],b[2]),i,j)
                for i,a in enumerate(bonded) for j,b in enumerate(pending) if (a,b) not in rejected
            ]
            if not candidates:
                break
            _,i,j=min(candidates)
            old,new=bonded[i],pending[j]
            if self.connect(net,old[2],new[2],width,old[3],new[3]):
                bonded.append(pending.pop(j))
            else:
                rejected.add((old,new))
        self.unrouted.extend((net,ref,pin) for ref,pin,_,_ in pending)

    def plane_taps(self,net):
        # A through-hole pad connects to the plane without a fanout via.
        for pad in self.pads[net]:
            if pad["kind"]=="thru_hole":
                continue
            a0=point(pad)
            a=self.fanout.get(a0,a0)
            side = 0 if pad["kind"]!="smd" else pad.get("side",0)
            masks,find_via=self.masks(net,.20)
            plane_locations=[position for name,position in self.vias if name==net]
            gx,gy=grid(a)
            candidates=[]
            for x in range(max(0,gx-24),min(N,gx+25)):
                for y in range(max(0,gy-24),min(N,gy+25)):
                    if find_via[x,y]:
                        candidates.append(((x-gx)**2+(y-gy)**2,mm((x,y))))
            for position in plane_locations:
                d=(math.dist(a,position)/STEP)**2
                if d<26**2:
                    candidates.append((d*.8,position))
            for _,candidate in sorted(candidates)[:65]:
                path=self.search(a,candidate,masks,find_via,max_nodes=4500,front_only=False,start_layer=side,goal_layer=side)
                if path:
                    self.store_segment(net,side,a0,a,.20)
                    self.commit(net,path,a,candidate,.20)
                    self.store_via(net,candidate)
                    break
            else:
                self.unrouted.append((net,pad["ref"],pad["pin"]))

def route(pads):
    router=Router(pads)
    others=sorted(router.pads.keys()-set(PRIORITY)-{"GND","VDD"})
    for net in (*PRIORITY,*others):
        router.route_signal(net)
    for name in ("VDD","GND"):
        router.plane_taps(name)
    findings={
        "routed_lengths_mm":{net:round(sum(length for _,length in spans),3) for net,spans in router.route_records.items()},
        "via_count":len(router.vias),
        "router_unresolved":router.unrouted,
        "limits":"Placement study. KiCad DRC is the geometry check. No schematic parity, impedance extraction or fabrication release.",
    }
    return router.traces,router.vias,findings
