# Daily Work Brief

Every weekday morning your agents read what changed in the work sources you pick (for example your code hosting, issue tracker and team chat), pick the one thing that would move your work forward most, and lay it out as a calm one-page brief with a painting on top. Every brief is kept in an archive page.

Read-only: nothing is posted, commented or changed anywhere.

```mermaid
flowchart LR
  A[Weekday schedule] --> B[Load last run, your sources + projects]
  B --> C[Gather from your sources]
  C --> D[Write the brief]
  A --> P[Pick a painting]
  D --> E[Build page + archive]
  P --> E
  E --> F[Notify you with the link]
```

## What's in a brief

| Part | What it is |
|---|---|
| **Push your work forward** | The one action that would help most today, and how your agent can help with it |
| **Top to-dos** | 2-3 things to do today, with tick boxes that remember your clicks |
| **New updates** | Up to 5 new things since the last brief: merges, mentions, new files |
| **Hover cards** | Every `PR #42` or `ABC-12` in the text shows its title and status |

## What you get

- `scripts/build_brief.py`: turns the brief and painting data into a finished HTML page, keeps track of what you already saw, and updates the archive index. Python standard library only, no network access.
- `templates/`: the page design.
- `sources.example.md`: a starting point for the list of places the brief reads from.
- `projects.example.md`: a starting point for the list of projects that count as your work.
- `workflow/workflow.md`: the steps in plain words, for any agent platform.
- `workflow/steps.md`: the exact prompt for every step.
- `workflow/openbot/`: a cleaned OpenBot workflow file for reference.
- `examples/`: sample data with made-up work, for testing.
- `diagrams/`: how it works.

## Set it up

Follow [SETUP.md](SETUP.md). It is written so you, or your agent, can go through it step by step.

## Good to know

- You pick the sources when you install it, from the apps you already have or the [busy-agents apps](../../README.md#apps) for cases your platform cannot cover. Each source is optional; the brief says what it could not check.
- The brief only covers the projects in your `projects.md`, plus anything where you are mentioned, assigned, asked to review or messaged.
- Paintings come from [Wikimedia Commons](https://commons.wikimedia.org/) and keep their credit on the page.
- Pages load fonts from Google Fonts, so they look best when you are online.
- Every page has a light and dark mode switch.
