#!/usr/bin/env python3
"""Report edge mismatch of generated 256x256 previews as a tileability warning."""
import json
from pathlib import Path
from PIL import Image, ImageChops, ImageStat
ROOT = Path(__file__).resolve().parent.parent
out=[]
for d in sorted((ROOT/'materials').iterdir()):
    p=d/'preview.png'
    if not p.exists(): continue
    im=Image.open(p).convert('RGB')
    left=im.crop((0,0,1,256)); right=im.crop((255,0,256,256))
    top=im.crop((0,0,256,1)); bottom=im.crop((0,255,256,256))
    lr=sum(ImageStat.Stat(ImageChops.difference(left,right)).mean)/3
    tb=sum(ImageStat.Stat(ImageChops.difference(top,bottom)).mean)/3
    status='edge-close' if max(lr,tb)<18 else 'inspect-seam'
    out.append({'id':d.name,'lr_edge_diff':round(lr,2),'tb_edge_diff':round(tb,2),'status':status})
    print(d.name, f'lr={lr:.2f} tb={tb:.2f} {status}')
(ROOT/'evidence/tileability.json').write_text(json.dumps(out,indent=2)+'\n')
