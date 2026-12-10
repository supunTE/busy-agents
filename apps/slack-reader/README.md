# Slack Reader

Read-only Slack for your agents, signed in as you through a small Slack app you create yourself.

It connects your agent to Slack's official MCP server (`https://mcp.slack.com/mcp`) with your own **user token**, so the agent reads what you can read: public and private channels, direct and group messages, files and canvases. You keep the token out of chats: you type it into a hidden prompt or into your platform's settings page.

```mermaid
flowchart LR
  A[Your agent] -->|MCP, local| P[readonly-proxy.js<br/>hides and blocks writing tools]
  P --> R[mcp-remote]
  R -->|asks for the header| T[token.sh<br/>Keychain or private file]
  R -->|your user token| S[(Slack MCP server)]
```

## When to use it

Use your platform's own Slack app first. Use this one only when that app cannot do the job:

| Situation | Use |
|---|---|
| Your platform has a Slack app that reads every channel and direct message you need | The platform's app |
| Your platform's Slack app cannot be installed in your workspace, or cannot read private channels and direct messages | **Slack Reader** |
| Your platform has no Slack app, but can run local MCP servers or add MCP servers with a header | **Slack Reader** |
| You want your agent to post, react or edit | Not this app, it only reads |

## What it can do

- Search messages, files and people; read channels, threads, direct and group messages, canvases and user profiles, through Slack's own MCP tools.
- Read private channels and direct messages that **you** are in, because it uses your user token (`xoxp-`) rather than a bot.
- With the local way (`start.sh`), hide and refuse every Slack tool that could change something. A tool is offered only when its name starts with a reading verb (search, read, list, get, find, lookup, fetch, view); new tools stay hidden until they match.

## What it cannot do

- **No writing.** No posting, reacting, editing or creating canvases.
  - With the local way, the read-only guard blocks those tools even if your token could do them.
  - With your platform's settings page, read-only comes only from your token's scopes. Slack adds some write scopes when you switch on its MCP access, and may not let you remove all of them. Prefer the local way if that matters to you.
- Slack's search covers **public channels only**. To see private channels and direct messages, the agent lists your conversations and reads each one (see [SETUP.md](SETUP.md), "Reading tips").
- Canvases on Slack's free plan cannot be read with the canvas tool (`not_supported_free_team`); read them as files instead.
- One token is one person in one workspace. Each person who uses it creates or joins the app and saves their own token.
- Your workspace may need an admin to approve the app before you can install it.

## Set it up

Follow [SETUP.md](SETUP.md). You create the Slack app from our [manifest.json](manifest.json) (read scopes only), then connect it one of two ways:

| Way | For | Token goes |
|---|---|---|
| **A. Settings page** | Platforms with a settings page for MCP servers (for example OpenBot) | Into a header field on that page, typed by you |
| **B. Setup script** | Platforms that can run a local MCP server but have no such page, or when you want the read-only guard | Into a hidden prompt; saved in your Keychain or a private file |
