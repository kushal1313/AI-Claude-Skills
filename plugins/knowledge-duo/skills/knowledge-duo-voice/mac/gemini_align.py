#!/usr/bin/env python3
"""gemini_align.py - ask a Gemini text model WHEN each line is spoken in voice_block/full.wav.

  python3 gemini_align.py --episode renders/<ep> [--force]
Writes <ep>/voice_block/align.json: [{"id": "1a", "start": 0.4, "end": 2.9}, ...] (seconds, approximate).
split_block.py snaps these to the real silences. Stdlib only; the key is sent in a header and never printed."""
import base64, json, os, sys, urllib.request, urllib.error
a = sys.argv[1:]; EP = a[a.index("--episode") + 1]; FORCE = "--force" in a
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not KEY: sys.exit("GEMINI_API_KEY is not set")
OUT = os.path.join(EP, "voice_block"); full = os.path.join(OUT, "full.wav"); ap = os.path.join(OUT, "align.json")
if not os.path.exists(full): sys.exit("no full.wav yet")
if os.path.exists(ap) and not FORCE: print("exists", ap); sys.exit(0)
cfg = json.load(open(os.path.join(EP, "lines.json"), encoding="utf-8"))
lines = [{"id": l["id"], "speaker": l.get("speaker", ""), "text": l.get("say") or l["text"]} for l in cfg["lines"]]
prompt = ("This audio is a Telugu + English dialogue. It contains exactly these lines, in this order:\n"
          + json.dumps(lines, ensure_ascii=False, indent=0)
          + "\nListen carefully and return ONLY a JSON array with one object per line, in the same order: "
            '{"id": "<id>", "start": <seconds>, "end": <seconds>}. Use seconds from the start of the audio with one decimal. '
            "start is when the first word of that line begins; end is when its last word ends. Times must increase.")
body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/wav", "data": base64.b64encode(open(full, "rb").read()).decode()}},
                                {"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
for model in cfg.get("align_models", ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash"]):
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 data=json.dumps(body).encode(), headers={"x-goog-api-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r: d = json.load(r)
        txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
        arr = json.loads(txt[txt.index("["):txt.rindex("]") + 1])
        assert len(arr) == len(lines) and all("start" in x and "end" in x for x in arr), "wrong shape"
        json.dump({"model": model, "lines": arr}, open(ap, "w"), indent=1); print(f"aligned {len(arr)} lines with {model} -> {ap}"); sys.exit(0)
    except urllib.error.HTTPError as e: print(f"{model}: API error {e.code}: {e.read().decode()[:240]}")
    except Exception as e: print(f"{model}: {type(e).__name__}: {str(e)[:200]}")
sys.exit("alignment failed on every model")
