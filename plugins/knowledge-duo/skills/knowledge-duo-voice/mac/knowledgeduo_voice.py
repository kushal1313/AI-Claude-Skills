#!/usr/bin/env python3
"""knowledgeduo_voice.py - two-character Telugu voice with Google Gemini TTS (free tier), for KnowledgeDuo.

Based on the earlier gemini_voice.py (same request, retry and trimming code), with a
persona per character and support for hook variants.

  Whole episode:        python3 knowledgeduo_voice.py --episode episodes/ep001_india_jump
  Only some lines:      python3 knowledgeduo_voice.py --episode episodes/ep001_india_jump 2 8 1b
  Redo existing lines:  add --force
  Audition voices:      python3 knowledgeduo_voice.py --episode episodes/ep001_india_jump --audition 2

Key: export GEMINI_API_KEY=...  (only ever in your own Terminal).
DEFAULT ENGINE: when lines.json has "engine": "block", this hands over to gemini_block.py, which sends the
WHOLE script in ONE request (gemini-3.8-flash-tts, "speakers" + "styles" in lines.json) and writes
<episode>/voice_block/full.wav. The line-by-line code below is the fallback (older model, one request per line).
Reads <episode>/lines.json: every line has "id", "who", "text", "style" and optional "voice".
A variant line (lines.json -> "variants" -> X -> "lines" -> id -> {"voice_id": "1b", ...}) is
generated under its voice_id. Writes <episode>/voice/<id>.wav + durations.json, raw takes in voice_raw/.
The persona and default voice for each character come from characters.json beside this file.
"""
import os, sys, json, time, base64, wave, struct, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
def opt(k, d=None):
    if k in args:
        i = args.index(k); v = args[i + 1]; del args[i:i + 2]; return v
    return d
def flag(k):
    if k in args:
        args.remove(k); return True
    return False

EP = opt("--episode"); MODEL = opt("--model", "gemini-2.5-flash-preview-tts")
AUD = opt("--audition"); FORCE = flag("--force")
ONLY = [a for a in args if not a.startswith("--")]
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if not KEY:
    sys.exit("GEMINI_API_KEY is not set. Run:  source ~/.zshrc   (or export GEMINI_API_KEY=...)")
if not EP:
    sys.exit("usage: python3 knowledgeduo_voice.py --episode episodes/<ep> [--audition <line id>] [ids...]")

_cfg = json.load(open(os.path.join(EP, "lines.json"), encoding="utf-8"))
if _cfg.get("engine") == "block" and AUD is None:   # whole script in one request (see gemini_block.py): one voice per character, no drift
    os.execv(sys.executable, [sys.executable, os.path.join(HERE, "gemini_block.py"), "--episode", EP] + (["--force"] if FORCE else []))

CHARS = json.load(open(os.path.join(HERE, "characters.json"), encoding="utf-8"))["characters"]
RULES = ("Read the line below exactly as written. Telugu words are in Telugu script: say them with natural, "
         "everyday spoken Telugu pronunciation. Words in English letters are English: say them the way a young "
         "Telugu speaker says English words in conversation. A '…' is a short dramatic pause. "
         "Conversational and quick, like a real chat between two friends, not like a news reader. "
         "Do not add, skip, translate or explain any words.")
AUDITION = {"asker": ["Sadachbia", "Puck", "Achird", "Orus", "Fenrir", "Charon"],
            "knower": ["Kore", "Aoede", "Leda", "Zephyr", "Callirrhoe", "Autonoe"]}
URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}"

def tts(text, voice, persona, extra=""):
    prompt = persona + " " + RULES + (" Delivery for this line: " + extra if extra else "") + "\n\nLine:\n" + text
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    max429 = int(os.environ.get("PU_MAX_429", "8")); n429 = 0
    for attempt in range(8):
        req = urllib.request.Request(URL.format(m=MODEL, k=KEY), data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.load(r)
            part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
            return base64.b64decode(part["data"]), part.get("mimeType", "")
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:400]
            if e.code in (429, 500, 503):
                if e.code == 429 and "PerDay" in msg:
                    sys.exit("Gemini free-tier DAILY limit reached for this key. Lines already made are saved; "
                             "run again with another key or after the quota resets and it continues from where it stopped.")
                if e.code == 429:
                    n429 += 1
                    if n429 >= max429:
                        sys.exit("This key keeps getting 429 (quota used up). Lines already made are saved.")
                wait = 20 * (attempt + 1)
                print(f"  rate limit / busy ({e.code}), waiting {wait}s ..."); time.sleep(wait); continue
            sys.exit(f"Gemini API error {e.code}: {msg}")
        except (TimeoutError, ConnectionError, urllib.error.URLError, OSError) as e:
            wait = 15 * (attempt + 1)
            print(f"  network timeout ({type(e).__name__}), retrying in {wait}s ..."); time.sleep(wait); continue
        except (KeyError, IndexError):
            print("  no audio in reply, retrying ..."); time.sleep(5)
    sys.exit("Gave up after retries (free-tier daily limit reached?). Try again later.")

def rate_of(mime):
    for p in mime.split(";"):
        if p.strip().startswith("rate="):
            return int(p.split("=")[1])
    return 24000

def trim(pcm, sr, thr=700, pad=0.06, max_gap=0.45):
    s = list(struct.unpack(f"<{len(pcm) // 2}h", pcm))
    win = int(0.02 * sr); loud = [max((abs(v) for v in s[i:i + win]), default=0) >= thr for i in range(0, len(s), win)]
    if True not in loud:
        return s
    a = loud.index(True); b = len(loud) - 1 - loud[::-1].index(True)
    s = s[max(0, a * win - int(pad * sr)): min(len(s), (b + 1) * win + int(pad * sr))]
    out, quiet, keep = [], [], int(max_gap * sr)          # shorten very long pauses, keep the '…' beat
    for i in range(0, len(s), win):
        fr = s[i:i + win]
        if max((abs(v) for v in fr), default=0) >= thr:
            if quiet:
                if len(quiet) > keep:
                    quiet = quiet[:keep // 2] + quiet[-(keep - keep // 2):]
                out += quiet; quiet = []
            out += fr
        else:
            quiet += fr
    return out + quiet[:int(pad * sr)]

def save(path, samples, sr):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return len(samples) / sr

cfg = json.load(open(os.path.join(EP, "lines.json"), encoding="utf-8"))
lines = {l["id"]: dict(l) for l in cfg["lines"]}
base_ids = list(lines)
for vname, v in (cfg.get("variants") or {}).items():          # variant lines live under their voice_id
    for lid, patch in (v.get("lines") or {}).items():
        if "voice_id" in patch and "text" in patch:
            merged = dict(lines[lid]); merged.update(patch); merged["id"] = patch["voice_id"]
            lines[patch["voice_id"]] = merged

def who(ln):
    c = CHARS.get(ln.get("who", ""))
    if not c:
        sys.exit(f"line {ln['id']}: unknown speaker '{ln.get('who')}'")
    return c

if AUD is not None:
    ln = lines[AUD]; c = who(ln)
    for v in AUDITION.get(c["role"], AUDITION["asker"]):
        out = os.path.join(EP, "audition", f"{ln['who']}_{v}.wav")
        if os.path.exists(out) and not FORCE:
            print("exists", out); continue
        pcm, mime = tts(ln["text"], v, c["persona"], ln.get("style", "")); sr = rate_of(mime)
        print(f"{v:12s} {save(out, trim(pcm, sr), sr):.2f} s -> {out}")
        time.sleep(4)
    print("\nListen to the files in", os.path.join(EP, "audition"), "and tell Claude which voice you like.")
    sys.exit(0)

VO = os.path.join(EP, "voice"); RAW = os.path.join(EP, "voice_raw"); os.makedirs(VO, exist_ok=True)
dpath = os.path.join(VO, "durations.json")
durs = json.load(open(dpath)) if os.path.exists(dpath) else {}
todo = ONLY or base_ids                                        # variants only when asked for by id
for lid in todo:
    if lid not in lines:
        print("unknown line id", lid); continue
    ln = lines[lid]; c = who(ln)
    out = os.path.join(VO, f"{lid}.wav")
    if os.path.exists(out) and not FORCE:
        print("exists", out); continue
    voice = ln.get("voice") or c.get("voice") or cfg.get("gemini_voice", "Puck")
    pcm, mime = tts(ln["text"], voice, c["persona"], ln.get("style", "")); sr = rate_of(mime)
    s = trim(pcm, sr)
    save(os.path.join(RAW, f"{lid}_{int(time.time())}.wav"), s, sr)
    durs[lid] = round(save(out, s, sr), 3)
    json.dump(durs, open(dpath, "w"), indent=1)
    print(f"line {lid:4s} {durs[lid]:.2f} s  ({ln['who']} / {voice})")
    time.sleep(4)
print("done ->", VO)
