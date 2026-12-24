# KnowledgeDuo: a Claude plugin for two-character explainer Shorts

A production kit that takes a short video from topic to posted Reel and Short. Two characters
talk: **Dasu** asks, **Vidya** answers, in casual Telugu/Tenglish with English subtitles.
It covers two formats: **"What if?"** videos and **trending updates**.

It was built for one channel, but nothing in it is tied to that channel. Change the characters,
language, voices and accounts and it runs yours.

## What it does

| Skill | What it does |
|---|---|
| `knowledge-duo-run` | Chains everything for one episode, stopping at each approval point |
| `knowledge-duo-trend-finder` | Finds and scores trending topics; suggests "What if?" ideas |
| `knowledge-duo-research` | Facts from 2+ reliable sources, each marked confirmed / unconfirmed / our estimate |
| `knowledge-duo-script` | Writes the two-character script as one episode file (`lines.json`) |
| `knowledge-duo-script-review` | Checks meaning, the open-question chain, facts and safety before any voice is made |
| `knowledge-duo-hook-lab` | Writes 5 opening hooks, scores them, prepares trial-reel variants |
| `knowledge-duo-voice` | Gemini text-to-speech through a small runner on your Mac; whole script in one request |
| `knowledge-duo-video` | Draws the 2D video, mixes voice, music and sound effects, makes the cover |
| `knowledge-duo-review` | Independent check of voice and final video |
| `knowledge-duo-publish` | Drafts title, caption and cover; posts only after a clear yes |
| `knowledge-duo-track` | Keeps a Google Sheet tracker and runs weekly/monthly learning checks |

Agent: `knowledge-duo-reviewer`, a fresh reviewer for scripts, voice and video.

## The rules it works by

- **Five approval points:** topic → script → voice (you approve by listening) → final video → posting.
  Nothing is posted without a clear yes.
- **Facts:** at least 2 reliable sources with dates. Confirmed facts, rumours and our own estimates
  are labelled separately on screen. "What if?" videos say what is real and what is imagination.
- **No borrowed material:** no copied clips, logos, film posters, or real people's faces or voices.
  No made-up quotes.
- **Keys stay off the chat:** the Gemini API key is typed only in your Terminal, never pasted to Claude.
- **Stop and tell:** if a file would have to be shrunk or re-encoded to upload, Claude stops and
  tells you instead of lowering the quality.

## What you need

| Need | Why |
|---|---|
| Claude with plugins enabled (desktop app) | To install and run the plugin |
| A Mac with Python 3 and `ffmpeg` | Runs the voice step and stores finished files |
| A Google Gemini API key | Text-to-speech. The free tier allowed about 10 voice requests per key per day when this was written; check Google's current limits |
| Claude in Chrome, in a browser profile signed in to your channel | Posting to Instagram and YouTube |
| Google Sheets connected in Claude | The tracker |
| Python packages in Claude's workspace: `numpy`, `Pillow`, `cairocffi` | Drawing the video (Claude installs them when needed) |

## Install

1. Download this folder and zip it as a plugin:
   ```bash
   git clone https://github.com/kushal1313/AI-Claude-Skills.git
   cd AI-Claude-Skills/plugins/knowledge-duo
   zip -r ../knowledge-duo.plugin . -x "*.DS_Store" -x "*__pycache__*"
   ```
2. Add `knowledge-duo.plugin` to Claude as a plugin, if your plan and organization allow it.
3. Start a new chat. The `knowledge-duo-*` skills should appear in the skills list.

## One-time setup

### 1. Folder on your Mac
```bash
mkdir -p ~/knowledge-duo/_scripts/voice/{jobs,episodes}
cp skills/knowledge-duo-voice/mac/* ~/knowledge-duo/_scripts/voice/
```
Finished videos are saved in `~/knowledge-duo/<episode_id>/`. Connect this folder to Claude
("Add folder" in the desktop app) so Claude can read and write it.

### 2. Gemini key (Terminal only)
Add your key to your shell profile yourself; do not paste it into a chat:
```bash
echo 'export GEMINI_API_KEY="paste-your-key-here"' >> ~/.zshrc
source ~/.zshrc
```
More keys can be added as `GEMINI_API_KEY_2`, `_3`, `_4`; the runner tries them in order.

### 3. Start the voice runner
```bash
cd ~/knowledge-duo/_scripts/voice && bash knowledgeduo_runner.sh
```
Leave that Terminal window open. Claude drops small job files into `jobs/`; the runner makes the
audio and writes a log beside each job. It accepts only its own voice commands.

### 4. Your accounts
Open `skills/knowledge-duo-publish/references/accounts.md` and replace the `<...>` placeholders with
your Instagram handle and YouTube channel ID. Claude checks the signed-in account against this file
before every upload and posts nothing if they do not match.

### 5. Tracker
The first time you ask Claude to update the tracker, it looks for a Google Sheet named
"KnowledgeDuo - Tracker" in your Drive and creates one if it is missing.

## Using it

Ask in plain words. Examples:

- "What's trending today for the channel?"
- "Run an episode: What if the Moon disappeared?"
- "Write the script for this topic" → "Review the script" → "Make the voice" → "Make the video"
- "Give me 5 hook options for this script"
- "Draft the title and caption" → "Post it"
- "Update the tracker" / "Which hook type is winning?"

Claude stops at each approval point and waits for you.

## Making it yours

- **Characters, colours and voices:** edit `skills/knowledge-duo-video/assets/characters.json` and
  copy the same file beside the Mac voice scripts. The plugin locks every episode to the voices in
  this file so the channel sounds the same each time.
- **Language:** the script rules in `skills/knowledge-duo-script/references/script-rules.md` are
  written for Telugu/Tenglish. Rewrite that file for another language and pick matching Gemini voices.
- **Episode format:** `skills/knowledge-duo-script/references/episode-format.md` describes
  `lines.json`. Two sample episodes are in `skills/knowledge-duo-script/examples/`.
- **Screen layout:** the safe zones for Reels and Shorts (title, captions, cards) are in
  `skills/knowledge-duo-video/SKILL.md`.

## Limits to know

- Claude cannot hear audio. It checks length, loudness and which voice is speaking; pronunciation
  and tone are yours to approve by ear.
- Claude's browser upload tool has a small file-size limit. Full-quality videos are usually
  uploaded by you from your phone or computer; Claude prepares the files and the post details.
- The video skill in this plugin draws **2D** videos. The 3D-scene episodes of the channel were
  made with separate Blender scripts that are not part of this plugin yet.
- Platform rules (trial reels, hashtag limits, AI labels) change. The notes inside the skills carry
  the date they were checked.

## Credits

Fonts in `skills/knowledge-duo-video/assets/fonts/` (Baloo Tammudu 2, Noto Sans Telugu, Poppins) are
under the SIL Open Font License; the license texts are in the same folder.
