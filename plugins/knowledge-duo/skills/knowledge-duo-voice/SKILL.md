---
name: knowledge-duo-voice
description: Generates and checks the two-character Gemini TTS voice for a KnowledgeDuo episode through the user's Mac runner (whole script in one request), finds each line inside the track, and prepares the preview for the user to approve by ear. Use when the user asks to "make the voice", "build the audio", "generate audio", "redo the voice", "change the voice", "the voice sounds wrong", or when a script has just been approved.
---

# KnowledgeDuo — Voice

The whole script is voiced in **one request** on the user's Mac with their own Gemini key,
so each character keeps one steady voice. **The audio cannot be heard here**: checks are
numbers only, and the user approves pronunciation and feel by ear (approval point 3).

## Engine (set in every lines.json)
```json
"engine": "block",
"model": "gemini-3.8-flash-tts",
"speakers": {"dasu": "te-in-advisor-8", "vidya": "te-in-training-6"},
"styles":   {"dasu": "curious, lively, friendly; relaxed everyday conversation",
             "vidya": "warm, friendly, confident; relaxed everyday conversation"}
```
Every line carries `"speaker"` equal to `"who"`, and optionally `"say"` (spoken text when it
differs from the caption). Voice ids come from Google's voice list (31 te-IN voices; a copy
of the list is written to `voice_block/voices.json`). Defaults live in
`../knowledge-duo-video/assets/characters.json` (`block_voice`, `block_style`).

## Rules that keep it steady and native (from the user's own tests)
1. One request for the whole script, one text block per line.
2. ONE short style note per character, the same on every line. The per-line `style` notes
   are for the old line-by-line fallback only.
3. The text is read word for word: never put directions in the text.
4. Telugu words in Telugu script; English words and names in English letters.
5. Numbers to be said in English are written as English words; Telugu numbers as Telugu words.
6. Pauses with `…`. Small sounds (`<laugh>`, `<sigh>`, `<short pause>`) are supported; use
   them rarely, because a misfire costs a whole new request.
7. At most 2 speakers.
8. **Avoid two lines in a row by the same character.** On 23 Dec 2026 the model voiced the
   line after such a pair with the other character's voice. Merge the pair into one line
   or put a short reaction between them. The script checker warns about this.

## Quota
About 10 requests per key per day on this model (shared with anything else that uses the same keys).
One video = 1 request, plus 1 per redo. A redo re-voices everything, so fix all the
wording first and redo once.

## Steps
0. Once per session: `pip install --break-system-packages soundfile cairocffi`.
1. **Only from an approved script** that passed **knowledge-duo-script-review**.
2. **Put `lines.json` on the Mac** at `~/knowledge-duo/_scripts/voice/episodes/<ep_id>/lines.json`.
3. **Drop a job** (one line of text) for the KnowledgeDuo runner:
   `~/knowledge-duo/_scripts/voice/jobs/<name>.job` containing `voice episodes/<ep_id>` (add `--force` to redo).
   The runner is started by the user with `cd ~/knowledge-duo/_scripts/voice && bash knowledgeduo_runner.sh`.
   If no log appears within two minutes, the runner is not running: ask the user to start it. Do not use
   any other channel's folder or runner; this one is self-contained.
   Never ask them to paste a key.
4. **Stage `voice_block/full.wav`** (and `align.json` if it was made) into the workspace.
5. **Find the lines and check the voices**:
   ```
   python3 -I ../knowledge-duo-video/scripts/render_episode.py --ep <ep_dir> \
       --track <ep_dir>/voice_block/full.wav [--align <ep_dir>/voice_block/align.json] --timings <ep_dir>/timings.json
   ```
   It prints each line's start, end, pause and pitch, and a WARNING if a line sounds like
   the other character's voice. If it warns: either swap `who`/`speaker` on those lines
   when the words still suit the other character (free), or fix the script and redo (1 request).
6. **Send the user two files**: the voice alone (levelled copy of `full.wav`) and the
   video rendered with it, so they can judge the voice and the sync in one pass.

## Fallback
`knowledgeduo_voice.py` without `"engine": "block"` is the old line-by-line method (one request
per line, older model, voices can drift). Use it only if the block model is unavailable.

## Guardrails
- Never type, echo or ask for an API key.
- Do not edit a runner while it is running; replace it by renaming a new file over it.
- Mac copies of the runner and voice scripts are in `mac/` in this skill, for reinstalling.

## Instagram and YouTube versions (follow vs subscribe)
When a line says "follow" or "subscribe", put the two wordings in `variants.ig.lines.<id>` and `variants.yt.lines.<id>` of lines.json (`text`, `en`, `hl`). The voice is one take per request, so each version needs its own request: write a flattened lines.json for each into `renders/<ep>_ig` and `renders/<ep>_yt` on the Mac, run one `voice` job for each, then render with `--variant ig --track <ig full.wav>` and `--variant yt --track <yt full.wav>`. If the line finder puts a boundary in the wrong place, write `align_fixed.json` with `"lock": true` on every line (and an optional `"pause": [start, end]`) and pass it with `--align`.

## Same voices every episode
The channel's voices are locked in `characters.json` (`voice_engine.model`, each character's `block_voice` and `block_style`): Dasu `te-in-advisor-8`, Vidya `te-in-training-6`, model `gemini-3.8-flash-tts`. Copy them into every episode's `lines.json` unchanged. Before dropping a voice job, run the script checker; it fails the episode if any of the three differ. Never switch voice, model or style to fix a bad take: re-record with the same settings and tell the user if it still sounds wrong.
