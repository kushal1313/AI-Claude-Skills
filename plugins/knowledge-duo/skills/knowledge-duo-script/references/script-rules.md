# Script rules for KnowledgeDuo

Decoded from reference reels read frame by frame on 22-23 Dec 2026 (@seo.bros open-loop
reel, @aiscalesyourbrand two-person reel, @robertmckeaveney tier list, @dan.ai.telugu
Telugu explainer) plus rules that already worked on an earlier Telugu channel. The
audio of those reels was not heard; these rules come from their captions and layout.

## The two roles
- **Asker** (Dasu by default): the viewer's stand-in. Opens the video, reacts, asks what
  the viewer is thinking, gets the running joke (his chai) once per episode, never mean.
- **Knower** (Vidya by default): gives the facts in short lines, enjoys the reveal, never
  lectures, never mocks the asker or the viewer.
Names, voices and personas live in `knowledge-duo-video/assets/characters.json`.

## The hook is a chain, not a first line
1. **Line 1 is the asker's question** and lands within about 3 seconds. No greeting, no
   "today", no channel name. The pinned title already shows the topic at frame 0.
2. **Every answer closes one question and opens the next.** An answer that ends flat is
   where viewers leave. Use "కానీ…", a new fact, or a number that begs a follow-up.
3. **The asker says the viewer's next question aloud** after every answer or two
   ("అంటే ఎంత?", "నిజంగానా? ఏమైంది?", "మరి ఏంటి danger?").
4. **No stretch longer than 5 seconds with nothing open.** Fill `opens` / `closes` on the
   lines; the checker measures this.
5. **Midpoint reset**: around the middle the asker pushes back or says he is lost
   ("అది యాభై వేల మందే కదా…"), which restarts attention.
6. **Close the first question before the end**, then finish on an open question to the
   viewer that is easy to answer in one word or one line.

## Hook families (use different ones for trial-reel variants)
| family | pattern | example |
|---|---|---|
| impossible-question | "X చేస్తే… Y అవుతుందా?" | India మొత్తం jump చేస్తే… భూకంపం వస్తుందా? |
| number-gap | two numbers far apart | యాభై వేల మందికి zero point six… మరి India మొత్తానికి? |
| direct-you | starts from the viewer | మీరు, నేను, India మొత్తం… ఒకేసారి jump చేస్తే? |
| local-stakes | a place the viewer knows | Tirupati దగ్గర… rockets తయారు చేసే city! |
| contradiction | the expected answer is wrong | India మొత్తం jump చేసినా… భూమికి ఏమీ కాదు. కానీ మనకి? |
| countdown | a clock or a date | December 25న… Tirupati దగ్గర ఏం జరుగుతోంది? |

## Sentence rules
- One idea per line. Short lines (12 words at most, usually 5-8).
- "…" once per line at most, right before the answer or punchline.
- A question every 2-3 lines.
- Talk to the viewer ("మీరు", "మీ ఊరు"), not about the channel.
- Casual spoken Telugu/Tenglish, the way friends talk. Everyday English words stay English.
  No written-register verbs, no literal translations from English.
- English words and names in English letters, Telugu words in Telugu script.
- Numbers as spoken words in `text`; digits only on cards.
- No "subscribe" or "follow" in the spoken lines (one cut goes to both platforms). End on a
  comment question; the caption and pinned comment carry the follow/subscribe ask.

## Length
- What if: 30-50 s, 10-14 lines, 4-6 chapters.
- Trending: 25-45 s, 9-13 lines. Every line is one voice request, so shorter saves quota.

## Facts and safety (cannot be traded for a better hook)
- **What if**: tag what is `real` (measured, published) and what is `imagination` (the
  scenario, our own estimates). At least one of each. Our own calculations are labelled
  "estimate" on the card and listed in `sources` as "our estimate".
- **Trending**: date and source for every claim; tag `confirmed` or `unconfirmed`.
  Estimates, plans and "expected" numbers are `unconfirmed` and the line says so.
- At least 2 reliable source sites per episode, with dates.
- No copied clips, logos, film posters, real people's faces or voices. Company names appear
  as plain text only. No made-up quotes. No crime, politics, religious debate or
  celebrity gossip as topics.
- Festival and temple episodes (for example Tirumala darshan figures): official numbers
  only, respectful tone, no picture of a deity, no temple emblem, and the running joke
  stays about the asker himself, never about faith, rituals or devotees.
- No public schedule promises ("every day…") without the user's yes.

## Mistakes already made on the sister channel (do not repeat)
- Negating the core idea for effect ("నేను illu కట్టను…") read as the literal opposite.
- Packing a denial, an action and a result into one line. Split ideas instead.
- Long literary lines. Prefer what a friend would say aloud.
- The user is the native speaker: always show an English meaning beside every line.

## Show the place and the reaction (decoded from a storybook-style Short, 23 Dec 2026)
- Every line gets a picture of what it talks about: a scene of the place, or a card with
  the number. No line should leave the viewer looking at the same picture as the line before
  unless it is a one-second reaction.
- Emotion is told with three things only: eyebrows, mouth shape, and one small mark (sweat
  drop, rays, sparkles, "?"). Bodies do the rest: arms up, hand on chin, hands together.
- The listener reacts. When a number lands, the asker's face changes at that instant.
- One clear feeling per line per character. Do not stack marks.

## Words the voice misreads
- Write "చాయ్" in Telugu script, not "chai": in English letters the voice can read it like "చేయి" (hand). Rule of thumb: Indian-language words (చాయ్, లడ్డూ, బిర్యానీ) go in Telugu script; only true English words stay in English letters.
