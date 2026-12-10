# Workflow: Daily Work Brief

Plain steps that work on any agent platform. The exact prompt for each step is in [steps.md](steps.md).

**Trigger:** every weekday morning at a time you choose, in `<TIMEZONE>`.

| # | Step | Runs on | Input | Output |
|---|---|---|---|---|
| 1 | **Load Brief State** | `<AGENT:runner>`, needs shell | nothing (the trigger) | `LAST_RUN`, the `SEEN` keys of recent updates, your `sources.md` and your `projects.md` |
| 2 | **Gather Work** | `<AGENT:gatherer>`, needs read access to the sources you picked | Step 1 | Markdown facts grouped by source, a COULD NOT CHECK list, and a `references` block |
| 3 | **Pick Painting** | `<AGENT:runner>`, needs Python with internet | nothing (the trigger), runs alongside steps 1 and 2 | JSON: one public-domain painting from Wikimedia Commons |
| 4 | **Write Brief** | `<AGENT:writer>`, no tools | Step 2 | JSON: caption, push, to-dos, updates, sources used, seen keys, references |
| 5 | **Build Brief** | `<AGENT:runner>`, needs shell | Steps 4 **and** 3 | Path to the saved `brief.html` |
| 6 | **Notify** | your platform's notification | Step 5 | A message with the link |

## Why the steps are split this way

- **State first.** Step 1 tells the gatherer when the last brief ran and which updates you already saw, so nothing shows up as "new" twice. It also hands over `sources.md` and `projects.md`, so the gatherer needs no file access.
- **Gathering and writing are separate.** The gatherer only collects facts, with links, and never ranks them. The writer only chooses and words them, using nothing but those facts.
- **Read-only, always.** No step posts, comments, changes a status or sends a message in any source. The page says so in its footer.
- **You pick the sources.** `sources.md` names each source and the app that reads it; the prompts name no particular service. If a source's app is not connected, the gatherer lists it under COULD NOT CHECK and the brief is built from the rest.
- **The painting runs in parallel.** It does not depend on your work, so it starts with the trigger. Only `upload.wikimedia.org` and Met Museum image links are accepted by the build script.
- **The build script does all the HTML.** Agents never write HTML, so every brief looks the same and nothing in a message can run as code.

## Your sources and projects files

`sources.md` sits in the archive folder too. One line per source: the kind (code hosting, issue tracker, team chat or anything else), the service and the app the gatherer reads it with. Start from [../sources.example.md](../sources.example.md); SETUP.md section 3 helps you choose.


`projects.md` sits in the archive folder (`~/busy-agents/work-brief/projects.md` by default). It lists the repos, teams or boards and chat places that count as "your work". Anything else is left out unless you are mentioned, assigned, asked to review or messaged directly. Start from [../projects.example.md](../projects.example.md).

## Data shapes

Brief JSON (step 4), shortened:

```json
{
  "caption": "A steady day: one review waiting, two small fixes, and a quiet inbox.",
  "push": { "title": "Turn PR #42 into a short review checklist", "body": "…", "url": "https://github.com/example-org/example-app-web/pull/42", "source": "github" },
  "todos": [{ "title": "Finish ABC-12 or move its due date", "body": "…", "url": "…", "source": "linear" }],
  "updates": [{ "title": "Merged the settings page redesign", "tag": "Example App Web", "body": "…", "url": "…", "source": "github" }],
  "sources_used": ["github", "linear", "slack"],
  "seen_keys": ["github:example-org/example-app-web#40"],
  "references": [{ "key": "linear:ABC-12", "label": "ABC-12", "title": "Send the password reset email", "url": "…", "source": "linear", "status": "In Progress" }]
}
```

`references` power the hover cards: every `PR #42` or `ABC-12` in the text becomes a link with its title and status.

Art JSON (step 3):

```json
{ "image_url": "https://upload.wikimedia.org/…", "title": "Painting title", "artist": "Name", "year": "1882", "medium": "oil on canvas" }
```

Full samples are in [../examples](../examples).

## Archive layout

```text
<WORK_BRIEF_HOME>/
  sources.md                      where to read (you write this)
  projects.md                     your scope (you write this)
  seen.json                       keys of updates already shown (last 30 days)
  index.html                      archive of every brief, newest first
  2026-December/2026-12-10/brief.html
```

Running the build again on the same day replaces that day's brief.
