# Workflow: Daily Newspaper

Plain steps that work on any agent platform. The exact prompts for each step are in [editions/tech.md](editions/tech.md) and [editions/world.md](editions/world.md).

**Trigger:** once a day at a time you choose, in `<TIMEZONE>`. Run the editions a few minutes apart if they share agents.

| # | Step | Runs on | Input | Output |
|---|---|---|---|---|
| 1 | **News Extractor** | `<AGENT:researcher>`, needs web search | nothing (the trigger) | Numbered list of up to six stories: headline, 1–2 sentence summary, source link |
| 2 | **Summarizer** | `<AGENT:summarizer>`, needs web search | Step 1 | Same stories, each with a 3–5 sentence factual summary; sources kept exactly |
| 3 | **Markdown edition** | small model, no tools | Step 2 | The edition in Markdown, with one `IMAGE_PROMPT:` line per story |
| 4 | **Edition JSON** | small model, no tools | Step 3 | One JSON object: title, date, subtitle, stories (category, headline, deck, paragraphs, sources, image_prompt) |
| 5 | **Find Wikimedia Images** | `<AGENT:builder>`, needs Python with internet | Step 4 | JSON array: one free Wikimedia Commons photo URL and caption per story |
| 6 | **Build and Archive Edition** | `<AGENT:builder>`, needs shell | Steps 4 **and** 5 | Path to the saved `edition.html` |
| 7 | **Notify** | your platform's notification | Step 6 | A message with the link |

## Why the steps are split this way

- **Research and summary are separate** so the second agent double-checks the first. Each step must keep every source URL exactly.
- **Steps 3 and 4 use a small model.** They only reshape text, so a cheap, fast model is enough. Step 4 turns prose into strict JSON the build script can trust.
- **Photos come from Wikimedia Commons**, not image generation. They are free, real and credited. Only `upload.wikimedia.org` links are accepted by the build script.
- **The build script does all the HTML.** Agents never write HTML themselves, so every edition looks the same and nothing in the news text can run as code.

## Data shapes

Edition JSON (step 4), shortened:

```json
{
  "title": "THE WORLD DESK",
  "date": "Monday, 7 December 2026",
  "edition": "World & General News",
  "subtitle": "One short sentence introducing the issue's main themes.",
  "note": null,
  "stories": [
    {
      "category": "EUROPE · POLITICS",
      "headline": "Headline",
      "deck": "One short sentence introducing the story",
      "paragraphs": ["Plain-text paragraph"],
      "sources": [{ "name": "Source name", "url": "https://example.com/article" }],
      "image_prompt": "One illustration brief"
    }
  ]
}
```

Images JSON (step 5):

```json
[
  {
    "story_number": 1,
    "headline": "Headline",
    "search_query": "query used",
    "wikimedia_url": "https://upload.wikimedia.org/wikipedia/commons/...",
    "caption": "Short caption"
  }
]
```

Full samples are in [../examples](../examples).

## Archive layout

```text
<NEWSPAPER_HOME>/
  tech-desk/
    index.html                      archive of every tech edition, newest first
    2026-December/2026-12-07/edition.html
  world-desk/
    index.html
    2026-December/2026-12-07/edition.html
```

Running the build again on the same day replaces that day's edition.
