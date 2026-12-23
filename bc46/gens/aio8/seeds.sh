#!/bin/zsh
# follow-up route of r2 with several seeds, two at a time
for s in 7 11 21 33 47 58; do
  (zsh tools/nego_hdi_more.sh aio8 r2 s$s $s 45 > ../s$s.log 2>&1) &
  while (( $(jobs -r | wc -l) >= 2 )); do sleep 2; done
done; wait
python3 - <<'P'
import json,collections,glob
for f in sorted(glob.glob("../s*/drc.json")):
    d=json.load(open(f)); o=[]
    for u in d["unconnected_items"]:
        o.append(u["items"][0]["description"].split("[")[1].split("]")[0])
    print(f.split("/")[1],"opens",len(o),dict(collections.Counter(o)),"viol",dict(collections.Counter(v["type"] for v in d["violations"])))
P
