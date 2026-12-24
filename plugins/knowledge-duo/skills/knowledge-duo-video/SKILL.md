---
name: knowledge-duo-video
description: Draws the 2D two-character KnowledgeDuo video from an episode file (pinned title, scoreboard, cards, characters with moving mouths and arms, speaker-coloured captions, English subtitles), mixes voice, music and sound effects, and makes the cover. Use when the user asks to "make the video", "render the episode", "show me a preview", "make the cover", "change the look", or when the voice has just been approved.
---

# KnowledgeDuo — Video

Everything is drawn in code (2D, about 15 seconds to render a 40-second video), so it
runs in the cloud workspace. No Blender, no downloaded clips, images, logos or faces.

## Set-up (once per session)
```
pip install --break-system-packages cairocffi soundfile
```
Fonts (open licence) are bundled in `assets/fonts/`. Pillow must have raqm for Telugu
shaping: `python3 -c "from PIL import features; print(features.check('raqm'))"`.

## Commands
```
# silent, text-timed preview before any voice exists
python3 -I scripts/render_episode.py --ep <ep_dir> --out <ep>_animatic.mp4 --stills <ep_dir>/stills

# final: voice + soft music bed + small sound effects, -14 LUFS, and the cover
python3 -I scripts/render_episode.py --ep <ep_dir> --voice <levelled voice dir> \
    --out <ep>_final.mp4 --cover <ep>_cover.jpg --stills <ep_dir>/stills

# final from a one-take voice track (the default voice method): no cutting, lines are found inside the track
python3 -I scripts/render_episode.py --ep <ep_dir> --track <ep_dir>/voice_block/full.wav \
    [--align <ep_dir>/voice_block/align.json] --out <ep>_final.mp4 --cover <ep>_cover.jpg --stills <ep_dir>/stills

# a hook variant for a trial reel
python3 -I scripts/render_episode.py --ep <ep_dir> --voice <voice dir> --variant B --out <ep>_B.mp4 --cover <ep>_B_cover.jpg
```
`--music none` drops the bed; `--music <file.wav>` uses the user's own track (only music
they have the rights to). `--stills` writes one PNG per line at the moment its card shows:
look at these instead of guessing from the video.

## What is on screen (1080x1920)
| Area | What | Rule it serves |
|---|---|---|
| top line + label | progress line, chapter label, step count (2/5) | viewers see how far they are |
| yellow bar | pinned title | topic on screen from the first frame |
| two pills | scoreboard: REAL SCIENCE / IMAGINATION, or CONFIRMED / NOT CONFIRMED | facts kept apart from imagination and rumour |
| card stage | big number, drawn icon, versus card, or an illustrated scene of the place being talked about | each shot matches its line |
| characters | asker left, knower right; mouth follows the voice; eight expressions and five gestures, set per line or chosen automatically; they stand in front of the scene | a conversation with visible reactions |
| caption box | 2-4 words in the speaker's colour, one word highlighted | captions readable without sound |
| subtitle | English, wrapped to two lines | viewers from other states |
| bottom 300 px | always empty | Instagram's buttons never cover text |

Cards and English subtitles appear only when the voice reaches them (after the `…`), so
nothing gives an answer away early. See `../knowledge-duo-script/references/episode-format.md`
for card types, the icon list and `reveal`.

## Changing the look
- Character names, colours, hair, glasses, props, voices: `assets/characters.json`.
- A new icon: add a branch to `icon()` in `scripts/render_episode.py`, drawn with shapes.
- Layout numbers are in `render()`; keep everything above y = 1620.
After any change, render the stills and look at them before rendering the video.

## Checks before showing the user
1. Open 4-6 stills (first line, a number card, a versus card, the last line) and confirm
   text is not clipped, heads do not cover the card, and Telugu letters are joined
   correctly.
2. Run **knowledge-duo-review** through the `knowledge-duo-reviewer` agent.
3. Send the final mp4 and the cover. This is approval point 4. Say plainly that playback
   feel and lip timing were judged from frames, not watched.

## Upload size
Uploads through the user's Chrome are limited to 3.8 MB per file. The posted file must be
the approved full-quality file, so nothing is shrunk to fit. When you send the final
video, state its size and, if it is over 3.8 MB, say up front that Claude cannot upload
it at full quality and the user will need to pick the file at posting time. See the
stop-and-tell rule in **knowledge-duo-publish**.

## Where finished files are saved on the Mac
Save every finished video and cover for this channel in `~/knowledge-duo`, in one subfolder per video named after the episode id:
`~/knowledge-duo/<ep_id>/<ep>_instagram.mp4`, `<ep>_youtube.mp4`, `<ep>_cover.jpg`.
If the folder is not connected, ask for access to `~/knowledge-duo` once. Files over 25 MB go through the file store (send the file first, then commit by its file id). Working files (voice jobs, episode lines.json) stay in `~/knowledge-duo/_scripts/voice`; nothing for this channel goes into `~/kushal-yt`.

## Screen layout zones (1080x1920) - apply to every video
Decoded from a creator's safe-zone guide reel (@ekkobuild, read frame by frame on 23 Dec 2026)
and checked against episode 1, which broke three of these.

| Zone | Pixels | What goes there |
|---|---|---|
| Safe zone | x 130-950, y 240-1650 | Everything the viewer must read or see |
| Danger: top | y 0-240 | Nothing important (app header covers it) |
| Danger: bottom | y 1650-1920 | Nothing (username, caption, audio strip) |
| Danger: right edge | x 950-1080, lower half | Nothing (like, comment, share buttons) |
| Title / text hook | y 260-510 | The pinned title, big and short |
| Eyes | y 710-900 | The speaking character's eyes |
| Captions | y 820-1040 | Telugu line, English line right under it; directly below the face, not at the bottom |
| Pictures, cards, numbers | y 260-510 or y 1060-1600 | Cards and number blocks, inside x 130-950 |

Rules:
- The title never sits above y 240. Episode 1 had it at y 50-190, where the app header hides it.
- Captions sit just under the speaker's face so the eyes do not travel. Episode 1 had them at y 1350-1600.
- Number blocks, scoreboards and cards stay inside x 130-950. Episode 1's row ran edge to edge.
- Backgrounds, maps and scenery may fill the whole frame; only text and faces obey the zones.
- Before sending any video, draw these zones over 5 frames and look at them.

## Characters: always solid, never cut out of another video
The episode 1 characters were lifted from a finished video with a background remover, which
left arms and edges half-transparent and soft. Do not do that again. Characters are drawn
or rendered from their own source (the 2D rig in `render_episode.py`, or 3D models rendered
with a transparent background and full opacity), then placed on the scene. Check a close-up
of hands, hair and shoulders: no see-through areas, no halo, no blur that the scene behind
does not also have. Keep the same two characters in every episode (same faces, hair, clothes,
colours); a new look needs the user's yes.

## Same characters every episode
Before building characters, open `assets/reference/dasu_ref.jpg`, `vidya_ref.jpg` and `both_ref.jpg` and the `look` entries in `assets/characters.json`. Match them: build, hair, face, glasses, bindi, clothes, colours. After building, put a new still beside the reference picture and compare; send that side-by-side to the user for a yes before rendering the episode.
