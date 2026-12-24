#!/usr/bin/env python3
"""check_script.py - mechanical checks for a KnowledgeDuo episode (lines.json).

  python3 -I check_script.py <episode_dir>/lines.json [--durations <voice>/durations.json]
        [--characters <characters.json>] [--variant B]

Checks every line and the whole script against the channel rules (see ../references/rules.md):
letters (English words in English letters), numbers written as spoken, one idea per line,
the open-loop chain (every answer opens the next question; no stretch over 5 s with nothing
open), speaker roles, hook length, fact tags, sources, subtitles that would reveal an
answer early, safety words, and total length. Prints ERROR / WARN / INFO and ends with
PASS or NEEDS FIXES (any ERROR). It cannot judge meaning or how natural the Telugu sounds:
the reviewer still back-translates every line.
"""
import argparse, json, os, re, sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DEF_CHARS = os.path.join(HERE, "..", "..", "knowledge-duo-video", "assets", "characters.json")
ENG_IN_TE = ["ఫాలో", "సబ్‌స్క్రైబ్", "సబ్స్క్రైబ్", "కామెంట్", "లైక్", "షేర్", "వీడియో", "రీల్", "ఛానల్", "జంప్",
             "డేంజర్", "ట్రాఫిక్", "రాకెట్", "సిటీ", "స్పేస్", "ఫ్యాక్టరీ", "జాబ్", "జాబ్స్", "సైన్స్", "ఎర్త్", "ప్లానెట్",
             "ఫోన్", "ఇంటర్నెట్", "కంపెనీ", "టెస్ట్", "రికార్డ్", "వరల్డ్", "ఇండియా", "ఇంగ్లాండ్", "జీరో", "పాయింట్",
             "పర్సెంట్", "మిలియన్", "బిలియన్", "సెకండ్", "మినిట్", "స్పీడ్", "పవర్", "గ్రావిటీ", "ఆక్సిజన్", "రోబోట్", "ఏఐ",
             "కన్ఫర్మ్", "అప్డేట్", "ట్రెండింగ్", "లాంచ్", "మిషన్", "శాటిలైట్", "ఎయిర్‌పోర్ట్", "టికెట్", "స్టేషన్"]
ENG_SOFT = ["సినిమా", "బస్సు", "కారు", "రైలు", "టీ"]
DENY = ["marvel", "avengers", "disney", "netflix", "pixar", "batman", "spiderman", "spider-man", "iron man",
        "doraemon", "pokemon", "pokémon", "bahubali", "baahubali", "pushpa", "rrr ", "kgf", "ipl "]
GREET = ["hello", "hi ", "hey ", "welcome", "నమస్కారం", "నమస్తే", "హాయ్", "హలో", "ఈ రోజు", "ఈరోజు", "ఈ video", "friends"]
PROMISE = re.compile(r"(ప్రతి\s*\S*\s*(రోజు|వారం|week|day)|every\s+\w*\s*(day|week))", re.I)
VIEWER = ["మీ", "మీరు", "మీకు", "నువ్వు", "నీ", "మన", "మనం"]
CPS, GAP = 13.5, 0.22


def est(text):
    return len(re.sub(r"\s", "", text)) / CPS + 0.38 * text.count("…") + 0.25


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lines_json"); ap.add_argument("--durations"); ap.add_argument("--variant")
    ap.add_argument("--characters", default=DEF_CHARS)
    a = ap.parse_args()
    ep = json.load(open(a.lines_json, encoding="utf-8"))
    if a.variant:
        v = ep.get("variants", {}).get(a.variant) or sys.exit(f"variant {a.variant} not found")
        ep.update({k: v[k] for k in ("title", "title_en") if k in v})
        by = {l["id"]: l for l in ep["lines"]}
        for lid, patch in v.get("lines", {}).items():
            by[lid].update(patch)
    chars = json.load(open(a.characters, encoding="utf-8"))["characters"]
    asker = next(k for k, c in chars.items() if c["role"] == "asker")
    knower = next(k for k, c in chars.items() if c["role"] == "knower")
    durs = json.load(open(a.durations)) if a.durations and os.path.exists(a.durations) else {}
    fmt = ep.get("format", "whatif")
    L = ep["lines"]
    F = []

    def add(sev, where, msg):
        F.append((sev, str(where), msg))

    if not ep.get("title"):
        add("ERROR", "episode", "No pinned title. The topic must be on screen from the first frame.")
    elif len(ep["title"]) > 34:
        add("WARN", "episode", f"Title is {len(ep['title'])} characters; keep it under about 34 so it stays large.")

    # ---- per line
    for l in L:
        i, t, st, en = l["id"], l.get("text", ""), l.get("style", ""), l.get("en", "")
        low = t.lower()
        if l.get("who") not in chars:
            add("ERROR", i, f"Unknown speaker '{l.get('who')}'. Use one of: {', '.join(chars)}.")
        if not en.strip():
            add("ERROR", i, "No English line ('en'). It is the on-screen subtitle and the user's meaning check.")
        if not st.strip():
            add("WARN", i, "No style note. Every line needs a delivery direction for the voice.")
        for w in ENG_IN_TE:
            if w in t:
                add("ERROR", i, f"English word written in Telugu script: '{w}'. Write it in English letters.")
        for w in ENG_SOFT:
            if w in t:
                add("INFO", i, f"'{w}' is in Telugu script; fine if you want the Telugu sound.")
        if re.search(r"\d", t):
            add("WARN", i, "Digits in the spoken text. Write numbers the way they should be said (Telugu words in Telugu script, English numbers in English letters); keep digits for the card.")
        for w in DENY:
            if w in low or w in en.lower() or w in json.dumps(l.get("card", {})).lower():
                add("ERROR", i, f"Possible film / brand / character reference: '{w.strip()}'.")
        words = len(t.split())
        ends = len(re.findall(r"[.!?](?!\.)", t.replace("…", "")))
        if words > 12:
            add("WARN", i, f"Long line ({words} words). One idea per line; split it.")
        if ends > 2:
            add("WARN", i, f"{ends} sentences in one line. One idea per line.")
        if t.count("…") != en.count("…"):
            add("WARN", i, "The pause '…' is not at the same place in 'en' as in the Telugu line, so the English subtitle could show the answer before the voice says it.")
        c = l.get("card") or {}
        if c.get("type") == "big" and "…" in t and c.get("reveal") == "start":
            head = t.split("…")[0]
            if not re.search(r"[A-Za-z\u0c00-\u0c7f]", head) or len(head.split()) > 4:
                add("INFO", i, "Card shows at the start of a line that has a pause. Make sure the card's number is said BEFORE the pause, or drop reveal:start.")
        if PROMISE.search(t):
            add("WARN", i, "Public promise (a schedule). Confirm with the user before recording.")
        if re.search(r"\b(subscribe|follow)\b", low):
            _v = ep.get("variants", {}) if isinstance(ep, dict) else {}
            _ig = _v.get("ig", {}).get("lines", {}).get(str(l.get("id")), {}).get("text", "").lower()
            _yt = _v.get("yt", {}).get("lines", {}).get(str(l.get("id")), {}).get("text", "").lower()
            if not ("follow" in _ig and "subscribe" not in _ig and "subscribe" in _yt and "follow" not in _yt):
                add("ERROR", i, "Says 'subscribe' or 'follow' without both platform versions. Add variants.ig (follow only) and variants.yt (subscribe only) for this line.")
        if l.get("tag") and l["tag"] not in ("real", "imagination", "confirmed", "unconfirmed", "rumour"):
            add("ERROR", i, f"Unknown tag '{l['tag']}'.")

    # ---- structure
    first = L[0]
    if first.get("who") != asker:
        add("WARN", first["id"], f"Line 1 should belong to the asker ({chars[asker]['name']}): the viewer's question opens the video.")
    fd = durs.get(first["id"], est(first["text"]))
    if fd > 3.2:
        add("WARN", first["id"], f"Hook is {fd:.1f} s. The question or claim should land within about 3 s (the pinned title covers second 1).")
    if any(first["text"].lower().strip().startswith(g) for g in GREET):
        add("ERROR", first["id"], "Opens with a greeting or 'today'. Start with the question itself.")
    if not re.search(r"[?…]|\d", first["text"]):
        add("WARN", first["id"], "Hook has no question, pause or number. Use an impossible question or a number gap.")
    if not L[-1]["text"].strip().endswith("?"):
        add("WARN", L[-1]["id"], "Does not end on an open question for the comments.")
    run_q, run_s, prev = 0, 0, None
    for l in L:
        run_q = 0 if "?" in l["text"] else run_q + 1
        if run_q == 4:
            add("WARN", l["id"], "Four lines in a row without a question. Let the asker react.")
        run_s = run_s + 1 if l.get("who") == prev else 1
        prev = l.get("who")
        if run_s == 3:
            add("WARN", l["id"], "Same speaker three lines in a row. It is a conversation: alternate.")
    if not any(any(v in l["text"].split() or l["text"].startswith(v) for v in VIEWER) for l in L):
        add("INFO", "episode", "No line talks to the viewer ('మీరు', 'మీ', 'నువ్వు').")
    joke = chars[asker].get("running_joke", "")
    if "chai" in joke.lower() and not any("chai" in l["text"].lower() for l in L):
        add("INFO", "episode", "Running joke missing (the asker's chai).")

    # ---- loop chain
    t, open_loops, dry, first_open, closed_first = 0.12, [], 0.0, None, False
    for n, l in enumerate(L):
        d = durs.get(l["id"], est(l["text"]))
        cl = (l.get("closes") or "").strip()
        if cl:
            if first_open and cl == first_open:
                closed_first = True
            open_loops = [o for o in open_loops if o != cl] if cl in open_loops else open_loops[1:]
        op = (l.get("opens") or "").strip()
        if op:
            open_loops.append(op)
            if first_open is None:
                first_open = op
        last = n >= len(L) - 2
        if l.get("who") == knower and not op and not last and not open_loops:
            add("WARN", l["id"], "Answer ends flat: it closes a question but opens nothing. Add a 'but…' or a new fact that raises the next question.")
        if open_loops or last:
            dry = 0.0
        else:
            dry += d + GAP
            if dry > 5.0:
                add("ERROR", l["id"], f"About {dry:.0f} s with no open question. Viewers leave here: open a loop.")
                dry = 0.0
        t += d + GAP
    if first_open is None:
        add("ERROR", "episode", "No line has 'opens'. Fill in the loop chain (what each line makes the viewer wonder).")
    elif not closed_first:
        add("WARN", "episode", f"The first question ('{first_open}') is never closed. Pay it off before the end.")

    # ---- facts
    tags = [l.get("tag", "") for l in L]
    if fmt == "whatif":
        if "real" not in tags:
            add("ERROR", "episode", "No line is tagged 'real'. Say what is real science.")
        if "imagination" not in tags:
            add("ERROR", "episode", "No line is tagged 'imagination'. Say what is imagined.")
    else:
        if "confirmed" not in tags:
            add("ERROR", "episode", "Trending episode with no 'confirmed' line.")
        for l in L:
            if re.search(r"(అంచనా|రావొచ్చు|అంటున్నారు|rumou?r|expected|estimate)", l["text"] + l.get("en", ""), re.I) and l.get("tag") not in ("unconfirmed", "rumour"):
                add("WARN", l["id"], "Sounds like an estimate or rumour but is not tagged 'unconfirmed'.")
    src = ep.get("sources", [])
    hosts = {urlparse(s.get("url", "")).netloc.replace("www.", "") for s in src if s.get("url")}
    if len(hosts) < 2:
        add("ERROR", "episode", f"{len(hosts)} source site(s) with links. Every episode needs at least 2 reliable sources.")
    for s in src:
        if s.get("url") and not s.get("date"):
            add("WARN", "episode", f"Source without a date: {s.get('url')}")

    # ---- length
    total = sum(durs.get(l["id"], est(l["text"])) for l in L) + GAP * (len(L) - 1) + 1.2
    lo, hi = (30, 50) if fmt == "whatif" else (25, 45)
    add("WARN" if not (lo - 3 <= total <= hi + 3) else "INFO", "episode",
        f"Length {total:.1f} s ({'measured' if durs else 'estimated'}) vs {lo}-{hi} s target for '{fmt}'.")
    if ep.get("engine") == "block":
        add("INFO", "episode", "Voice requests needed: 1 (whole script in one request).")
        for x, y in zip(L, L[1:]):
            if x.get("who") == y.get("who"):
                add("WARN", y["id"], f"Lines {x['id']} and {y['id']} are both by {x.get('who')}. The one-request voice model has swapped the two voices after same-speaker lines in a row: merge them into one line, or put a short reaction from the other character between them.")
        if len(set(l.get("who") for l in L)) > 2:
            add("ERROR", "episode", "More than 2 speakers; the one-request voice takes at most 2.")
        for k in ("speakers", "styles"):
            if not ep.get(k):
                add("ERROR", "episode", f"engine is 'block' but '{k}' is missing in lines.json.")
        full = json.load(open(a.characters, encoding="utf-8"))
        want_model = (full.get("voice_engine") or {}).get("model")
        if want_model and ep.get("model") != want_model:
            add("ERROR", "episode", f"Voice model is '{ep.get('model')}' but the channel's locked model is '{want_model}' (characters.json). Every episode must use the same voice.")
        for name, c in chars.items():
            if c.get("block_voice") and (ep.get("speakers") or {}).get(name) != c["block_voice"]:
                add("ERROR", "episode", f"Voice for {name} is '{(ep.get('speakers') or {}).get(name)}' but the channel's locked voice is '{c['block_voice']}' (characters.json).")
            if c.get("block_style") and (ep.get("styles") or {}).get(name) != c["block_style"]:
                add("ERROR", "episode", f"Voice style for {name} differs from the locked style in characters.json; a different style changes how the character sounds.")
        for l in L:
            if l.get("speaker") != l.get("who"):
                add("ERROR", l["id"], "'speaker' must equal 'who' (the voice script reads 'speaker', the video reads 'who').")
            if re.search(r"[\(\[][^)\]]*[\)\]]", l.get("say") or l["text"]):
                add("WARN", l["id"], "Brackets in the spoken text: the voice reads every word, so directions must not be in the text.")
    else:
        add("INFO", "episode", f"Voice requests needed: {len(L)} (one per line).")

    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    F.sort(key=lambda f: order[f[0]])
    print(f"Script check: {a.lines_json}  (format: {fmt}{', variant ' + a.variant if a.variant else ''})")
    for sev, w, msg in F:
        print(f"  {sev:5s} [{w}] {msg}")
    e = sum(1 for f in F if f[0] == "ERROR"); wn = sum(1 for f in F if f[0] == "WARN")
    print(f"\n{e} errors, {wn} warnings.  Mechanical result: {'NEEDS FIXES' if e else 'PASS (now do the judgment review)'}")
    sys.exit(1 if e else 0)


if __name__ == "__main__":
    main()
