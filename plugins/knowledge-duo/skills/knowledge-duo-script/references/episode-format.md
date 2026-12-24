# Episode file: `lines.json`

One file per episode drives the checker, the voice and the video. Keep it in
`episodes/<ep_id>/lines.json` (ep ids: letters, digits, underscore, e.g. `ep001_india_jump`).

```json
{
  "episode": "ep001_india_jump",
  "format": "whatif",                      // "whatif" or "trending"
  "title": "India మొత్తం ఒకేసారి jump చేస్తే?",   // pinned on screen from frame 0, under ~34 characters
  "title_en": "What if all of India jumped at once?",   // cover + YouTube description
  "hook_family": "impossible-question",    // logged in the tracker
  "engine": "block", "model": "gemini-3.8-flash-tts",       // voice: whole script in one request
  "speakers": {"dasu": "te-in-advisor-8", "vidya": "te-in-training-6"},
  "styles": {"dasu": "curious, lively, friendly; relaxed everyday conversation", "vidya": "warm, friendly, confident; relaxed everyday conversation"},
  "sources": [                             // at least 2 different sites, each with a date
    {"claim": "...", "url": "https://...", "date": "2026-12-22", "status": "confirmed"}
  ],
  "lines": [
    {
      "id": "1",                           // letters/digits only; also the voice file name
      "who": "dasu", "speaker": "dasu",    // a key from characters.json ("speaker" must equal "who")
      "text": "India మొత్తం jump చేస్తే… భూకంపం వస్తుందా?",   // exactly what is spoken
      "en": "If all of India jumps… will there be an earthquake?",   // subtitle; same '…' position
      "style": "wide-eyed, fast; tiny pause before the last two words; rising question",
      "hl": ["jump", "భూకంపం"],            // caption words to colour (1-2 per line)
      "chapter": "the question",           // top-left label; a new name starts a new chapter
      "tag": "imagination",                // scoreboard: real | imagination (whatif), confirmed | unconfirmed (trending)
                                           // optional top-level "board": ["TTD OFFICIAL", "REPORTED / ESTIMATE"] renames the two columns
      "card": {"type": "icon", "icon": "crowd", "label": "India మొత్తం… ఒకేసారి jump!", "reveal": "start", "cover": 1},
      "closes": "",                        // the open question this line answers (copy the earlier 'opens' text)
      "opens": "Will there be an earthquake?",   // what this line makes the viewer wonder
      "emo": {"dasu": "shock", "vidya": "proud"},   // optional acting for this line (see below)
      "act": {"dasu": "hands_up"},                  // optional gesture for this line
      "gap": 0.22                          // optional silence after the line, seconds
    }
  ],
  "variants": {                            // optional hook variants for trial reels
    "B": {"hook_family": "direct-you", "title": "...", "title_en": "...",
          "lines": {"1": {"voice_id": "1b", "text": "...", "en": "...", "hl": [], "style": "..."}}}
  }
}
```

## Cards

| type | fields | use for |
|---|---|---|
| `big` | `big`, `label` | one number or one short word (`"0.6"`, `"4,918"`, `"Dec 25"`) |
| `icon` | `icon`, `label` | a thing or a place |
| `versus` | `left: {big, label}`, `right: {big, label}`, `label` | a comparison or a number gap |
| `scene` | `scene`, optional `big`, `label` | an illustrated place that matches the line, with the number over it |
| (no card) | | the previous card stays on screen |

Icons that exist: `crowd`, `earth`, `quake`, `atom`, `chai`, `jam` (traffic), `rocket`, `pin`,
`factory`, `calendar`, `city`, `briefcase`, `laddu`, `question`. Anything else needs a `big` card
with a word, or a new icon added to `render_episode.py` (drawn in code, never a downloaded image).

Scenes that exist (all drawn in code, marked "illustration" on screen): `temple_front`
(front view: white five-tier gate tower with seven gold finials, outer wall, gold dome
behind, queue lines), `temple` (map-style view from above), `laddu_kitchen`,
`laddu_counter`, `annaprasadam` (dining hall from above), `hundi` (brass vessel wrapped in
white cloth rising to the ceiling, openings on the sides). Scenes are tall and the
characters stand in front of them, so the place is behind whoever is speaking. A new place needs a new branch in
`scene()` in `render_episode.py`. Never use real footage of Tirumala: TTD prohibits
filming reels around the temple and has taken legal action over aerial videos. Never
draw a deity or TTD's emblem.

**When a card appears.** By default a card appears when the voice reaches the words after
the last `…` in the line, so a card never shows an answer early. Use `"reveal": "start"` only
when the card's content is said in the first words of the line (or is the question itself).
`"cover": 1` marks the card used for the cover image.

## Spoken text rules that the file must follow
- English words and names in English letters; Telugu words in Telugu script.
- Numbers written the way they are said (`యాభై వేల`, `Zero point six`), digits only on cards.
- One `…` at most per line, placed right before the answer or punchline.
- No character names are needed in the lines; if one is spoken, it must match characters.json.

## Acting: `emo` and `act`

Faces and bodies carry the story. Give each line an emotion per character when the
automatic choice is not right.

| `emo` | looks like | use for |
|---|---|---|
| `neutral` | calm, small smile | listening |
| `happy` | wide smile, cheeks | friendly lines |
| `curious` | head tilt, one brow up, "?" | the asker's questions |
| `shock` | big eyes, small pupils, open mouth, a hop, rays | a number lands |
| `laugh` | closed curved eyes, open mouth, shaking | the joke |
| `think` | eyes up, hand on chin, "?" | working something out |
| `worry` | slanted brows, sweat drop | "will there be enough?" |
| `proud` | relaxed eyelids, chin up, sparkles | the knower after a reveal |

| `act` | gesture |
|---|---|
| `wave` | talking hand (default while speaking) |
| `point_up` | points at the card or scene above |
| `hands_up` | both arms up |
| `chin` | hand on chin |
| `namaste` | hands together (respect, thanks) |

**Automatic acting when a line gives none:** the asker is `curious` on a question; the
knower turns `proud` and points up when a tagged card appears; the asker goes `shock` with
both hands up at that moment. Reactions tied to a card start when the card appears, so a
face never gives the answer away early. Use `laugh` once per episode at most, on the joke.

## Added in 0.3.1
- Card type `quad`: `{"type":"quad","reveal":"start","label":"...","items":[{"icon":"crowd","label":"దర్శనం"}, ...]}` shows up to four question tiles. Each tile pops in when its spoken question (a chunk ending in `?`) starts. Use it for a "guess first" hook that lists everything the video will answer.
- Top-level `"board_mode": "countdown"` with `"board": ["ANSWERED","QUESTIONS LEFT"]`: the right pill counts down as each `confirmed` line is revealed.
- Icons added: `meal`, `hundi_icon`.
- Character field `"hairstyle": "sideswept"` (Dasu's default).
- Guess-first hook: line 1 lists the questions, line 2 asks for a guess in comments and promises the answers now, the last line asks how close the guess was.
