import json,sys,re
B=sys.argv[1]; tl=json.load(open(f"{B}/timeline.json"))
ends=[float(l.split()[-1]) for l in open(f"{B}/verify/sil.txt") if l.startswith("silence_end")]   # sound onsets
starts=[float(l.split()[-1]) for l in open(f"{B}/verify/sil.txt") if l.startswith("silence_start")]  # sound offsets
worst=0
for e in tl["events"]:
    on=min(ends,key=lambda x:abs(x-e["start"])); off=min(starts,key=lambda x:abs(x-e["end"]))
    d1=on-e["start"]; d2=off-e["end"]; worst=max(worst,abs(d1))
    print(f'{e["kind"][:4]} {e.get("id") or e["rid"]:28s} rate={e.get("rate","")!s:4} planned {e["start"]:7.2f}-{e["end"]:7.2f}  measured onset {on:7.2f} ({d1:+.3f})  offset {off:7.2f} ({d2:+.3f})')
print("worst onset error", round(worst,3))
