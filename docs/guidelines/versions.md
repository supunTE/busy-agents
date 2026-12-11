# Versions and changelogs

Every kit and app has its own version, so people update only what they use.

## Where things live

| What | Where |
|---|---|
| Version | `version` in `kits/<name>/kit.json` or `apps/<name>/app.json` |
| What changed | `kits/<name>/CHANGELOG.md` or `apps/<name>/CHANGELOG.md`, newest first |
| What a user has | `.busy-agents` in their installed folder, written by the tool |

The installer, `busy-agents.sh`, has its own number in `BA_VERSION`.

## The rules

1. **Every change to a kit or app ends in a version.** No commit stays without one when you push.
2. **The files decide the smallest step**, not the person. `tools/versions.py` works it out; you may go higher, never lower.
3. **One step at a time.** Raise one number by 1 and set the ones after it to 0. Never skip, reuse or lower a number.
4. **Two commits:** first the change, then the version. A commit cannot contain its own number, and the changelog has to name it.
5. **A version that was pushed never changes.** Found a mistake? Make the next version.
6. **Do not rewrite commits that a changelog names**; their numbers would change. After squashing other commits, run the check again.

## Which number to raise

Take the highest row that fits.

| What changed | Raise | Example |
|---|---|---|
| App permissions (`manifest.json`), a setting removed, renamed or newly required: users redo part of the setup | Major | `0.2.0` to `1.0.0` |
| Anything in `workflow/` except `workflow.md`, anything in `connect/`, a file users fill in (`*.example.md`), or settings, sources, editions, secrets or requirements in the json: users copy or add something | Minor | `0.2.0` to `0.3.0` |
| Everything else, such as scripts, page design and guides: users only take the new files | Patch | `0.2.0` to `0.2.1` |

Even a typo in a prompt is a minor step, because users have to copy that prompt again. Go higher than the table when users have to do more than the files show (`--level`).

A new kit or app starts at `0.1.0`.

## Publish a new version

1. **Commit the change** as usual.
2. **Start the version:** `python3 tools/versions.py release <name>`. It picks the number, writes it to the json, and drafts the changelog with the commit numbers.
3. **Rewrite the `TODO` points** in the changelog in plain words:

   ```markdown
   ## 0.3.0 (2026-01-31)

   - **Prompts:** step 2 also reads calendar events. ([abc1234](https://github.com/supunTE/busy-agents/commit/abc1234))
   - **After updating:** copy the prompt of step 2 into your workflow.
   ```

   - Start each point with the part that changed: Sources, Prompts, Build script, Page design, Settings, Connection, Setup guide.
   - One short sentence per point, with the commit number. Merge points or drop the ones users do not notice, but keep every commit number.
   - **After updating** says what users do now. Minor and major versions always need it.
4. **Check:** `python3 tools/versions.py check` must end with `All versions are in order.`
5. **Commit** the json and `CHANGELOG.md` together: `Release <name> 0.3.0`.
6. **Check again, then push.** People get it the next time they use the update prompt.

Changed `busy-agents.sh`? Raise `BA_VERSION` in the same commit: patch for a fix, minor for a new command or option, major when an existing command works differently.

## What the check catches

- A change that is in no version, or a version without a changelog entry.
- A step that is too small, skipped or lowered.
- A missing commit number, or one from another kit, app or branch.
- A commit number in any other guide that no longer exists, for example after squashing. Use `abc1234` in examples.
- A missing **After updating** point, a leftover `TODO`, or a wrong date.
- `busy-agents.sh` changed without a new `BA_VERSION`.
- A kit or app without a row in `README.md`.

It cannot judge the words. Read the points once as someone who uses the kit.
