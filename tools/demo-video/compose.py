"""Compose the narrated demo: stills + narration + original Taishanese clips, no overlap, no music."""
import sys, json, subprocess, os, re
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw
W=sys.argv[1]; C=f"{W}/cap"; B=f"{W}/build"; os.makedirs(f"{B}/img",exist_ok=True); os.makedirs(f"{B}/aud",exist_ok=True)
SR=48000
ev=json.load(open(f"{C}/events.json")); taps={os.path.basename(e["file"]):e["tap"] for e in ev if e["kind"]=="shot" and e.get("tap")}
clipfile={e["rid"]:e["file"] for e in ev if e["kind"]=="audio"}
scriptj=json.load(open(f"{W}/narr/script.json")); script={x["id"]:x["text"] for x in scriptj}; subov={x["id"]:x["sub"] for x in scriptj if "sub" in x}
def load(path, atempo=None):
    out=f"{B}/aud/{os.path.basename(path)}.{atempo or 1}.wav"
    af=["-af",f"atempo={atempo}"] if atempo else []
    subprocess.run(["ffmpeg","-v","error","-y","-i",path,*af,"-ac","1","-ar",str(SR),out],check=True)
    x,_=sf.read(out,dtype="float32"); return x
def rms_db(x): return 20*np.log10(np.sqrt(np.mean(x**2))+1e-12)
def trim(x,th=0.004):
    idx=np.where(np.abs(x)>th)[0]; return x[max(idx[0]-int(.02*SR),0):idx[-1]+int(.05*SR)] if len(idx) else x
def norm(x,target): return x*10**((target-rms_db(trim(x)))/20)
def find(prefix): return [f for f in sorted(os.listdir(C)) if f.startswith(prefix) and f.endswith(".png")][0]
t=0.0; track=[]; shots=[]; subs=[]; log=[]
def img(prefix, ring=False):
    f=find(prefix); shots.append((t,f,ring))
def wait(s):
    global t; t+=s
def narr(nid, gap=0.6):
    global t
    x=trim(load(f"{W}/narr/{nid}.wav")); x=norm(x,-20.0)
    track.append((t,x)); d=len(x)/SR
    # subtitle chunks: split on sentence/clause boundaries, max ~80 chars, timed by character share
    text=script[nid].replace("nineteen-sixties","1960s")          # display form only
    parts=re.split(r"(?<![A-Z]\.[A-Z]\.)(?<=[.!?])\s+",text); chunks=[]
    for p in parts:
        while len(p)>84:
            cut=max(p.rfind(", ",0,84),p.rfind(" ",0,84) if p.rfind(", ",0,84)<30 else -1)
            chunks.append(p[:cut+1].strip()); p=p[cut+1:].strip()
        chunks.append(p)
    if nid in subov: chunks=[c.strip() for c in subov[nid].split("|")]
    tot=sum(len(c) for c in chunks); s=t
    for c in chunks:
        e=s+d*len(c)/tot; subs.append((s,e,c)); s=e
    log.append({"kind":"narration","id":nid,"start":round(t,3),"end":round(t+d,3)}); t+=d+gap
def clip(rid, caption, rate=None, gap=1.0):
    global t
    x=load(clipfile[rid], atempo=rate); x=norm(trim(x),-20.0)   # level-matched only; content unchanged
    track.append((t,x)); d=len(x)/SR
    subs.append((t,max(t+d,t+1.6),caption))
    log.append({"kind":"taishanese","rid":rid,"rate":rate or 1.0,"start":round(t,3),"end":round(t+d,3)}); t+=d+gap
def tap(prefix, hold=0.7):
    img(prefix, ring=True); wait(hold)
# ---------------- timeline ----------------
img("000-"); wait(0.6); narr("n01_opening",gap=0.8)
img("002-"); narr("n02_provenance",gap=0.8)
img("006-"); narr("n03_vocab"); tap("007-"); img("009-"); wait(0.2); clip("ts-dli-l04-morning","[Taishanese] 早晨 — “Good morning.”",gap=1.2)
img("006-"); narr("n04_replay"); tap("007-"); img("009-"); wait(0.2); clip("ts-dli-l04-morning","[Taishanese] 早晨 — “Good morning.”",gap=0.9)
tap("010-"); img("012-"); wait(0.2); clip("ts-dli-l04-morning","[Taishanese, 0.75× speed] 早晨 — “Good morning.”",rate=0.75,gap=1.4)
img("014-"); narr("n05_recall",gap=0.4); wait(2.4); tap("015-"); img("017-"); wait(0.2); clip("ts-dli-l04-morning","[Taishanese] 早晨 — “Good morning.”",gap=1.0)
narr("n06_compare",gap=0.8)
img("019-"); narr("n07_recall2",gap=0.4); wait(2.2); tap("020-"); img("022-"); wait(0.2); clip("ts-dli-l04-goodbye","[Taishanese] 再見 — “Goodbye.”",gap=1.3)
img("024-"); narr("n08_build",gap=0.5)
tap("025-",0.6); img("026-"); wait(0.6); tap("027-",0.6); img("028-"); wait(0.6); tap("029-",0.6); img("030-"); wait(0.6)
narr("n09_correct",gap=0.5); tap("031-"); img("032-"); wait(0.4); narr("n10_hear",gap=0.4)
tap("033-"); img("035-"); wait(0.2); clip("ts-dli-l05-chalk-question","[Taishanese] 該枝係唔係粉筆？ — “Is this chalk?”",gap=1.4)
img("037-"); narr("n11_listen",gap=0.4); tap("038-"); img("040-"); wait(0.2); clip("ts-dli-l05-chalk-answer","[Taishanese recording]",gap=2.6)
tap("041-"); img("042-"); wait(0.4); narr("n12_reveal",gap=1.0)
img("044-"); narr("n13_roleplay",gap=0.6)
img("046-"); wait(2.4); tap("047-"); img("049-"); wait(0.2); clip("ts-dli-l05-how-are-you","[Taishanese] 好咧嗎？ — “How are you?”",gap=1.2)
img("051-"); wait(2.4); tap("052-"); img("054-"); wait(0.2); clip("ts-dli-l05-fine-and-you","[Taishanese] 好好，你呢？ — “I am fine; and you?”",gap=1.6)
img("056-"); wait(0.4); narr("n14_closing",gap=2.0)
T=t
# ---------------- audio ----------------
a=np.zeros(int(T*SR)+SR,dtype="float32")
for s,x in track: i=int(round(s*SR)); a[i:i+len(x)]+=x
peak=np.max(np.abs(a)); a*= min(1.0,0.89/peak)
sf.write(f"{B}/mix.wav",a[:int(T*SR)],SR,subtype="PCM_16")
# overlap check
iv=sorted((s,s+len(x)/SR) for s,x in track); ov=[(p,q) for p,q in zip(iv,iv[1:]) if q[0]<p[1]-1e-6]
# ---------------- images ----------------
lst=[]
for k,(s,f,ring) in enumerate(shots):
    e=shots[k+1][0] if k+1<len(shots) else T
    out=f"{B}/img/{k:03d}.png"; im=Image.open(f"{C}/{f}").convert("RGB")
    if ring and taps.get(f):
        x,y=taps[f]; d=ImageDraw.Draw(im,"RGBA")
        for r,w,al in [(54,10,230),(64,4,120)]: d.ellipse([x-r,y-r,x+r,y+r],outline=(232,93,4,al),width=w)
    im.save(out); lst.append(f"file '{out}'\nduration {e-s:.3f}")
lst.append(f"file '{B}/img/{len(shots)-1:03d}.png'")
open(f"{B}/frames.txt","w").write("\n".join(lst)+"\n")
def ts(x,sep): h=int(x//3600); m=int(x%3600//60); s=x%60; return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".",sep)
srt=[f"{i+1}\n{ts(s,',')} --> {ts(e,',')}\n{c}\n" for i,(s,e,c) in enumerate(subs)]
open(f"{B}/demo.en.srt","w").write("\n".join(srt))
open(f"{B}/demo.en.vtt","w").write("WEBVTT\n\n"+"\n".join(f"{ts(s,'.')} --> {ts(e,'.')}\n{c}\n" for s,e,c in subs))
json.dump({"duration":T,"events":log,"overlaps":ov},open(f"{B}/timeline.json","w"),ensure_ascii=False,indent=1)
print("duration",round(T,2),"s; shots",len(shots),"; subs",len(subs),"; audio overlaps",ov,"; peak scale",round(min(1.0,0.89/peak),3))
