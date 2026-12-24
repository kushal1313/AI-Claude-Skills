---
name: knowledge-duo-track
description: Keeps the KnowledgeDuo tracker (a Google Sheet) up to date with each episode's topic, sources, hook family, status, links and views, and runs the weekly and monthly learning checks (which hooks and topics beat the channel's usual views, where viewers leave). Use when the user asks to "update the tracker", "log this video", "how are the videos doing", "which hook is winning", "audit the channel", or after any episode changes status.
---

# KnowledgeDuo — Track and learn

## The tracker
A Google Sheet named **"KnowledgeDuo - Tracker"** in the user's own Google Drive. On first use, search
Drive for it; if it does not exist, create it with the columns below and remember its id for the
rest of the conversation. Use the Google Sheets
connector; if it is not connected, tell the user which connection is missing.

One row per episode, columns A-W in this order:
Ep ID, Date, Format, Topic, Title (Telugu), Hook family, Hook line, Sources,
Unconfirmed / our estimates, Status, Voice requests, Length (s), Instagram link,
YouTube link, Trial variants, IG views 24h, YT views 24h, IG views 7d, YT views 7d,
Shares, Comments, Winning hook, Notes.

**Status** moves through: Topic approved → Script ready → Script approved → Voice
approved → Video approved → Posted. Update the row every time a stage is passed, and
read the sheet before suggesting topics so nothing is repeated.

Find the row by Ep ID (read column A first), then write only that row's cells. Never
overwrite another row and never clear the sheet.

## Views
Read public view counts from the channel pages when a browser is available; otherwise
ask the user for the numbers from the apps. Do not estimate. Fill 24-hour and 7-day
figures on the days they fall due.

## Weekly check (5+ posted videos)
1. Channel median = the median 7-day views of all posted videos, per platform.
2. For each video: multiple = its views ÷ that median. 2x or more is a hit; under 0.5x
   is a miss.
3. Group by hook family and by format. Report which family and which topic type are
   ahead, with the number of videos behind each claim. Fewer than 5 videos in a group is
   "too early to say".

## Retention (when the user exports it)
From a YouTube Studio retention export or screenshot: the share still watching at 3 s
(the hook), the steepest drop and the line on screen then (from `<ep>_timing.json`), and
the share reaching the last line. Name the line to fix, not just the second.

## Monthly audit
Look at the whole month and end with **one** change to make next month, stated as a rule
for the script or video skill, with the evidence. Propose it to the user; change the
plugin's rule files only when they agree.
