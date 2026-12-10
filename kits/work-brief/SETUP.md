# Setup: Daily Work Brief

Written for a person or an agent to follow in order. Replace every `<PLACEHOLDER>` with your own value.

**Quickest way:** let your agent install it for you with the prompt in the [README](../../README.md#install). It uses the `busy-agents` tool for the checks, copying and test, and follows this guide for the rest.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| Python 3.9 or newer | Runs the build script | `python3 --version` |
| An agent platform with scheduled workflows (or a scheduler plus agents you can call in order) | Runs the steps every weekday | Your platform's docs |
| An agent with **read access** to at least one of GitHub, Linear or Slack (an app, MCP server or CLI) | Step 2 gathers your work | Ask it to list your open pull requests, issues or unread mentions |
| An agent that can **run shell commands and Python with internet access** | Steps 1 and 5 run the build script; step 3 queries Wikimedia | Ask it to run `python3 --version` |
| An agent with a **strong model** | Step 4 decides what matters today | No tools needed |

Read access is enough. The brief never writes to GitHub, Linear or Slack, so do not give the gatherer more than it needs.

One agent can play several roles. The roles used below are:

- `<AGENT:runner>`: runs the build script and picks the painting (steps 1, 3 and 5).
- `<AGENT:gatherer>`: reads GitHub, Linear and Slack (step 2).
- `<AGENT:writer>`: writes the brief (step 4).

## 2. Install the kit

**With the tool** (needs only `git` and a shell):

```bash
git clone --depth 1 https://github.com/supunTE/busy-agents.git ~/.busy-agents/src
sh ~/.busy-agents/src/busy-agents.sh check work-brief
sh ~/.busy-agents/src/busy-agents.sh add work-brief
```

`check` tests the prerequisites it can (Python) and prints a fix for anything missing. `add` copies the kit to `~/busy-agents/kits/work-brief` (use `--dir <folder>` for another place) and fills that path into the prompt files for you.

**By hand:** copy the `kits/work-brief` folder to a place your agents can read:

```bash
git clone https://github.com/supunTE/busy-agents.git
cp -R busy-agents/kits/work-brief "<KIT_DIR>"
```

`<KIT_DIR>` is the kit's folder, for example `~/busy-agents/kits/work-brief`. Use the full path from now on.

## 3. Settings

### Your projects

Create `projects.md` in the archive folder and list the projects that count as your work:

```bash
mkdir -p ~/busy-agents/work-brief
cp "<KIT_DIR>/projects.example.md" ~/busy-agents/work-brief/projects.md
```

Edit it: one section per project with its GitHub repos, Linear team and Slack channels. Write `none` for an app a project does not use. Without this file the brief only shows items where you are directly involved.

### Options

All optional.

| Setting | What it does | Default |
|---|---|---|
| `WORK_BRIEF_HOME` (or `--out DIR`) | Where briefs, the archive, `seen.json` and `projects.md` live | `~/busy-agents/work-brief` |
| `WORK_BRIEF_TIMEZONE` | Timezone for the date on the page, for example `Europe/Warsaw` | This computer's local time |
| `<TIMEZONE>` | Timezone of the weekday schedule in your workflow | Your local timezone |

If you use another folder, add `--out "<WORK_BRIEF_HOME>"` to the commands in steps 1 and 5 of the prompts, or set `WORK_BRIEF_HOME` where the runner agent works.

## 4. Test the build script on its own

**With the tool:** `sh ~/.busy-agents/src/busy-agents.sh test work-brief` should print `PASS`.

**By hand:**

```bash
cd "<KIT_DIR>"
python3 scripts/build_brief.py \
  --brief-json examples/brief.sample.json \
  --art-json examples/art.sample.json \
  --out /tmp/work-brief-test --no-state
```

**Expected result:** the last line printed is a path ending in `/YYYY-MM-DD/brief.html` for today. Open it in a browser and you see today's brief with one push, two to-dos and two updates from a made-up "Example App". `/tmp/work-brief-test/index.html` lists it. The sample painting link is a placeholder, so the picture area may stay empty.

Delete `/tmp/work-brief-test` afterwards.

## 5. Create the workflow

Create one workflow that starts every weekday morning (for example 08:40 in `<TIMEZONE>`). [workflow/workflow.md](workflow/workflow.md) explains each step.

1. **Load Brief State** on `<AGENT:runner>`.
2. **Gather Work** on `<AGENT:gatherer>`. It needs the output of step 1.
3. **Pick Painting** on `<AGENT:runner>`. It starts with the trigger, alongside step 1.
4. **Write Brief** on `<AGENT:writer>`. It needs the output of step 2.
5. **Build Brief** on `<AGENT:runner>`. It needs the outputs of steps 4 and 3.
6. **Notify** you with the path that step 5 returns.

Copy the prompts from `workflow/steps.md`; they use the same numbers. Check that `<KIT_DIR>` in steps 1 and 5 is your full kit path.

**OpenBot users:** `workflow/openbot/work-brief.json` shows the same workflow as OpenBot nodes and edges. Use it as a reference when you build it in the workflow editor. Replace `<AGENT:…>` with your own agents and `<TIMEZONE>` with yours.

**Other platforms** (Claude, n8n, a cron job calling an agent CLI, and so on): chain the steps so each step's output is the next step's input. Step 5 needs both step 4's and step 3's output.

## 6. Test the whole workflow

Run the workflow once by hand.

**It worked if:**

- the notify step gives you a path to `brief.html`;
- the page shows today's date, a painting, and items from your own projects, each with a working link;
- the footer names the apps that gave items ("using your GitHub, Linear and Slack");
- `index.html` in the archive folder lists the new brief;
- a second run on the same day does not repeat the same updates (they are in `seen.json` now).

## 7. Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `error: invalid JSON in …` | The writer added text around the JSON | Use a model that follows "JSON only" well |
| Brief is empty or says it could not check an app | The gatherer has no access to that app, or the token expired | Connect or reconnect the app for the gatherer agent; check its COULD NOT CHECK list |
| Items from projects you do not care about | `projects.md` is missing or too broad | Create or narrow `projects.md` (step 3) |
| Same updates every day | Step 5 ran with `--no-state`, or `seen.json` is not writable | Remove `--no-state`; check the archive folder is writable |
| `error: cannot read template` | The script was moved away from `templates/` | Keep `scripts/` and `templates/` side by side in `<KIT_DIR>` |
| No painting | The runner has no internet, or Wikimedia blocked a request without a User-Agent | Give it network access; keep the User-Agent line in step 3 |
| Wrong date on the page | The computer's timezone differs from yours | Set `WORK_BRIEF_TIMEZONE` |
