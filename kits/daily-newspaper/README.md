# Daily Newspaper

Every morning your agents research the day's top six stories, summarise them, find free photos and lay them out as a newspaper page you can open in any browser. Every edition is kept in an archive page.

Two editions come with the kit:

| Edition | Covers | Look |
|---|---|---|
| **The Technology Desk** (`tech`) | Technology and business news | Bold, high-contrast layout |
| **The World Desk** (`world`) | World and general news, balanced across regions and topics | Classic broadsheet layout |

Run one or both. Both use the same steps and the same build script.

```mermaid
flowchart LR
  A[Daily schedule] --> B[Research 6 stories]
  B --> C[Summarise]
  C --> D[Write edition + image ideas]
  D --> E[Turn into page data]
  E --> F[Find free Wikimedia photos]
  E --> G[Build page + archive]
  F --> G
  G --> H[Notify you with the link]
```

## What you get

- `scripts/build_edition.py`: turns the edition data and photos into a finished HTML page and updates the archive index. Python standard library only, no network access.
- `templates/`: the two page designs.
- `workflow/workflow.md`: the steps in plain words, for any agent platform.
- `workflow/editions/`: the exact prompt for every step, per edition.
- `workflow/openbot/`: cleaned OpenBot workflow files for reference.
- `examples/`: sample data with made-up stories, for testing.
- `diagrams/`: how it works.

## Set it up

Follow [SETUP.md](SETUP.md). It is written so you, or your agent, can go through it step by step.

## Good to know

- News comes from the web search your agent uses. Stories are only as good as the sources it finds, and each story links to its source.
- Photos come from [Wikimedia Commons](https://commons.wikimedia.org/). Each photo keeps its credit on the page.
- Pages load fonts and styles from public CDNs, so they look best when you are online. Small source icons come from Google's favicon service, which sees the news sites' domain names.
- Every page has a light and dark mode switch.
