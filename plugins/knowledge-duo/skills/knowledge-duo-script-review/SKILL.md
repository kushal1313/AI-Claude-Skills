---
name: knowledge-duo-script-review
description: Reviews a KnowledgeDuo script against all the channel's writing, hook-loop, fact and safety rules before any voice is generated, and returns line-by-line fixes. Use when a new script or edited lines are ready, when the user asks to "review the script", "check this script", "validate the lines", or as the gate between script and voice.
---

# KnowledgeDuo — Script review

The gate between writing and recording. A wrong meaning or a flat answer that reaches the
voice step costs voice quota (about a dozen requests per key per day) and the user's
time. Review as someone who did not write the script: when the writing happened in this
conversation, hand the review to the `knowledge-duo-reviewer` agent with the episode folder and
this skill. This skill never edits files; it proposes rewrites and the user approves them.

## 1. Mechanical check
```
python3 -I scripts/check_script.py <ep_dir>/lines.json [--durations <voice>/durations.json] [--variant B]
```
It flags: English words in Telugu script, digits in spoken text, missing English lines or
style notes, long or multi-sentence lines, the loop chain (an answer that opens nothing,
more than 5 s with nothing open, a first question never closed), speaker order, a slow or
greeting hook, no closing question, subtitles whose pause is in a different place (an
early reveal), film/brand words, missing fact tags, fewer than 2 source sites, schedule
promises, and total length. Any ERROR means NEEDS FIXES. A PASS is only the start.

## 2. Judgment check (the part that matters most)
Read `../knowledge-duo-script/references/script-rules.md` in full, then go through every line:

1. **Literal back-translation.** Translate the Telugu word by word into plain English,
   not the meaning hoped for, and compare with the `en` line. If they differ, it fails.
2. **Loop honesty.** For each `opens`: would a viewer really wonder this? For each
   `closes`: does the line truly answer it? A loop that is opened and never paid off is a
   broken promise; a "closes" that dodges the question is worse.
3. **Facts against the fact sheet.** Every number and claim matches `sources`. Tags are
   right: measured things are `real`/`confirmed`; the scenario, plans and our own
   calculations are `imagination`/`unconfirmed` and the wording says so ("అంచనా",
   "maximum estimate"). Nothing confirmed-sounding rests on one source.
4. **Early reveals.** For each card and each `en` line: could the viewer read the answer
   before the voice reaches it? Check `reveal: "start"` cards especially.
5. **Spoken naturalness.** Would a Telugu friend say it aloud this way? Flag written
   verbs, stacked clauses, literal translations, odd word order. Offer a rewrite.
6. **Characters.** The asker is curious and funny, never stupid in a way that insults the
   viewer; the knower is warm, never a lecturer. No line mocks a group of people.
7. **Safety.** No film, brand or character references; no real person's quote unless a
   listed source printed it; company names as plain text only; nothing from the banned
   topic list.
8. **Voice readiness.** Numbers are written as spoken; each style note gives pace, pause,
   stressed word and emotion.

## 3. Report
One table, most serious first, only lines with a problem:

| ID | Line | Literal back-translation | Problem | Suggested line (+ English) |
|---|---|---|---|---|

Then one line saying how many lines passed, then what needs the user's decision (name
spellings, public promises, anything about a real person or company). End with **PASS**
(ready for voice) or **NEEDS FIXES**.

Be honest about the limit: grammar, meaning and rules can be judged here; how natural a
line sounds is the user's call as the native speaker.
