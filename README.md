![Five fluffy little robots at a wooden desk, busy printing a newspaper, ticking off a to-do list, sorting letters, keeping a calendar and stacking receipts, under the title Busy Agents](docs/images/cover.jpg)

# busy-agents

Ready-to-use workflows for AI agents like OpenBot, Grok Bot, Claude Code, Codex, OpenClaw and Hermes Agent. They keep your agents busy with everyday life admin, so you don't have to be.

Each kit is a small workflow your agents run for you: the steps, the prompts, any scripts they need, and a setup guide.

**Works with:** tested on [OpenBot](https://github.com/nightly-labs/openbot). Written for any AI agent that can run commands, search the web and work on a schedule, such as Grok Bot, Claude Code, Codex, OpenClaw or Hermes Agent. Those are not tested yet, so if you try one, [tell us how it went](https://github.com/supunTE/busy-agents/issues).

## Kits

| Kit | What it does |
|---|---|
| [Daily Newspaper](kits/daily-newspaper) | Researches the day's top stories and publishes them as a newspaper page with an archive. Two editions: technology and world news. |
| [Daily Work Brief](kits/work-brief) | Reads the work sources you pick (for example GitHub, Linear and Slack) every weekday morning, read-only, and publishes a one-page brief: the one push for today, top to-dos and new updates. |

More kits are on the way.

## Apps

Kits read your services through the apps your platform already has. These small read-only connectors are only for what a platform cannot do on its own; your agent suggests one when it fits and installs only the ones you choose.

| App | Use it when |
|---|---|
| [GitHub Reader](apps/github-reader) | Your platform's GitHub app cannot reach private or organisation repos (the organisation has not approved it). Reads as you through the GitHub CLI. |
| [Slack Reader](apps/slack-reader) | Your platform's Slack app cannot read your private channels and direct messages, or there is none. You create your own small Slack app; your token never goes into a chat. |

## Install

Paste this into the AI agent you use (any platform that can run commands):

```text
Install busy-agents kits for me. Read https://github.com/supunTE/busy-agents/blob/main/INSTALL.md and follow it step by step. Ask me before creating any agent, workflow or schedule.
```

Your agent will ask which kits you want, then set them up one at a time and show you its progress. If your agent cannot run commands, it will give you the steps to do by hand instead.

The step-by-step guide your agent follows is [INSTALL.md](INSTALL.md). Prefer to do it yourself? Every kit has a `SETUP.md` you can follow by hand.

## Update

Paste this into your agent now and then:

```text
Check my busy-agents kits for updates. Read https://github.com/supunTE/busy-agents/blob/main/UPDATE.md and follow it step by step. Tell me what is new in short points, then ask me whether to update all, some or none before changing anything.
```

Every kit and app has its own version and a `CHANGELOG.md` that says what changed and in which commit. Your old copy is backed up first, and your own edits are kept or shown to you. The guide your agent follows is [UPDATE.md](UPDATE.md).

## How it works

- **Your agent** reads the guide, asks what you want, and creates agents and schedules on your platform only after you say yes.
- **A small shell script**, `busy-agents.sh`, does the exact parts: checks your computer, copies kits to `~/busy-agents/kits/` and apps to `~/busy-agents/apps/`, runs a self-test, and finds and installs updates. It needs only `git` and a terminal (macOS, Linux, or Windows with WSL or Git Bash).
- **Your keys stay yours.** The guide tells agents never to ask for passwords or API keys in chat. You type them into your platform's settings page or an app's hidden prompt.

## License

[MIT](LICENSE)
