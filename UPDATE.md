# Update busy-agents kits (for agents)

_People: the prompt to paste into your agent is in the [README](README.md#update)._

You are checking the user's installed kits and apps for new versions. Tell them what is new, ask what to update, then update only that. Follow these steps in order.

## Rules

- **Change nothing before the user has chosen** what to update. Checking is always safe.
- **Ask again before you change a live workflow**, agent, schedule or connection. Say exactly which steps change.
- **Never ask the user to paste passwords, API keys or tokens into the chat.** An update never needs a saved token again unless the changelog says so.
- **Keep the user's own edits.** Never overwrite a prompt, setting or file they changed without showing them.
- **Do not update a kit while its workflow is running.** If an update fails twice, stop that one, tell the user, and go on with the next.

## Steps

1. **Get the newest version of the tool and kits.** This does not touch anything installed.

   ```bash
   if [ -d ~/.busy-agents/src/.git ]; then
     git -C ~/.busy-agents/src pull --ff-only
   else
     git clone --depth 1 https://github.com/supunTE/busy-agents.git ~/.busy-agents/src
   fi
   ```

2. **Check.** Run `sh ~/.busy-agents/src/busy-agents.sh updates`. It compares everything installed with the newest versions:

   | Line | Meaning |
   |---|---|
   | `UPDATE` | A newer version exists. Below it: what changed in every version since the installed one, with commit numbers, and the command to run |
   | `OK` | Up to date |
   | `GONE` | No longer in the repo. The user's copy keeps working; nothing to do |

   - `Nothing installed`: ask the user whether they used another folder, or copied a kit by hand. If they did, read the `version` in that folder's `kit.json` or `app.json` and the newer parts of `CHANGELOG.md` in `~/.busy-agents/src`, go on with step 3, and use `update <name> --dir <folder>` in step 5. If they have none, offer [INSTALL.md](INSTALL.md) and stop.
   - `Updates available: 0`: tell the user everything is up to date and stop.

3. **Tell the user what is new**, in short points, one block per kit or app, in plain words. Keep the commit numbers. For example:

   ```text
   Daily Work Brief: 0.1.0 -> 0.2.0
   - Sources: you pick where the brief reads from (76d3ac0)
   - Prompts: steps 1, 2 and 4 changed (76d3ac0)
   - After updating: create sources.md, copy 3 prompts into your workflow
   ```

4. **Ask what to update:** all of them, only some (let them pick), or nothing now. Wait for the answer. If a chosen kit's update needs an app that is not installed or is out of date, say so.

5. **For each chosen one, one at a time, apps before kits:**

   1. **Prerequisites.** Run `check <name>`. Offer the `fix` for each `FAIL` (ask first).
   2. **Update the files.** Run the `update` command that step 2 printed. It saves a full backup of the old copy first, then prints what happened to each file:

      | Line | What to do |
      |---|---|
      | `changed`, `new`, `removed` | Nothing; done for you |
      | `KEPT` | Nothing; the user's edit is still there |
      | `MERGE` | The user had edited this file and the new version changed it too. The new file is in place. Compare it with the one in the backup, show the user the difference, and put their edit back if they want it |
      | `NOTE` | It was installed without a record, so edits cannot be told apart. Compare the files listed as `changed` with the backup yourself |

   3. **After updating.** Do what "After updating" says for every version that was new, oldest first. Ask the user only for settings that are new.
   4. **The live workflow.** Platforms keep their own copy of the prompts, so updating files does not change them. If a file in `workflow/` is listed as `changed`:
      - Find the workflow with `MY-SETUP.md` in the kit folder if it is there; otherwise look for it on the platform and confirm with the user.
      - Compare each changed step in the backup with the new one, then with the live step. Keep the user's own changes, agents, models, schedule and paths.
      - Tell the user which steps you will change, and ask for a yes. Then change only those, with the platform's own tools. If you cannot edit workflows, give the user each new prompt and where it goes.
      - Update `MY-SETUP.md` (see [INSTALL.md](INSTALL.md) step 2.6).
   5. **Test.** Run `test <name>` (with the same `--dir`, if any). It must print `PASS`. For a kit whose workflow changed, ask whether to run it once now.

6. **Summary.** One table: name, old and new version, status (updated, skipped, failed), what changed in the live workflow, where the backup is, anything the user still has to do.

## Undo an update

Rename the installed folder, then copy the backup folder that `update` printed to the old place. Put the old prompts back into the live workflow if you changed them. Ask the user before deleting old backups in `~/busy-agents/backups`.

## Without the tool

If you cannot run commands: ask the user to open `kit.json` (or `app.json`) in their installed folder and tell you the `version`. Compare it with the same file in this repo, read the newer parts of that kit's `CHANGELOG.md`, and do steps 3 and 4 above. Then walk the user through keeping a copy of their folder, replacing the files, and "After updating".
