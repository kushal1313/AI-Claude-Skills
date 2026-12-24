---
name: knowledge-duo-hook-lab
description: Writes and scores several opening hooks for a KnowledgeDuo video, prepares hook variants for Instagram trial reels, and reads the results to learn which hook types win. Use when the user asks for "hook options", "better hook", "test hooks", "trial reels", "A/B test this video", "which hook won", or when a script needs its first line chosen.
---

# KnowledgeDuo — Hook lab

One video, several openings. The body stays the same; only the first 3 seconds (line 1,
the pinned title, the cover) change. The lab picks the opening on paper, and trial reels
pick it for real once the account qualifies.

## 1. Write 5 hooks
Each from a **different family** in `../knowledge-duo-script/references/script-rules.md`
(impossible-question, number-gap, direct-you, local-stakes, contradiction, countdown).
Each hook is a full line 1 (text, English, style, highlight words) plus a matching pinned
title. Line 2 must still make sense after it; if not, patch line 2 in the same variant.

## 2. Score
```
python3 -I scripts/hookscore.py hooks.json
```
Five properties, 0-2 each: speed, gap, specific, viewer, clean. Below 6: rewrite. The
score separates weak hooks from workable ones; it does not predict the winner. Keep the
top 3 from different families: the best is the main cut, the other two go under
`variants` in `lines.json` (see `../knowledge-duo-script/references/episode-format.md`), each
with its own `voice_id` (`1b`, `1c`).

## 3. Trial reels (Instagram)
Facts checked on 23 Dec 2026; re-check Instagram's Help Center if they matter to a decision:
- Only non-followers see a trial reel and it stays off the profile until shared.
- Needs a public account with 200 followers (professional) or 1,000 (personal).
- Results appear after about 24 hours.
- No published daily cap; creators report about 5 a day in practice and blocks after
  going over. Instagram's head has said repeated copies of the same reel as trials will
  be cracked down on.

**Rules for this channel**
- Before 200 followers: no trials. Post the best hook, log its family in the tracker.
- What if videos: up to 3 trials on day 0, each a different family, with a different
  first line, pinned title and cover. At 24 hours, share the winner to everyone and post
  that cut on YouTube.
- Trending videos: post the main cut straight away, no trials.
- Never more than 3 trials a day; never the same file twice; never a variant that changes
  only the caption or hashtags.
- Every trial still needs the user's yes before it is posted.

**Making the variants**
```
python3 -I ../knowledge-duo-video/scripts/render_episode.py --ep <ep_dir> --voice <voice_dir> --variant B --out <ep>_B.mp4 --cover <ep>_B_cover.jpg
```
Voice: record only the variant ids (`voice episodes/<ep> 1b 1c`), one or two requests each.

## 4. Read the results
After 24 hours collect views, average watch time or skip rate if shown, shares and
comments for each variant (the user reads them from the app if the browser cannot), and
write them into the tracker with the winning family (**knowledge-duo-track**). Judge a family
on at least 5 videos before changing the script rules; one win proves nothing.
