---
name: knowledge-duo-run
description: Runs one full KnowledgeDuo episode end to end (topic, research, script, hooks, voice, 2D video, review, publish, tracker), stopping at each of the user's approval points. Use when the user says "next video", "make today's video", "run an episode", "do a What if", "cover this trending topic", or asks what to post next on KnowledgeDuo.
---

# KnowledgeDuo — Full episode run

Orchestrate one episode from topic to posted Short + Reel. Load each named skill when its
stage begins. KnowledgeDuo is its own channel: its own
name, look and characters (Dasu asks, Vidya answers). Never reuse characters from another channel.

## Approval points (never skip one)
1. **Topic** → 2. **Script** → 3. **Voice** (the user approves by listening; say plainly
that the audio cannot be heard here) → 4. **Final video** → 5. **Posting** (never post
without a clear yes in the conversation).
Outside these five, do not stop to ask: decide, say what was decided, and carry on.

## Stages
1. **Topic.** Trending: **knowledge-duo-trend-finder** (top 3 that are really trending, with
   sources). What if: suggest 3 ideas or take the user's. GATE 1.
2. **Research.** **knowledge-duo-research**: at least 2 reliable sources with links and dates,
   every claim marked confirmed / unconfirmed / our estimate.
3. **Script.** **knowledge-duo-script** writes `lines.json`; **knowledge-duo-hook-lab** writes 5 hooks
   and keeps the top 3; then **knowledge-duo-script-review** as a fresh reviewer (the
   `knowledge-duo-reviewer` agent). Fix what it finds, then show the script table with English
   meanings. GATE 2.
4. **Animatic (optional, free).** **knowledge-duo-video** without voice: a silent, text-timed
   render to check cards and layout before any voice quota is spent.
5. **Voice.** **knowledge-duo-voice**: drop the job for the Mac runner, level, send the preview
   track. GATE 3 (by ear).
6. **Video.** **knowledge-duo-video** with the approved voice: final mp4 + cover.
7. **Independent review.** **knowledge-duo-review** through the `knowledge-duo-reviewer` agent. Fix
   anything it fails. Then send the final. GATE 4.
8. **Publish.** **knowledge-duo-publish**: draft title, caption, hashtags, cover; GATE 5; post to
   Instagram and YouTube; trial reels only when the account qualifies.
9. **Track.** **knowledge-duo-track**: add or update the row in the Google Sheet (topic, sources,
   hook family, status, links, views).

## Where things live
- Cloud workspace (drawing, mixing, checks): `/home/claude/knowledgeduo/<ep_id>/`.
- The user's Mac (voice only): `~/knowledge-duo/_scripts/voice/episodes/<ep_id>/`, jobs in
  `~/knowledge-duo/_scripts/voice/jobs/`. Reach it through the device bridge; if no folder is
  connected, request `~/knowledge-duo`.
- Characters: `knowledge-duo-video/assets/characters.json` (a copy sits beside the Mac voice
  script; keep the two the same).

## Speed targets
- What if: same day. Trending: topic to final video in under 3 hours of work, because a
  trend dies fast. Rendering takes well under a minute; the voice quota is the real limit
  (about a dozen requests per key per day, resetting around 1:30 pm IST, shared with
  anything else that uses the same keys). Count requests before starting: one per line, plus one or two per
  hook variant.

## Rules that apply at every stage
- The Gemini API key is typed only in the user's Terminal. Never ask for it in chat.
- No copied clips, logos, film posters, or real people's faces or voices. No made-up quotes.
- Say plainly what could not be checked (pronunciation, how the Telugu sounds, playback feel).
- If a stage fails twice, stop and tell the user what happened instead of retrying blind.

## Always two versions: Instagram and YouTube
Every episode is delivered as two videos, `<ep>_instagram.mp4` and `<ep>_youtube.mp4`. The user posts to both platforms.
- Script: any line that asks for a follow or subscribe carries both wordings in `variants.ig` ("follow చేయండి") and `variants.yt` ("subscribe చేయండి"). See knowledge-duo-script.
- Voice: one request per version (2 requests per episode) when the wording differs. If no line differs between platforms, record once and use the same track for both.
- Video: render once with `--variant ig` and once with `--variant yt`, each with its own voice track.
- Review and approval gates apply to both files. Tell the user the voice request count before recording.
- Publish: the Instagram file goes to Instagram only, the YouTube file to YouTube only.

## Where finished files are saved on the Mac
Save every finished video and cover for this channel in `~/knowledge-duo`, in one subfolder per video named after the episode id:
`~/knowledge-duo/<ep_id>/<ep>_instagram.mp4`, `<ep>_youtube.mp4`, `<ep>_cover.jpg`.
If the folder is not connected, ask for access to `~/knowledge-duo` once. Files over 25 MB go through the file store (send the file first, then commit by its file id). Working files (voice jobs, episode lines.json) stay in `~/knowledge-duo/_scripts/voice`; nothing for this channel goes into `~/kushal-yt`.

## Stop and tell (applies at every stage)
If a tool limit, error or missing option would make the result different from what the
user approved (lower video quality, a changed cut, a missing cover, a setting the user
did not choose), do not go ahead and do not work around it. Stop, say what the problem
is and what it would cost, give the options, and wait for the user. This applies above
all to posting: never upload a shrunk or re-encoded copy; see **knowledge-duo-publish**.
