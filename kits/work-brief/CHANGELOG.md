# Changelog: Daily Work Brief

Newest first. Each point names the part that changed and the commit that changed it.

## 0.2.0 (2026-12-10)

- **Sources:** you pick where the brief reads from (any code host, issue tracker, team chat or other service), in a new `sources.md`. It is no longer fixed to GitHub, Linear and Slack. ([76d3ac0](https://github.com/supunTE/busy-agents/commit/76d3ac0))
- **Prompts:** steps 1, 2 and 4 follow `sources.md` instead of naming fixed apps. ([76d3ac0](https://github.com/supunTE/busy-agents/commit/76d3ac0))
- **Build script:** shows `sources.md` to the gatherer, and the page footer can name any source. ([76d3ac0](https://github.com/supunTE/busy-agents/commit/76d3ac0))
- **Setup guide:** new "Your sources" section, with when to use a platform app or a busy-agents app. ([76d3ac0](https://github.com/supunTE/busy-agents/commit/76d3ac0))
- **After updating:** create `sources.md` (SETUP.md section 3), then copy the prompts of steps 1, 2 and 4 from `workflow/steps.md` into your workflow. `projects.md` and your archive stay as they are.

## 0.1.0 (2026-12-10)

- **First version:** weekday brief from GitHub, Linear and Slack, read-only, with an archive. ([1748282](https://github.com/supunTE/busy-agents/commit/1748282))
