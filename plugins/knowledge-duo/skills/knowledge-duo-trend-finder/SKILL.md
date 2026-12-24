---
name: knowledge-duo-trend-finder
description: Finds what is trending right now for KnowledgeDuo, scores each candidate with a fixed formula, and suggests the top 3 with sources; also suggests "What if?" ideas. Use when the user asks "what's trending", "find a topic", "what should we cover today", "any trending news for the channel", or "give me What if ideas".
---

# KnowledgeDuo — Trend finder

Suggest only topics that are **really** trending and that the channel can show safely in
2D. A weak trend is worse than a good "What if?".

## Topic area
Science, space, tech and local Andhra Pradesh / Telangana / India developments (ISRO,
new infrastructure, records, discoveries, gadgets, AI). **Never**: crime, politics,
religious debate or doctrine, celebrity gossip, deaths, disasters with victims, court cases,
health scares. **Allowed**: festival and temple facts and figures from official sources
(for example TTD's daily darshan numbers), told respectfully: numbers and logistics only,
no picture of a deity, no temple emblem, no jokes about faith or devotees.

## Steps
1. **Collect candidates** (aim for 8-10) with web searches for today's date: India and
   Telugu-state science/space/tech news, ISRO, viral explainers. Read at least one full
   article per candidate; headlines mislead.
2. **Check the date.** Open the article and note its publish time. Old news resurfacing is
   not a trend.
3. **Count separate reliable outlets** (national dailies, wire services, official pages).
   Aggregators and copies of the same wire story count once.
4. **Look for proof of interest**, in this order: videos on the topic that beat their own
   channel's usual views (views ÷ that channel's median; 2x or more is real interest),
   then several outlets covering it within 24 hours. Search volume claims from SEO sites
   do not count.
5. **Score** with the script (formula in its header):
   ```
   python3 -I scripts/trend_score.py candidates.json
   ```
6. **Suggest the top 3** marked REALLY TRENDING: one line on what it is, why now, the
   best 2 sources with dates, the hook family that fits, and what is still unconfirmed.
   If nothing qualifies, say so plainly and offer 3 "What if?" ideas instead.

## "What if?" ideas
Offer 3 at a time, or take the user's. A good one: a question a child could ask, an
answer that surprises, at least one real measurement or experiment to anchor it, Indian
or local scale ("India మొత్తం", "Tirupati అంత"), and something 2D cards can show.
Check the tracker first (**knowledge-duo-track**) so a topic is not repeated.

## Output to the user
A short table: topic, score, verdict, sources (linked, dated), hook idea. Then wait for
the user's pick: this is approval point 1.
