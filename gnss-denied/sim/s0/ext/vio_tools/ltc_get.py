import sys,os,time,importlib.util
from concurrent.futures import ThreadPoolExecutor
s=importlib.util.spec_from_file_location("lp","/tmp/claude-0/s/602930711113/scratchpad/ltc_pic.py"); lp=importlib.util.module_from_spec(s); s.loader.exec_module(lp)
O=lp.O+"images/"; os.makedirs(O,exist_ok=True); a,b,st=map(int,sys.argv[1:4]); I={}; t0=time.time(); bad=[]
def one(k):
    p=O+f"{k}.png"
    if os.path.exists(p): return
    n=(k-111000)//10000
    for w in (0,3,10):
        time.sleep(w)
        try:
            d=lp.picture(n,str(k),I[n]); assert d[:8]==b"\x89PNG\r\n\x1a\n" and d[-8:-4]==b"IEND"; open(p+".part","wb").write(d); os.rename(p+".part",p); return
        except Exception as e: err=e
    bad.append((k,repr(err)[:80]))
K=range(a,b,st)
for n in sorted({(k-111000)//10000 for k in K}): I[n]=lp.directory(n)
with ThreadPoolExecutor(4) as p: list(p.map(one,K))
print("done",len(K)-len(bad),"of",len(K),"bad",bad[:5],round((time.time()-t0)/60,1),"min")
