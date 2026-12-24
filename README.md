# AI-Claude-Skills

A collection of [Claude skills](https://support.claude.com): folders of instructions,
scripts and assets that teach Claude how to do a specific job well.

## Skills

| Skill | What it does |
|---|---|
| [credit-card-dashboard](skills/credit-card-dashboard/) | Builds a private credit card and expense dashboard artifact in ₹: due dates, bills, limits, milestones, "who used it / what for" tagging, and import of spends from bank alert emails in Gmail. |

## Plugins

A plugin bundles several skills (and agents) that work together.

| Plugin | What it does |
|---|---|
| [knowledge-duo](plugins/knowledge-duo/) | Runs a two-character explainer Shorts/Reels channel end to end: trending topics and "What if?" ideas, research with sources, script, hook testing, Gemini voice, 2D video, independent review, publishing and a tracker. Setup steps are in its README. |

## Repository layout

```
plugins/
└── <plugin-name>/     # .claude-plugin/plugin.json, skills/, agents/, README.md
skills/
└── <skill-name>/
    ├── SKILL.md       # Instructions Claude reads (name + description in the front matter)
    ├── README.md      # Docs for people
    ├── assets/        # Files the skill ships (pages, templates)
    ├── references/    # Longer docs Claude reads when needed
    └── scripts/       # Helper scripts the skill runs
```

## Using a skill

1. Package the folder: `cd skills && zip -r <skill-name>.skill <skill-name>`
2. Add the `.skill` file to Claude as a skill, if your plan and organization allow it.
3. Ask Claude for the task the skill covers. It picks the skill from its description.

## Adding a skill

1. Create `skills/<skill-name>/` with a `SKILL.md` whose front matter has `name`
   (kebab-case, matching the folder) and a one-sentence `description` saying when to use it.
2. Add a `README.md` for people, and list the skill in the table above.
3. Keep personal data out of the repo: no card numbers, account details, names or real transactions.
