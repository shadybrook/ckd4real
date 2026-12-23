import json,sys
for u in json.load(open(sys.argv[1]))['unconnected_items']:
    print(' || '.join(i['description'].replace(' on F.Cu - B.Cu','')+' @(%.2f,%.2f)'%(i['pos']['x']-100,i['pos']['y']-100) for i in u['items']))
