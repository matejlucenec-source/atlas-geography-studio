#!/usr/bin/env python3
"""Create compact, timed ASS captions for vertical ATLAS videos."""
import json, sys, wave
from pathlib import Path

def stamp(t):
    cs=max(0,round(t*100)); h,cs=divmod(cs,360000); m,cs=divmod(cs,6000); s,cs=divmod(cs,100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"

def chunks(words, limit=5):
    out=[]
    while words:
        n=min(limit,len(words))
        if n < len(words):
            for k in range(n, max(1,n-2), -1):
                if words[k-1].endswith((",", ".", "?", "!", ";", ":")):
                    n=k; break
        out.append(" ".join(words[:n])); words=words[n:]
    return out

script=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
with wave.open(sys.argv[2],"rb") as w: duration=w.getnframes()/w.getframerate()
groups=[x["text"].split() for x in script]
total=sum(map(len,groups))
header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ATLAS,DejaVu Sans, sixty,&H00FFFFFF,&H0000D7FF,&H0010141B,&H96000000,-1,0,1,5,2,2,80,80,390,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".replace("sixty","60")
events=[]; cursor=0.0
for words in groups:
    if not words: continue
    span=duration*len(words)/total
    parts=chunks(words,5); local=cursor
    for phrase in parts:
        part=span*len(phrase.split())/len(words)
        safe=phrase.replace("{","\\{").replace("}","\\}")
        events.append(f"Dialogue: 0,{stamp(max(0,local-.04))},{stamp(min(duration,local+part+.07))},ATLAS,,0,0,0,,{safe}")
        local+=part
    cursor+=span
Path(sys.argv[3]).write_text(header+"\n".join(events)+"\n",encoding="utf-8")
