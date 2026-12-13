#!/usr/bin/env python3
"""Generate a WAV narration using Gemini TTS without exposing the API key."""
import base64, json, os, sys, time, urllib.error, urllib.request, wave
from pathlib import Path

def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: gemini_tts.py SCRIPT_JSON OUTPUT_WAV")
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("Missing GEMINI_API_KEY repository secret")
    lines = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    text = " ".join(x["text"] for x in lines)
    voice = os.environ.get("GEMINI_TTS_VOICE", "Kore")
    models = [os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")]
    models += [m for m in ["gemini-2.5-flash-tts", "gemini-2.5-pro-preview-tts"] if m not in models]
    body = {"contents":[{"role":"user","parts":[{"text":"Speak in a clear, engaging, curious documentary narrator style, with natural pauses: "+text}]}],
            "generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}}}
    errors=[]
    for model in models:
        req=urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(),headers={"Content-Type":"application/json","x-goog-api-key":key})
        try:
            with urllib.request.urlopen(req,timeout=180) as response:
                result=json.load(response)
            raw=base64.b64decode(result["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            with wave.open(sys.argv[2],"wb") as wav:
                wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(24000); wav.writeframes(raw)
            print(f"Gemini TTS succeeded ({model}, voice {voice}); key not displayed.")
            return
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = json.load(exc).get("error", {}).get("message", "")[:200]
            except Exception:
                pass
            errors.append(f"{model}: HTTP {exc.code} {detail}".strip())
        except Exception as exc:
            errors.append(f"{model}: {type(exc).__name__}")
    raise SystemExit("Gemini TTS failed safely: "+"; ".join(errors))

if __name__=="__main__": main()
