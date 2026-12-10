# busy-agents

Ready-to-use kits that keep your AI agents busy with everyday life admin, so you don't have to be.

Each kit is a small workflow your agents run for you: the steps, the prompts, any scripts they need, and a setup guide. Kits are written for any agent platform, not one in particular.

## Kits

| Kit | What it does |
|---|---|
| [Daily Newspaper](kits/daily-newspaper) | Researches the day's top stories and publishes them as a newspaper page with an archive. Two editions: technology and world news. |
| [Daily Work Brief](kits/work-brief) | Reads your GitHub, Linear and Slack every weekday morning (read-only) and publishes a one-page brief: the one push for today, top to-dos and new updates. |

More kits are on the way.

## Install

Paste this into the AI agent you use (any platform that can run commands):

```text
Install busy-agents kits for me. Read https://github.com/supunTE/busy-agents/blob/main/INSTALL.md and follow it step by step. Ask me before creating any agent, workflow or schedule.
```

Your agent will ask which kits you want, then set them up one at a time and show you its progress. If your agent cannot run commands, it will give you the steps to do by hand instead.

The step-by-step guide your agent follows is [INSTALL.md](INSTALL.md). Prefer to do it yourself? Every kit has a `SETUP.md` you can follow by hand.

## How it works

- **Your agent** reads the guide, asks what you want, and creates agents and schedules on your platform only after you say yes.
- **A small shell script**, `busy-agents.sh`, does the exact parts: checks your computer, copies the kit to `~/busy-agents/kits/`, and runs a self-test. It needs only `git` and a terminal (macOS, Linux, or Windows with WSL or Git Bash).
- **Your keys stay yours.** The guide tells agents never to ask for passwords or API keys in chat.

## License

[MIT](LICENSE)
