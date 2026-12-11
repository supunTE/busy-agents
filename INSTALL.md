# Install busy-agents kits (for agents)

_People: the prompt to paste into your agent is in the [README](README.md#install)._

You are installing kits from this repo for the user. Follow these steps in order. Keep it short: the tool below does the exact checks and copying, so you do not need to read kit files you are not told to read.

## Rules

- **Ask before you create** any agent, workflow, schedule or recurring job, and before you install software. Say what you will create and where.
- **Never ask the user to paste passwords, API keys or tokens into the chat.** If a kit or app needs one, the user types it into your platform's settings page, or into the app's setup script in their own terminal. Never put a secret in a command, file or message you write.
- **Never guess.** If a step fails twice, stop that kit, tell the user what failed and what they can do, and move on to the next kit.
- **Show progress** after every step as a checklist, for example:
  ```text
  daily-newspaper
  [x] prerequisites   [x] copied   [ ] sources   [ ] workflow   [ ] test   [ ] live run
  ```
- Do not change anything outside the kit's install folder and the workflows you were allowed to create.

## The tool

`busy-agents.sh` in this repo does the exact checks and copying. It is a plain shell script: it needs only `git` and a POSIX shell (macOS, Linux, or Windows with WSL or Git Bash). If you cannot run commands, skip to [Without the tool](#without-the-tool).

Get it once, or update it if it is already there:

```bash
if [ -d ~/.busy-agents/src/.git ]; then
  git -C ~/.busy-agents/src pull --ff-only
else
  git clone --depth 1 https://github.com/supunTE/busy-agents.git ~/.busy-agents/src
fi
```

All commands below use:

```bash
sh ~/.busy-agents/src/busy-agents.sh <command>
```

Exit codes: `0` ok, `1` a check or test failed (the output says how to fix it), `2` wrong command or name.

The repo has **kits** (workflows your agents run) and **apps** (small read-only connectors a kit can read from, only for what platforms cannot do themselves). The same commands work for both.

| Command | What it does |
|---|---|
| `list` | Kits and apps available, with versions and one-line descriptions |
| `show <name>` | Prints `kit.json` or `app.json`: capabilities, roles, sources, settings, when to use an app |
| `check <name>` | Checks this computer for the prerequisites; each `FAIL` comes with a `fix` |
| `add <name> [--dir D]` | Copies it to `~/busy-agents/kits/<name>` or `~/busy-agents/apps/<name>` (or D) and fills its folder path into its guides and prompts |
| `test <name> [--dir D]` | Runs the self-test on the installed copy |
| `updates` | Lists what is new for everything installed; changes nothing |
| `update <name> [--dir D]` | Backs up an installed copy and brings it to the newest version. Follow [UPDATE.md](UPDATE.md) for this |
| `doctor` | Re-checks everything installed |

## Steps

1. **Choose kits.** Run `list`. Show the user the kits as a short list and ask which ones to install (apps are installed later, only when a kit's sources need one). Make a checklist of the chosen kits.

2. **For each chosen kit, one at a time:**

   1. **Needs.** Run `show <kit>`. Confirm you (or agents on this platform) have every item in `requires.capabilities`. If one is missing, tell the user and ask whether to continue with the manual parts or skip the kit.
   2. **Prerequisites.** Run `check <kit>`. For each `FAIL` line, show its `fix`, and offer to do it (ask first). Run `check` again until everything passes.
   3. **Copy.** Run `add <kit>`. Use `--dir` only if the user asked for another folder. The `Installed … at <folder>` line gives the kit folder from now on. If it says the kit is already installed in another version, follow [UPDATE.md](UPDATE.md) for that kit instead.
   4. **Sources.** Only if `show` has a `sources` entry (the kit reads the user's own services):
      1. Look at the apps and connections already set up on this platform for the agents that will run the kit.
      2. For each kind in `sources.kinds`, suggest what fits: first a connected app, then the listed options. Each option says when to use it. Any other service of the same kind is fine too; the kit's prompts do not depend on one.
      3. Ask the user which sources to use and how. Set up only those.
      4. Platform app not connected yet: help the user connect it with the platform's own tools.
      5. busy-agents app chosen: run `add <app>`, follow its `SETUP.md` (which way to connect is explained there; pick the one that fits this platform), then run `test <app>`. Steps that need a token are done by the user on the settings page or in their own terminal.
      6. Write the user's choice to the file named in `sources.file` (see the kit's `SETUP.md` section 3).
   5. **Settings.** Read `SETUP.md` section 3 in the installed folder. For each entry in `settings` from `show`, ask the user only about ones marked required, or ones they want to change. Otherwise keep the defaults. If section 3 asks for a file the user fills in (for example a list of their projects), help them write it.
   6. **Workflow.** Read `SETUP.md` section 5 in the installed folder, and the prompt files it names. Tell the user what you will create: agents by role, models, schedule. Ask for a yes, then create them with this platform's own tools.
      - If the kit has editions, ask which editions they want.
      - If this platform cannot create workflows or schedules, give the user the steps from SETUP.md section 5 with the real paths filled in.
      - Then write `MY-SETUP.md` in the kit folder, so a later update finds everything: platform, workflow name, agent per role, models, schedule, editions, and any prompt you changed for the user. No secrets. Updates never touch this file.
   7. **Self-test.** Run `test <kit>`. It must print `PASS`. If not, show the output and use SETUP.md "Troubleshooting".
   8. **Live run.** Ask the user whether to run the new workflow once now. If yes, run it and check the result against SETUP.md section 6.
   9. **Tick the kit** in the checklist and move to the next one.

3. **Summary.** End with one table: kit, status (installed, partly installed, skipped), sources and apps it reads from, what was created (agents, workflows, schedules), anything the user still has to do.

## Without the tool

If you cannot run commands, for each kit the user chose:

1. Open `kits/<kit>/SETUP.md` in this repo.
2. Walk the user through it section by section, one step at a time, waiting for them to confirm each step.
3. Fill in paths and names they give you, so they can copy and paste each command or prompt.
