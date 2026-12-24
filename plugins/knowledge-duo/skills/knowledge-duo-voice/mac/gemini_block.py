#!/usr/bin/env python3
"""gemini_block.py - the WHOLE script in ONE Gemini TTS request, so each character keeps one voice.

Called by gemini_voice.py when lines.json has  "engine": "block".  Stdlib only.
  python3 gemini_block.py --episode renders/<ep> [--force]

lines.json:
  "model":    "gemini-3.8-flash-tts"            (default)
  "speakers": {"dasu": "Puck", "vidya": "Fenrir"}  (at most 2; speaker name -> voice)
  "styles":   {"dasu": "...", "vidya": "..."}  (ONE short, constant style per speaker)
  "lines":    [{"id": "1a", "speaker": "UA", "text": "caption text", "say": "optional spoken text"}]
Writes <ep>/voice_block/full.wav (24 kHz mono) and voices.json (the voice library, no audio quota).
Uses the Interactions API as documented at ai.google.dev/gemini-api/docs/speech-generation.
The key is read from GEMINI_API_KEY and sent only in a request header; it is never printed."""
import base64, json, os, sys, time, urllib.request, urllib.error, wave
a = sys.argv[1:]; EP = a[a.index("--episode") + 1]; FORCE = "--force" in a
_f = os.path.join(EP, "voice_block", "full.wav")
if FORCE and os.path.exists(_f) and time.time() - os.path.getmtime(_f) < 900: FORCE = False   # the runner calls once per key: redo only once
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not KEY: sys.exit("GEMINI_API_KEY is not set")
cfg = json.load(open(os.path.join(EP, "lines.json"), encoding="utf-8"))
OUT = os.path.join(EP, "voice_block"); os.makedirs(OUT, exist_ok=True)
BASE = "https://generativelanguage.googleapis.com/v1beta/"
def call(path, body=None, timeout=300):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-goog-api-key": KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)
vp = os.path.join(OUT, "voices.json")
if not os.path.exists(vp) or len(json.load(open(vp))) == 200:
    try:
        allv, tok = [], ""
        for _ in range(60):
            d = call("voices?page_size=200" + ("&page_token=" + tok if tok else ""), timeout=60)
            allv += d.get("voices", []); tok = d.get("next_page_token") or d.get("nextPageToken") or ""
            if not tok: break
        json.dump(allv, open(vp, "w"), ensure_ascii=False, indent=1); print(f"voice library: {len(allv)} voices -> {vp}")
    except urllib.error.HTTPError as e: print("voice library not available:", e.code, e.read().decode()[:300])
    except Exception as e: print("voice library not available:", type(e).__name__)
full = os.path.join(OUT, "full.wav")
def align():
    import subprocess
    if not os.path.exists(os.path.join(OUT, "align.json")) or FORCE:
        subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemini_align.py"), "--episode", EP] + (["--force"] if FORCE else []))
if os.path.exists(full) and not FORCE: print("exists", full); align(); sys.exit(0)
spk = cfg["speakers"]; styles = cfg.get("styles", {})
content = [{"type": "text", "text": l.get("say") or l["text"],
            "annotations": [dict({"type": "speech_metadata", "speaker": l["speaker"]},
                                 **({"style": l.get("mood") or styles[l["speaker"]]} if (l.get("mood") or styles.get(l["speaker"])) else {}))]}
           for l in cfg["lines"]]
names = list(spk)
if len(names) == 1:
    for c in content: c["annotations"][0].pop("speaker", None)
    sc = [{"voice": spk[names[0]]}]
else:
    pairs = [{"speaker": n, "voice": v} for n, v in spk.items()]
    sc = [pairs, {"speakers": pairs}, {"mode": "conversational", "speakers": pairs}]      # request shapes to try, in order
if isinstance(sc, list) and sc and isinstance(sc[0], dict) and "voice" in sc[0] and "speaker" not in sc[0]: sc = [sc]
body = {"model": cfg.get("model", "gemini-3.8-flash-tts"), "input": [{"type": "user_input", "content": content}],
        "response_format": {"type": "audio"}, "generation_config": {}}
d = None; t0 = time.time()
for shape in sc:
    body["generation_config"]["speech_config"] = shape
    for attempt in range(3):
        try:
            d = call("interactions", body); break
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:600]; print(f"API error {e.code}: {msg}")
            if e.code in (500, 503) and attempt < 2: time.sleep(20); continue
            if e.code == 400: break                                   # wrong request shape: try the next one
            sys.exit(2 if e.code == 429 else 1)
        except (TimeoutError, urllib.error.URLError, OSError) as e:
            print("network problem:", type(e).__name__); time.sleep(15)
    if d is not None: break
if d is None: sys.exit("no request shape was accepted")
audio = None
for st in d.get("steps", []):
    if st.get("type") == "model_output":
        for c in st.get("content", []):
            if c.get("type") == "audio" and c.get("data"): audio = c
if not audio:
    print("no audio in reply. keys:", list(d.keys()), json.dumps(d)[:500]); sys.exit(1)
raw = base64.b64decode(audio["data"])
if raw[:4] == b"RIFF": open(full, "wb").write(raw)
else:
    with wave.open(full, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw)
with wave.open(full) as w: dur = w.getnframes() / w.getframerate()
json.dump({"model": body["model"], "speakers": spk, "seconds": round(dur, 2), "lines": len(content), "took": round(time.time() - t0, 1)},
          open(os.path.join(OUT, "meta.json"), "w"), indent=1)
print(f"block voice: {dur:.1f} s for {len(content)} lines in one request -> {full}")
align()
