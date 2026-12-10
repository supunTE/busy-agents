# Setup: Daily Newspaper

Written for a person or an agent to follow in order. Replace every `<PLACEHOLDER>` with your own value.

**Quickest way:** let your agent install it for you with the prompt in the [README](../../README.md#install). It uses the `busy-agents` tool for the checks, copying and test, and follows this guide for the rest.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| Python 3.9 or newer | Runs the build script | `python3 --version` |
| An agent platform with scheduled workflows (or a scheduler plus agents you can call in order) | Runs the steps every day | Your platform's docs |
| An agent that can **search the web** | Steps 1 and 2 find and check stories | Ask it for today's top tech headline with a link |
| An agent that can **run shell commands and Python with internet access** | Step 5 queries Wikimedia; step 6 runs the build script | Ask it to run `python3 --version` |
| Any small, low-cost language model | Steps 3 and 4 only reformat text | No tools needed |

One agent can play several roles. The roles used below are:

- `<AGENT:researcher>`: searches the web for stories (step 1).
- `<AGENT:summarizer>`: summarises and double-checks each story (step 2).
- `<AGENT:builder>`: finds photos and runs the build script (steps 5 and 6).

## 2. Install the kit

**With the tool** (needs only `git` and a shell):

```bash
git clone --depth 1 https://github.com/supunTE/busy-agents.git ~/.busy-agents/src
sh ~/.busy-agents/src/busy-agents.sh check daily-newspaper
sh ~/.busy-agents/src/busy-agents.sh add daily-newspaper
```

`check` tests the prerequisites it can (Python) and prints a fix for anything missing. `add` copies the kit to `~/busy-agents/kits/daily-newspaper` (use `--dir <folder>` for another place) and fills that path into the prompt files for you.

**By hand:** copy the `kits/daily-newspaper` folder to a place your agents can read:

```bash
git clone https://github.com/supunTE/busy-agents.git
cp -R busy-agents/kits/daily-newspaper "<KIT_DIR>"
```

`<KIT_DIR>` is the kit's folder, for example `~/busy-agents/kits/daily-newspaper`. Use the full path from now on.

## 3. Settings

All settings are optional.

| Setting | What it does | Default |
|---|---|---|
| `NEWSPAPER_HOME` (or `--out DIR`) | Where editions and the archive are saved. Each edition gets its own subfolder: `tech-desk/`, `world-desk/`. | `~/busy-agents/newspapers` |
| `NEWSPAPER_TIMEZONE` | Timezone used for the date when the edition data has none, for example `Europe/London` | This computer's local time |
| `<TIMEZONE>` | Timezone of the daily schedule in your workflow | Your local timezone |

If you set `NEWSPAPER_HOME`, set it where the builder agent runs, or add `--out "<NEWSPAPER_HOME>"` to the build command in step 6 of the prompts.

## 4. Test the build script on its own

**With the tool:** `sh ~/.busy-agents/src/busy-agents.sh test daily-newspaper` should print `PASS`.

**By hand:**

```bash
cd "<KIT_DIR>"
python3 scripts/build_edition.py --profile tech \
  --edition-json examples/tech-edition.sample.json \
  --images-json examples/images.sample.json \
  --out /tmp/newspaper-test
```

**Expected result:** the last line printed is a path ending in `tech-desk/2026-December/2026-12-07/edition.html`. Open it in a browser and you see "THE TECHNOLOGY DESK" with six sample stories. `/tmp/newspaper-test/tech-desk/index.html` lists the edition. Repeat with `--profile world` and `examples/world-edition.sample.json`.

Delete `/tmp/newspaper-test` afterwards.

## 5. Create the workflow

Create one workflow per edition you want. Each starts on a daily schedule (for example 07:30 in `<TIMEZONE>`), then runs these steps in order. [workflow/workflow.md](workflow/workflow.md) explains each one.

1. **News Extractor** on `<AGENT:researcher>`.
2. **Summarizer** on `<AGENT:summarizer>`.
3. **Markdown edition** on the small model.
4. **Edition JSON** on the small model.
5. **Find Wikimedia Images** on `<AGENT:builder>`. It needs the output of step 4.
6. **Build and Archive Edition** on `<AGENT:builder>`. It needs the outputs of steps 4 and 5.
7. **Notify** you with the path that step 6 returns.

Copy the prompts from `workflow/editions/tech.md` or `workflow/editions/world.md`; they use the same numbers. In step 6, replace `<KIT_DIR>` with your full kit path.

**OpenBot users:** `workflow/openbot/tech.json` and `world.json` show the same workflow as OpenBot nodes and edges. Use them as a reference when you build it in the workflow editor. Replace `<AGENT:…>` with your own agents, `<PROVIDER>` and `<SMALL_MODEL>` with a model you have, and `<TIMEZONE>` with yours.

**Other platforms** (Claude, n8n, a cron job calling an agent CLI, and so on): chain the steps so each step's output is the next step's input. Step 6 needs both step 4's and step 5's output.

## 6. Test the whole workflow

Run the workflow once by hand.

**It worked if:**

- the notify step gives you a path to `edition.html`;
- the page shows today's date, up to six real stories, each with a working source link;
- most stories show a photo (a story with no suitable photo keeps an empty photo panel);
- `index.html` in the same edition folder lists the new edition.

## 7. Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `error: invalid JSON in edition file` | The small model added text around the JSON | Use a model that follows "JSON only" well, or keep the system prompt from step 4 |
| `error: edition JSON has no stories` | Research found nothing | Check the researcher agent's web search works; look at its output |
| `error: template not found` | The script was moved away from `templates/` | Keep `scripts/` and `templates/` side by side in `<KIT_DIR>` |
| No photos at all | The builder agent has no internet access, or Wikimedia blocked a request without a User-Agent | Give it network access; keep the User-Agent line in the images prompt |
| Wrong date on the page | The model returned no date and the computer's timezone differs from yours | Set `NEWSPAPER_TIMEZONE` |
| Page looks unstyled | You are offline; fonts and styles load from CDNs | Open it again when online |
