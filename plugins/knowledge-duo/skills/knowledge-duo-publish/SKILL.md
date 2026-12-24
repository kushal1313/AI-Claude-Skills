---
name: knowledge-duo-publish
description: Drafts the title, caption, hashtags and cover for an approved KnowledgeDuo video and, only after the user's clear yes, posts it as an Instagram Reel and a YouTube Short (and as trial reels when asked). Use when the user says "post it", "upload the video", "publish", "draft the caption", or "post the trial reels".
---

# KnowledgeDuo — Publish

**Draft first, post only after a clear yes in the conversation.** A yes to the video is
not a yes to posting unless the user says "post it". A yes for one platform or one
variant covers only that one.

## Accounts
The channel's Instagram handle and YouTube channel are recorded in
`references/accounts.md`. If that file still says "not set", ask the user for both once,
write them in, and confirm in the browser that the active account is the KnowledgeDuo one
before every post: the user's browser may also be signed in to other channels, and
posting to the wrong channel cannot be undone quietly. For trial reels the Instagram
account must be public and professional (creator), with 200 followers.

## Draft (show all of it to the user)
- **YouTube title**: Telugu hook + key English words + `#shorts`, under 70 characters.
- **YouTube description** (plain English, no emojis): one-line summary, the open question
  from the last line, "Sources:" with the links from `lines.json`, 3-5 hashtags.
- **Instagram caption**: the hook in Tenglish, 2-3 short lines of what the video answers,
  the same open question, "Follow for a new What if every week" style line, a
  "Real science vs imagination" note when our own estimate is used, then hashtags
  (#Telugu #TeluguFacts #TeluguShorts + 3-5 topical).
- **Pinned comment**: the open question again, or "Comment <WORD> for part 2" only if a
  part 2 will really be made. Never promise a DM unless the user has a way to send it.
- **Cover**: the `--cover` image from knowledge-duo-video.
- Title and cover are checked as a pair: they must not repeat the same words, and both
  must be readable in the small grid view.

## Stop-and-tell rule (the user's standing instruction)
**If anything would make the posted video differ from the one the user approved, do not
upload. Stop, tell the user what the problem is, and wait.** Never work around it and
never decide on the user's behalf that "slightly worse" is acceptable. This covers, at
least:
- the file being too large for the upload tool, so it would need a smaller size,
  lower resolution or lower bitrate;
- any re-encode, crop, trim, speed change or audio change made only to get it uploaded;
- a cover, caption, title or setting that cannot be applied as approved;
- an upload, processing or account error part-way through (leave it as a draft, do not
  publish a partial or retried version without telling the user);
- any platform option the user has not chosen (for example an AI label or audience
  setting): ask instead of picking.
When reporting, say what the limit is, what the posted result would lose, and the
options (usually: the user uploads the full-quality file from
`~/knowledge-duo/<ep_id>/` and Claude fills in the text and settings).
Episode 1 was posted from a 720p, 0.47 Mbps copy of a 1080p, 4.9 Mbps original and
looked visibly soft; that must not happen again.

## Prepare the file
The posted file must be the approved file: 1080x1920, same bitrate, no re-encode.
1. Check the size of `<ep>_instagram.mp4` and `<ep>_youtube.mp4`.
2. If a file is under 3.8 MB (the browser upload tool's per-file limit), upload it as it
   is. Copy the file and cover into the session's start folder so the upload tool
   accepts them.
3. If a file is over 3.8 MB, **do not shrink it and do not upload.** Apply the
   stop-and-tell rule. `scripts/compress_for_upload.py` may be run only after the user
   has seen a side-by-side still of original vs compressed and said yes to posting the
   compressed copy for that episode; a yes for one episode does not carry over.

## Post (after the yes)
Uploading needs a file picker, so use the user's Chrome (`mcp__claude-in-chrome__*`),
where they are signed in. Load the tools in one ToolSearch call and work in a new tab.
- **Instagram**: Create → Post, upload to the hidden file input (do not click "Select
  from computer"), aspect **Original**, set the cover, type the caption and verify it,
  Share, then confirm it appears on the profile's Reels tab.
- **Trial reel**: the Trial switch may not be offered in the browser. Check the share
  screen; if it is missing, send the file to the user to post from the phone app with
  Trial on, and do not post it as a normal reel instead.
- **YouTube**: Studio upload, title, description, thumbnail, **"No, it's not made for
  kids"**, Public, Publish. Copy the Shorts link.
- Do not complete any "verify you are human" step, password or code; hand those to the user.

## After posting
Report the live links, then update the tracker (**knowledge-duo-track**): status Posted, links,
hook family, variants. Reply to comments only on the platform where they were made, and
only with text the user has approved.

## Which file goes where
Upload `<ep>_instagram.mp4` (says "follow") to Instagram and `<ep>_youtube.mp4` (says "subscribe") to YouTube. Before uploading, confirm the file name matches the platform; never post one platform's file to the other.

## Where finished files are saved on the Mac
Save every finished video and cover for this channel in `~/knowledge-duo`, in one subfolder per video named after the episode id:
`~/knowledge-duo/<ep_id>/<ep>_instagram.mp4`, `<ep>_youtube.mp4`, `<ep>_cover.jpg`.
If the folder is not connected, ask for access to `~/knowledge-duo` once. Files over 25 MB go through the file store (send the file first, then commit by its file id). Working files (voice jobs, episode lines.json) stay in `~/knowledge-duo/_scripts/voice`; nothing for this channel goes into `~/kushal-yt`.

## Account check (do this first, every time)
Read `references/accounts.md`. Use Claude in Chrome with the KnowledgeDuo Chrome profile, never the built-in browser.
Run the hard check there before any upload; if the signed-in account is not KnowledgeDuo, stop and post nothing.
