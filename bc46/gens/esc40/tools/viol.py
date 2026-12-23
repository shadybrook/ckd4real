import json,re,sys
free=set()
if len(sys.argv)>2: free={l.split()[1] for l in open(sys.argv[2]) if l.startswith('PART')}
for v in json.load(open(sys.argv[1]))['violations']:
    d=[i['description']+' @(%.2f,%.2f)'%(i['pos']['x']-100,i['pos']['y']-100) for i in v['items']]
    refs={m for s in d for m in re.findall(r'\b([A-Z]+\d+)\b',s)}
    if refs&free: continue
    print(v['type'],v['description'][-70:],'|',' || '.join(d))
