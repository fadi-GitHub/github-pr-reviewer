# GitHub PR Summarizer (MCP Server)

An MCP server that fetches pull requests from the GitHub REST API and runs them
through an LLM to produce summaries and lightweight reviews. It is a small,
honest demonstration of **MCP + LLM chaining**: the host (Claude Desktop,
Claude Code, etc.) calls a tool on this server, the tool itself calls another
model, and the result flows back through MCP.

## What this server does

It exposes seven tools to any MCP-compatible client.

| Tool | What it returns |
| --- | --- |
| `list_pull_requests` | A list of PRs in a repository, filtered by state. |
| `get_pull_request` | Curated metadata for one PR (title, author, branches, stats, body). |
| `list_pull_request_files` | File-level stats: which files were touched and by how much. |
| `get_pull_request_diff` | The raw unified diff, optionally truncated. |
| `summarize_pull_request` | An LLM-generated *what / how / risks* summary. |
| `review_pull_request` | An LLM-generated short code review. |
| `summarize_pr_url` | Convenience: pass a full URL like `https://github.com/owner/repo/pull/123`. |

Every `repo` argument accepts:

- `owner/repo`
- A repo URL (`https://github.com/owner/repo`)
- A PR URL (`https://github.com/owner/repo/pull/123`)

## How MCP + LLM chaining work here

```
  ┌──────────────────┐       MCP        ┌────────────────────┐
  │  Claude Desktop  │ ───────────────▶ │  This MCP server   │
  │  (the "host")    │ ◀─────────────── │  (server.py)       │
  └──────────────────┘                  └─────────┬──────────┘
                                                  │
                                  ┌───────────────┼───────────────┐
                                  ▼                               ▼
                       ┌──────────────────┐            ┌──────────────────┐
                       │  GitHub REST API │            │  OpenAI API      │
                       │  (PR + diff)     │            │  (summary/review)│
                       └──────────────────┘            └──────────────────┘
```

When the user asks Claude *"summarize PR #42 in owner/repo"*, Claude calls
`summarize_pull_request`. The tool fetches the PR metadata and the unified
diff from GitHub, sends them to OpenAI with a structured prompt, and returns
the summary back through MCP. The host model never has to load the raw diff
into its own context window.

## Requirements

- Python 3.10+
- A GitHub personal access token (read access to the repos you query)
- An OpenAI API key (only needed for the summarize / review tools)
- An MCP-compatible client

## Setup

```bash
git clone <your-repo-url> mcp-pr-summarizer
cd mcp-pr-summarizer

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# then edit .env and paste your GITHUB_TOKEN and OPENAI_API_KEY
```

## Running with the MCP Inspector

```bash
mcp dev server.py
```

Open the inspector URL it prints, click **Connect → Tools → List Tools**, pick
a tool such as `summarize_pull_request`, paste a repo and PR number, and run
it.

## Connecting to Claude Desktop

Open Claude Desktop → **Settings → Developer → Edit Config** and add:

```json
{
  "mcpServers": {
    "pr-summarizer": {
      "command": "/absolute/path/to/mcp-pr-summarizer/.venv/bin/python",
      "args": ["/absolute/path/to/mcp-pr-summarizer/server.py"],
      "env": {
        "GITHUB_TOKEN": "ghp_...",
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

You can either set the secrets here or rely on the `.env` file in the project
directory — `python-dotenv` will pick it up at startup.

Restart Claude Desktop, then try:

> *"Use the pr-summarizer to summarize https://github.com/openai/openai-python/pull/1500."*

## Connecting to Claude Code (CLI)

```bash
claude mcp add --transport stdio pr-summarizer -- \
  /absolute/path/to/mcp-pr-summarizer/.venv/bin/python \
  /absolute/path/to/mcp-pr-summarizer/server.py

claude mcp tools pr-summarizer
```

## Project layout

```
mcp-pr-summarizer/
├── server.py            # MCP entry point, registers all tools
├── github_client.py     # GitHub REST API calls (httpx, sync)
├── summarizer.py        # OpenAI Chat Completions wrapper
├── prompts.py           # System prompts for summary + review
├── repo_parser.py       # owner/repo and PR URL parsing
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## Notes on cost and tokens

- Diffs are truncated before being sent to the LLM (default 60k characters in
  `summarize_*` / `review_*`). Very large PRs will lose the tail of the diff;
  the prompt tells the model to flag truncation when it happens.
- Default model is `gpt-4o-mini` for cost. Override with the `model` argument
  on any tool call or by setting `OPENAI_MODEL` in `.env`.
- Each summarization call makes one GitHub API request for metadata, one for
  the diff, and one OpenAI completion.

## Troubleshooting

- **`401 Unauthorized` from GitHub** — your `GITHUB_TOKEN` is missing,
  expired, or lacks access to the repository. Private repos need explicit
  token access.
- **`403 rate limit exceeded`** — unauthenticated requests are rate-limited
  hard. Set `GITHUB_TOKEN`.
- **`OPENAI_API_KEY is not configured`** — the summarize/review tools need an
  OpenAI key. The non-LLM tools (`list_pull_requests`, `get_pull_request`,
  `list_pull_request_files`, `get_pull_request_diff`) work without one.
- **Diff is truncated** — increase the cap by passing a larger `max_chars`
  to `get_pull_request_diff`, or summarize the PR file by file using
  `list_pull_request_files` to pick targets first.

## License

MIT — see [LICENSE](LICENSE).
