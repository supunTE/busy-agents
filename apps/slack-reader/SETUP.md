# Setup: Slack Reader

Written for a person or an agent to follow in order. `<APP_DIR>` is this app's folder; the installer fills it in for you (default `~/busy-agents/apps/slack-reader`).

**Agents:** the user does steps 2 and 4 themselves, in Slack and in their own terminal or settings page. Never ask for the Slack token in chat, never put it in a command, file or message you write, and never print it.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| A Slack workspace where you may install apps | You create your own small app there | Some workspaces need an admin to approve new apps |
| Node.js 18 or newer, with `npx` | Way B runs the bridge and the read-only guard | `node --version` |
| `curl` | `token.sh` checks your token with Slack | `curl --version` |

With the tool: `sh ~/.busy-agents/src/busy-agents.sh check slack-reader`.

## 2. Create your Slack app (you, in the browser)

1. Open [api.slack.com/apps](https://api.slack.com/apps) and choose **Create New App**, then **From a manifest**.
2. Pick your workspace and paste the contents of [manifest.json](manifest.json). It asks for **user scopes only**, all of them for reading. Rename the app if you like.
   - Using Slack Lists? Add `lists:read` to the user scopes.
3. Create the app. If **Create and Install** is greyed out, create it first, then open **OAuth & Permissions** and choose **Install to Workspace**.
4. Open **Agents** in the app's menu and switch on **Model Context Protocol**. Without this, Slack answers "App is not enabled for Slack MCP server access". (Do not use the separate "MCP Servers / Add MCP server" page.)
5. Switching it on can add write scopes and a bot scope (`mcp:connect`). In **OAuth & Permissions**, remove every scope that is not in `manifest.json` where Slack lets you; some may be locked. Then **reinstall** the app.
6. In **OAuth & Permissions**, find the **User OAuth Token** (it starts with `xoxp-`). Keep the page open for step 4. Not the bot token (`xoxb-`).

After any reinstall, Slack may issue a new token: save it again (step 4).

## 3. Install the app files

```bash
sh ~/.busy-agents/src/busy-agents.sh add slack-reader
```

It copies the app to `~/busy-agents/apps/slack-reader`. By hand: copy the `apps/slack-reader` folder anywhere and use that path as `<APP_DIR>`.

## 4. Connect it: pick one way

**Agents, choose for the user:**

- The platform has a settings page where the user can type a header for an MCP server (for example OpenBot): **Way A**, unless the user wants the read-only guard.
- The platform can run a local MCP server but has no such page: **Way B**.
- The user wants writing tools hidden and blocked, whatever the token can do: **Way B**.

### Way A: your platform's settings page

The user adds an MCP server on the platform's settings page:

| Field | Value |
|---|---|
| Name | `slack` |
| Type | HTTP (remote) |
| URL | `https://mcp.slack.com/mcp` |
| Header | `Authorization` = `Bearer ` followed by the `xoxp-` token, typed or pasted by the user into this field |

Then use the page's connection test if it has one. Use the header, not an OAuth "Sign in" button: Slack's MCP server does not accept the platform's sign-in for this app. The same values are in [connect/settings-page.json](connect/settings-page.json), without the token.

**OpenBot:** add the server in OpenBot's MCP server settings with that header, then test the connection.

Way A talks to Slack directly, so the read-only guard is not in the path: your token's scopes decide what is possible. If the page can also set **environment variables for a local command**, you can have both: command `/bin/sh`, argument `<APP_DIR>/start.sh`, and the token in the variable `SLACK_READER_TOKEN` on that page.

### Way B: the setup script

1. The user runs this **in their own terminal** (not through the agent):

   ```bash
   sh "<APP_DIR>/token.sh" setup
   ```

   It asks for the token without showing it, checks it with Slack (who and which workspace), warns about any write scopes, and saves it: macOS Keychain, Linux Secret Service, or else `~/.config/busy-agents/slack-reader/token` readable only by you.

2. Add a local (stdio) MCP server:

   | Field | Value |
   |---|---|
   | Name | `slack-reader` |
   | Command | `/bin/sh` |
   | Arguments | `<APP_DIR>/start.sh` |

   Platforms with a JSON config: use [connect/mcp.json](connect/mcp.json). Nothing secret goes into the config; `start.sh` reads the token from where `setup` saved it.

Other commands: `sh "<APP_DIR>/token.sh" check` (check the saved token), `forget` (delete it), `where` (which store is used).

Either way, give only the agents that need it access to this server (for the Daily Work Brief: the gatherer).

## 5. Test

**With the tool:**

```bash
sh ~/.busy-agents/src/busy-agents.sh test slack-reader
```

It always checks the read-only guard (offline). With a token saved by Way B, it also checks the token with Slack and lists the tools Slack offers through `start.sh`, without reading any messages. With Way A it says no token is saved on this computer, which is expected.

**In your agent:** ask it to "list my Slack conversations, including private channels and direct messages, and summarise the last day in one of them". It worked if you get real conversations back, including a private one.

## 6. Reading tips (for agents)

- Slack's search only sees **public channels**. For a full picture: list the user's conversations of all four kinds (public channels, private channels, direct messages, group messages), then read each one for the time window. Use search only as an extra pass.
- Canvases on the free plan fail with `not_supported_free_team`: read them through the file tools instead.
- Each person needs their own token. To let a teammate use it, add them as a **Collaborator** on the Slack app, or have them create the app in their workspace from the same `manifest.json`.

## 7. Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| "App is not enabled for Slack MCP server access" | Model Context Protocol is off in the Slack app | Step 2.4 |
| `invalid_auth` or `not_authed` | Wrong token, or the bot token was copied | Copy the **User** OAuth Token (`xoxp-`) again; run `token.sh setup` or update the settings page |
| `token_revoked` or `token_expired` | The app was reinstalled or removed | Reinstall the app (step 2.3), then save the new token |
| `missing_scope` | A read scope is missing | Add it under **OAuth & Permissions**, reinstall, save the new token |
| `no Slack token saved` (Way B) | `setup` was not run, or ran as another user | Run `sh "<APP_DIR>/token.sh" setup` in your own terminal |
| `run setup in your own terminal` | `setup` was run by an agent without a terminal | The user runs it themselves; it needs a real terminal to hide the token |
| The token warns about write scopes | Slack added them with MCP access | Remove them where Slack allows (step 2.5); use Way B for the guard |
| Private channels or DMs missing | Search was used alone | See "Reading tips" |

## 8. Remove it

1. Way B: `sh "<APP_DIR>/token.sh" forget`. Way A: delete the server on the settings page.
2. Remove the MCP server from your agent platform.
3. At [api.slack.com/apps](https://api.slack.com/apps), open the app and remove it from the workspace (or delete the app). This also revokes the token.
