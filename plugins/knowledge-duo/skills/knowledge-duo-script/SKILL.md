---
name: knowledge-duo-script
description: Writes the two-character Telugu/Tenglish script for a KnowledgeDuo Short as an episode file (lines.json) with hooks, open loops, cards, fact tags and English subtitles. Use when the user asks to "write the script", "script this topic", "write a What if", "write the trending update", or to change lines in a KnowledgeDuo script.
---

# KnowledgeDuo — Script

Write a conversation between the asker and the knower (Dasu and Vidya unless
`knowledge-duo-video/assets/characters.json` says otherwise) that holds attention through a
chain of open questions. Read both references before writing:

- `references/script-rules.md` — roles, the hook chain, hook families, sentence rules,
  fact and safety rules.
- `references/episode-format.md` — the `lines.json` fields, card types, icons, reveal rule.

## Steps
1. **Start from the fact sheet** (**knowledge-duo-research**). Do not add facts while writing.
2. **Plan the loop chain first**, before any Telugu: 5-7 questions in order, each answer
   raising the next. Put the most surprising real fact near the middle and the twist or
   joke last.
3. **Write the lines** (10-14 for What if, 9-13 for trending). For each line fill `who`,
   `text`, `en`, `style`, `hl`, `chapter`, and where it applies `tag`, `card`, `closes`,
   `opens`.
   - Line 1: the asker's question, about 3 seconds, no greeting.
   - The asker reacts after every answer or two with the viewer's next question.
   - One midpoint push-back from the asker.
   - The chai joke once.
   - Last line: an open question to the viewer.
4. **Cards**: one per new idea. A card shows the number or picture; the caption shows the
   words. Follow the reveal rule so no card or subtitle gives the answer before the voice.
5. **Style notes** for every line, written as a direction to an actor: who they are
   talking to, pace, where the pause falls, which word carries the weight, the emotion.
6. **Hooks**: hand line 1 to **knowledge-duo-hook-lab** for 5 candidates and scores; store the
   runners-up under `variants`.
7. **Check and review** before showing it: run the mechanical check, then hand it to
   **knowledge-duo-script-review** (fresh reviewer). Fix what comes back.
   ```
   python3 -I ../knowledge-duo-script-review/scripts/check_script.py <ep_dir>/lines.json
   ```
8. **Show the user** a table: line, who, Telugu line, English meaning, card, what it
   opens. List the sources and what is unconfirmed or our estimate. This is approval
   point 2. The user is the native speaker and has the final word on how a line sounds;
   never call a line natural just because it passes the checks.

## After approval
Save `lines.json` to the cloud episode folder and commit a copy to the Mac at
`~/knowledge-duo/_scripts/voice/episodes/<ep_id>/lines.json`. If a line changes after voice was
made, only that line is recorded again.

## Follow / subscribe lines
Never put "follow" and "subscribe" in the same spoken line. Write the line once in `lines`, then add both wordings under top-level `variants`:
`"variants": {"ig": {"lines": {"<id>": {"text": "… follow చేయండి!", "en": "…", "hl": ["follow"]}}}, "yt": {"lines": {"<id>": {"text": "… subscribe చేయండి!", "en": "…", "hl": ["subscribe"]}}}}`
Keep everything else in the line identical so the two versions differ by that one word.
