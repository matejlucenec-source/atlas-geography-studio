#!/usr/bin/env python3
"""Create readable sentence-level SRT captions from the script and measured voice duration."""
import json, sys, wave
from pathlib import Path

def stamp(t):
    ms=round(t*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

script=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
with wave.open(sys.argv[2],"rb") as w: duration=w.getnframes()/w.getframerate()
weights=[max(1,len(x["text"].split())) for x in script]; total=sum(weights)
cursor=0.0; blocks=[]
for i,(item,weight) in enumerate(zip(script,weights),1):
    span=duration*weight/total
    start=max(0,cursor-0.08); end=min(duration,cursor+span+0.08)
    blocks.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{item['text']}\n")
    cursor+=span
Path(sys.argv[3]).write_text("\n".join(blocks),encoding="utf-8")
