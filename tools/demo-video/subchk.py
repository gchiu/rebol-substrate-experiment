import sys, re, difflib
from faster_whisper import WhisperModel
W,B=sys.argv[1],sys.argv[2]
m=WhisperModel("small.en",device="cpu",compute_type="int8",download_root=f"{W}/models")
segs,_=m.transcribe(f"{B}/mix.wav",language="en",beam_size=5,word_timestamps=True,vad_filter=False)
words=[w for s in segs for w in s.words]
def n(s): return re.sub(r"[^a-z0-9 ]","",s.lower().replace("-"," ").replace("1960s","nineteen sixties"))
subs=[]
for blk in open(f"{B}/demo.en.srt").read().strip().split("\n\n"):
    l=blk.split("\n"); a,b=l[1].split(" --> ")
    f=lambda x: int(x[:2])*3600+int(x[3:5])*60+float(x[6:].replace(",","."))
    subs.append((f(a),f(b)," ".join(l[2:])))
bad=0; scores=[]
for s,e,txt in subs:
    if txt.startswith("["): continue
    heard=" ".join(w.word.strip() for w in words if (w.start+w.end)/2>=s-0.15 and (w.start+w.end)/2<=e+0.15)
    r=difflib.SequenceMatcher(None,n(txt).split(),n(heard).split()).ratio(); scores.append(r)
    flag="" if r>=0.8 else "  <-- CHECK"; bad+= r<0.8
    print(f"{s:7.2f}-{e:7.2f} {r:.2f}{flag}\n   SUB: {txt}\n   ASR: {heard}")
print("narration subtitle blocks", len(scores), "mean match", round(sum(scores)/len(scores),3), "below 0.8:", bad)
