---
name: knowledge-duo-research
description: Collects and checks the facts for one KnowledgeDuo episode from at least 2 reliable sources with links and dates, and marks each claim confirmed, unconfirmed, or our own estimate. Use when a topic has been chosen, or when the user asks to "research this", "fact-check the script", "check the sources", or "is this confirmed".
---

# KnowledgeDuo — Research and fact-check

Produce the fact sheet the script is written from. Nothing goes into a script that is not
on this sheet.

## Steps
1. **Search, then read.** Open full articles and original pages (the study, the agency
   page, the company's own statement). Prefer primary sources and established outlets;
   skip forums and content farms.
2. **At least 2 separate reliable sources** for the episode, each with its link and
   publish date. For a trending topic, both must be from the last few days. If only one
   source exists, stop and tell the user the topic is not ready.
3. **One row per claim**:

   | Claim (plain words) | Number / detail | Source | Date | Status |
   |---|---|---|---|---|

   Status is one of:
   - **confirmed**: stated as fact by a reliable source (measured, done, signed, dated).
   - **unconfirmed**: plans, estimates, "expected", "sources say", anything in the future.
   - **our estimate**: a number calculated here. Show the working and run it in code,
     never in your head. State the assumptions.
4. **When sources disagree**, list both figures and search again. Use the more
   conservative one, or say "about".
5. **Local scale.** Add one comparison a Telugu viewer can picture (a city's area, a
   district's population). Calculate it from a sourced figure and mark it "our estimate".
6. **Safety pass.** Flag anything that would need a real person's face or voice, a logo,
   a film or brand reference, or a quote. Quotes are only used if a reliable source
   printed them, and are attributed; never invent or tidy a quote.

## Hand-off
Write the rows into the episode's `lines.json` under `sources` (claim, url, date,
status) and pass the sheet to **knowledge-duo-script**. For "What if?" episodes, mark which
claims are real science and which belong to the imagined scenario: the script tags its
lines from this.

Keep copyright in mind: take facts and numbers, write everything in new words, and do
not carry sentences over from any article.
