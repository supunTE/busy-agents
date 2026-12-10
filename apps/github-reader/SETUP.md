# Setup: GitHub Reader

Written for a person or an agent to follow in order. `<APP_DIR>` is this app's folder; the installer fills it in for you (default `~/busy-agents/apps/github-reader`).

**Agents:** the user signs in to GitHub in their own terminal (step 2). Never ask for a GitHub token in chat; this app does not need one.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| GitHub CLI (`gh`) 2.0 or newer | Holds your GitHub login | `gh --version` |
| GitHub MCP server (`github-mcp-server`) | The read-only server your agent talks to | `github-mcp-server --version` |
| An agent platform that can run a **local (stdio) MCP server** | Starts `start.sh` on this computer | Your platform's docs, usually "add MCP server" with a command |

Install on macOS or Linux with [Homebrew](https://brew.sh):

```bash
brew install gh github-mcp-server
```

Elsewhere: `gh` from [cli.github.com](https://cli.github.com), `github-mcp-server` from its [releases page](https://github.com/github/github-mcp-server/releases) (put it on your `PATH`).

With the tool: `sh ~/.busy-agents/src/busy-agents.sh check github-reader` checks all of this, including step 2.

## 2. Sign in to GitHub

In your own terminal:

```bash
gh auth login --scopes repo,read:org
```

- `repo` lets it read your private repos; `read:org` lets it see your organisations and their repos.
- Already signed in? Add the scopes with `gh auth refresh --scopes repo,read:org`.
- Organisation with single sign-on (SAML)? After signing in, open the organisation on github.com once and authorise the GitHub CLI if it asks.

The token stays in your system's keychain, managed by `gh`.

## 3. Install the app

```bash
sh ~/.busy-agents/src/busy-agents.sh add github-reader
```

It copies the app to `~/busy-agents/apps/github-reader`. By hand: copy the `apps/github-reader` folder anywhere and use that path as `<APP_DIR>`.

## 4. Connect it to your agent

Add a local (stdio) MCP server with:

| Field | Value |
|---|---|
| Name | `github-reader` |
| Command | `/bin/sh` |
| Arguments | `<APP_DIR>/start.sh` |
| Environment | none needed |

**OpenBot:** your agent can add it for you as a local MCP server with the command and argument above (it asks you first). Nothing secret goes into the settings.

**Platforms with a JSON config** (Claude Desktop, Claude Code, Cursor and others): add the block from [connect/mcp.json](connect/mcp.json) to the platform's MCP config file.

Give only the agents that need it access to this server (for the Daily Work Brief: the gatherer).

### Optional settings

Set these in the server's environment if you need them:

| Setting | What it does | Default |
|---|---|---|
| `GITHUB_READER_TOOLSETS` | Tool groups to load, comma-separated, for example `repos,pull_requests,issues,actions`. All stay read-only. | `repos,pull_requests,issues` |
| `GITHUB_READER_HOST` | GitHub Enterprise host name. Sign in with `gh auth login --hostname <host>` first. | `github.com` |

## 5. Test

**With the tool:**

```bash
sh ~/.busy-agents/src/busy-agents.sh test github-reader
```

It starts the server, asks for its tool list (no GitHub data is read) and prints `PASS` with the number of read-only tools: 22 with the default tool groups. It fails if any tool could write.

**In your agent:** ask it to "list the 5 most recent commits in `<owner>/<repo>` with GitHub Reader", using a private or organisation repo you can open on github.com. It worked if you get real commits back.

## 6. Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `github-reader: not signed in` | No `gh` login on this computer | Step 2 |
| `gh ... not found` or `github-mcp-server not found` | Not installed, or in a folder the platform does not search | Step 1. `start.sh` also looks in `/opt/homebrew/bin`, `/usr/local/bin` and `~/go/bin` |
| `404 Not Found` for a repo you expect | Your account has no access, a missing scope, or the organisation blocks the GitHub CLI | Open the repo on github.com as yourself; run `gh auth refresh --scopes repo,read:org`; ask an organisation owner |
| `403` mentioning SAML or SSO | The login is not authorised for that organisation | Step 2, single sign-on note |
| The agent sees no GitHub tools | The server was not added, or the agent has no access to it | Step 4; restart the agent or reload its MCP servers |
| You need more than reading | This app is read-only by design | Use your platform's GitHub app with write access instead |
