import pcbnew,sys,collections
def f(p):
    b=pcbnew.LoadBoard(p); L=collections.Counter(); V=collections.Counter()
    for t in b.GetTracks():
        n=t.GetNetname()
        if t.GetClass()=='PCB_VIA': V[n]+=1
        else: L[n]+=t.GetLength()/1e6
    return L,V
a,va=f(sys.argv[1]); c,vc=f(sys.argv[2])
print('total track mm %.0f -> %.0f, vias %d -> %d'%(sum(a.values()),sum(c.values()),sum(va.values()),sum(vc.values())))
for n in sorted(set(a)|set(c),key=lambda n:-(c[n]-a[n])):
    if n in('USB_DP','USB_DM') or n.startswith(('GYRO','OSD_','FLASH','SX_','HSE')) or abs(c[n]-a[n])>12: print('%-14s %6.1f -> %6.1f mm, vias %d -> %d'%(n,a[n],c[n],va[n],vc[n]))
