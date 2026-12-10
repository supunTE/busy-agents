# GitHub Reader

Read-only GitHub for your agents, signed in as you through the GitHub CLI.

It runs GitHub's official MCP server (`github-mcp-server`) on your computer with `--read-only` switched on, and hands it the token from your own `gh` login each time it starts. Nothing is stored by this app.

```mermaid
flowchart LR
  A[Your agent] -->|MCP, local| S[start.sh]
  S -->|asks for your token| G[gh auth token]
  S -->|starts with --read-only| M[github-mcp-server]
  M -->|reads as you| H[(GitHub: your repos,<br/>private and organisation repos)]
```

## When to use it

Use your platform's own GitHub app first. Use this one only when that app cannot do the job:

| Situation | Use |
|---|---|
| Your platform has a GitHub app and it sees every repo you need | The platform's app |
| The repos belong to an organisation that has not approved your platform's GitHub app (organisations often block third-party apps until an owner approves them) | **GitHub Reader** |
| Your platform has no GitHub app, but can run local MCP servers | **GitHub Reader** |
| You need your agent to comment, review, merge or change anything | Not this app, it never writes. Use the platform's app with write access, on purpose |

Why it gets further: it signs in as **you**, with the GitHub CLI login you already use for `git`, so it sees what you can see, including private and organisation repos. The GitHub CLI is GitHub's own app, so it is usually allowed where an organisation blocks third-party apps. If an organisation blocks it too, its repos answer `404` and only an owner can change that.

## What it can do

22 read tools (GitHub MCP server 2.3.0, tool groups `repos`, `pull_requests`, `issues`):

| Area | Tools |
|---|---|
| Find | `search_repositories`, `search_code`, `search_commits`, `search_issues`, `search_pull_requests` |
| Pull requests | `list_pull_requests`, `pull_request_read` (details, diff, files, commits, reviews, comments, check runs and status) |
| Issues | `list_issues`, `issue_read` (details, comments, labels, parent and sub-issues), `list_issue_types`, `list_issue_fields`, `get_label` |
| Code and history | `get_file_contents`, `list_branches`, `list_commits`, `get_commit`, `list_tags`, `get_tag` |
| Releases and people | `list_releases`, `get_latest_release`, `get_release_by_tag`, `list_repository_collaborators` |

Useful searches: `review-requested:@me is:open` and `author:@me is:open` for pull requests, `assignee:@me is:open` for issues, `org:<your-org>` to stay inside one organisation.

## What it cannot do

- **No writes.** The server runs with `--read-only`, so it offers no tool that creates, comments, reviews, merges, labels or deletes. The self-test fails if one ever appears.
- **Be clear about the token:** your `gh` login itself can write (that is how `git push` works). The safety comes from `--read-only`, not from the token. Do not start `github-mcp-server` yourself without it.
- No GitHub Actions logs, Projects boards, Discussions, notifications or security alerts by default. Add tool groups with `GITHUB_READER_TOOLSETS` (see [SETUP.md](SETUP.md)); they stay read-only.
- It reads only what your GitHub account can read. A `404` means your account has no access to that repo.
- It runs on the computer where `gh` is signed in. A cloud-only agent cannot use it.

## Set it up

Follow [SETUP.md](SETUP.md).
