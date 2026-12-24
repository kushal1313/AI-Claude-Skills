---
name: knowledge-duo-review
description: Independently checks a KnowledgeDuo episode's voice and final video before the user sees it or it is posted, and returns a pass/fail list with exact fixes. Use when asked to "review the video", "check the audio", "is it ready to post", or as the last gate before the final video is shown and before publishing.
---

# KnowledgeDuo — Review

An independent gate for the **voice** and the **final video**. Run it as a fresh reviewer
that did not make the work (the `knowledge-duo-reviewer` agent). This skill changes no files:
fixes go back through knowledge-duo-voice / knowledge-duo-video / knowledge-duo-script.

**Say plainly that audio cannot be heard and playback cannot be watched here.** The
tools measure the signal and sample frames; the user confirms pronunciation and feel.

## Audio
```
python3 -I scripts/review_audio.py --dir <voice_dir> --ids 1,2,...,12 --lines <ep_dir>/lines.json
```
Flags uneven loudness, shrill lines, long gaps (cut-offs) and rushed lines. Then check:
- English words and names are in English letters in `lines.json`; numbers are spoken words.
- Lines with `…` have a real pause (a gap is expected there; no gap means it was rushed).
- The two characters are clearly apart in pitch (level_voice.py reports this).
- Each style note fits its moment (hook quick; number deadpan; twist lower and slower).

## Video
```
python3 -I scripts/review_video.py <final.mp4> --sheet /home/claude/knowledgeduo/<ep>/review_sheet.jpg
```
Reports duration, loudness (target about -14 LUFS), black frames, anything drawn in the
bottom 300 px, and writes a contact sheet. Then look at the sheet and the per-line stills:
- **First frame**: pinned title readable, both characters visible, first card present.
- **Card matches its line** at every line.
- **No early reveal**: at each `…` line, the card and the English subtitle do not show
  the answer before the pause ends. Extract a frame just before the reveal time in
  `<out>_timing.json` to check (`ffmpeg -ss <t> -i final.mp4 -frames:v 1 f.png`).
- **Scoreboard** counts match the tags; real and imagined (or confirmed and unconfirmed)
  are not swapped.
- **Captions**: inside the frame, above the bottom 300 px, Telugu letters joined correctly,
  one highlighted word.
- **Nothing borrowed**: no logos, faces, film or brand art; company names are plain text.
- **Cover**: title readable at small size, key text in the middle third.
- **Facts**: every number on a card matches `sources` in `lines.json`.

## Report
A tight list, most important first: what is wrong → where (line id or time) → the fix.
End with **PASS** (ready for the user) or **NEEDS FIXES**, then one line listing what
only the user can confirm (pronunciation, how the voices sound together, pacing).

## Upload-copy check
If any file other than the approved master is about to be uploaded, FAIL the review:
the posted file must match the master's resolution (1080x1920) and bitrate. Report the
size of each master and flag any over 3.8 MB as "user must upload this one".

## Layout-zone and character check
Overlay the zones from **knowledge-duo-video** ("Screen layout zones") on at least 5 frames.
FAIL if the title is above y 240, captions are below y 1040 or outside x 130-950, any text or
number block crosses x 130 or x 950, or anything readable is in y 1650-1920. FAIL if a
close-up shows a character with see-through or blurred edges, or if the characters differ
from the previous episode.

