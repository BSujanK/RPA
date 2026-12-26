# Guide

How to set up, run and evaluate CiteFold. Start with the [quick start](../README.md#quick-start), then come here for
the rest. Run every command from the repository root. The Python package and the command are both called `rpa`.

- [Settings](#settings)
- [Choosing how PDFs are read](#choosing-how-pdfs-are-read)
- [Connecting a model](#connecting-a-model)
- [Command line](#command-line)
- [The web page](#the-web-page)
- [What an answer's status means](#what-an-answers-status-means)
- [Using your own papers](#using-your-own-papers)
- [Privacy](#privacy)
- [Running it as a service](#running-it-as-a-service)
- [Evaluation](#evaluation)
- [Troubleshooting](#troubleshooting)

## Settings

Put settings in a file named `.env` in the repository root. [`.env.example`](../.env.example) lists the common ones. Every
setting in [`config.py`](../src/rpa/config.py) can be set there with the prefix `RPA_`, so `top_k` becomes `RPA_TOP_K`.
Restart the server after a change.

| Setting | Default | What it does |
| --- | --- | --- |
| `RPA_LOCAL_ONLY` | `false` | Turns models off completely. Every question returns passages only. |
| `RPA_DEFAULT_LOCAL` | `false` | Questions from people who have not signed in return passages only. Sign-in still works. |
| `RPA_PLAIN_PDF` | `false` | Uses the light PDF reader instead of Docling |
| `RPA_MODEL` | `gemini-helium` | The model for the command line and for a key kept on the server |
| `RPA_MAX_TOOL_CALLS` | `5` | Tool calls allowed for one question. 5 is also the maximum. |
| `RPA_DEADLINE_S` | `240` | Seconds allowed for one question |
| `RPA_MAX_COST_USD` | `0.75` | Dollars allowed for one question |
| `RPA_DAILY_BUDGET_USD` | `0` | The server takes no new questions once it has spent this in a day. 0 means no limit. |
| `RPA_TRACE_DAYS` | `0` | The server deletes traces older than this. 0 keeps them. |

A question can pass its time or cost limit by the one step that is already running.

## Choosing how PDFs are read

| | Light reader | Docling |
| --- | --- | --- |
| Setting | `RPA_PLAIN_PDF=true` | `RPA_PLAIN_PDF=false` |
| Time for 25 papers | About 3 minutes, download included | About 3 seconds a page, so close to half an hour |
| Disk | About 3 GB | About 5 GB |
| Sections | One for each page | The paper's real sections |
| Tables | Plain text | Rebuilt as tables, with damaged rows flagged |

Use Docling with the agent, since reading a section is one of its tools. With 16 GB of memory,
`uv run rpa ingest --workers 3` is faster. [How well Docling reads these papers](PARSING_QA.md).

Each reader has its own index. After switching, run `uv run rpa ingest` again.

## Connecting a model

### In the browser

Set `RPA_DEFAULT_LOCAL=true`, leave `RPA_LOCAL_ONLY` off, and start the server. Each person signs in with their own key:

| Provider | Model used | Get a key |
| --- | --- | --- |
| Gemini | Gemini 3.5 Flash-Lite | [aistudio.google.com](https://aistudio.google.com/apikey) |
| Groq | GPT-OSS 120B | [console.groq.com](https://console.groq.com/keys) |

The server checks the key with the provider before it starts a session. Your account's quotas and prices apply.

### On the server or the command line

Put one of these in `.env`:

| Provider | Key | Model |
| --- | --- | --- |
| Gemini | `GEMINI_API_KEY` | `RPA_MODEL=gemini-3.5-flash-lite` |
| Groq | `GROQ_API_KEY` | `RPA_MODEL=groq/openai/gpt-oss-120b` |
| Claude | `ANTHROPIC_API_KEY` | `RPA_MODEL=claude-opus-5-6` |

The recorded evaluation used Gemini 3.5 Flash-Lite. The Groq connection is covered by tests with recorded replies, not by
an evaluation run.

The command line uses this key straight away. The server uses it for people who have not signed in only when
`RPA_DEFAULT_LOCAL=false`. Everyone who can reach the server then spends your money, so set `RPA_API_KEYS` before you share
it.

## Command line

| Command | What it does |
| --- | --- |
| `uv run rpa ingest` | Downloads, reads and indexes the papers |
| `uv run rpa ask "..."` | Answers a question. Add `--mode rag` or `--mode agent` to choose; the default, `auto`, picks for you. |
| `uv run rpa trace last` | Shows every step of the last run, with tokens and cost |
| `uv run rpa serve` | Starts the web page and the API at http://127.0.0.1:8000 |
| `uv run rpa inspect 2310.08560` | Writes a page that shows each PDF page beside the text taken from it |

On Windows, these work in PowerShell as written.

## The web page

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/citation-dark.webp">
  <img src="assets/citation-light.webp" alt="Quotes on the left, and page 1 of LongMemEval on the right with the first quote highlighted" width="100%">
</picture>

The map on the right has one cell for each page of each paper. Pages that were read turn black and pages that were quoted
turn orange. Choose a quote to see its page with the words marked, or any cell to read that page.

Type `@` in the question box to pick a paper by name. In **Library**, find papers by title, year or ID, and select two to
draft a comparison. **Download answer and sources** saves the answer as Markdown.

## What an answer's status means

| Status | Meaning |
| --- | --- |
| `answered` | Every quote was found word for word in the passage it cites |
| `partial` | Something is missing or could not be supported. Bad quotes are marked. |
| `not_found` | No supporting passage was found |
| `unsupported` | No quote could be verified. Do not rely on it. |

A verified quote proves that the words are in the paper. It does not prove that the sentence citing them is right.

## Using your own papers

Edit [`corpus/papers.yaml`](../corpus/papers.yaml): each entry needs an arXiv ID, a short name, a year and a title. Then run
`uv run rpa ingest` again. Stop the server first, because the built-in index can be open in one process only.

The evaluation questions are written for the 25 papers that come with CiteFold.

## Privacy

- **Provider keys** entered in the browser are kept in the server's memory, never on disk. They are dropped when the person
  signs out, when the session ends (60 minutes by default) or when the server stops. Closing the tab does not sign out.
- **The provider** receives the key, the question and the passages found for it.
- **arXiv** receives search terms when the agent looks for new papers.
- **Traces** in `runs/` hold questions, answers and passages. Set `RPA_TRACE_DAYS` to have the server delete them.
- **The browser** keeps the session token and recent questions until the tab is closed.

Only enter a key on a server you trust, over HTTPS unless it is on your own machine. The server refuses provider sign-in
over plain HTTP from any other address.

## Running it as a service

```bash
cp .env.example .env
```

Fill in `RPA_API_KEYS`, which people will need to reach the server. `openssl rand -hex 32` makes a good one. If the
server should answer with its own model key, add the key and set `RPA_DEFAULT_LOCAL=false`. Otherwise people sign in with
theirs. Then:

```bash
docker compose run --rm app ingest
```

```bash
docker compose up -d
```

This runs the app and a Qdrant server. The app listens on this machine only, so put a TLS proxy in front of it before you
open it to others. It stops taking questions after $20 in a day and deletes traces after 30 days, unless you change that.

**API**

```bash
curl http://127.0.0.1:8000/v1/ask \
  -H "Authorization: Bearer $RPA_API_KEYS" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is MemGPT?", "mode": "auto"}'
```

| Path | Use |
| --- | --- |
| `POST /v1/ask` | Ask and wait for the whole answer |
| `POST /v1/ask/stream` | Ask and receive each step as it happens |
| `GET /v1/runs/{id}` | The trace of a run |
| `GET /v1/papers` | The papers in the index |
| `GET /healthz` | Is the process running? |
| `GET /readyz` | Is the index loaded? Check this before you send traffic. |
| `/docs` | Everything else |

**Before you open it to others**

- Run one copy. Sessions, spending limits and the arXiv request limit are kept in one process.
- API keys are shared secrets, and the daily limit covers the whole server rather than each key.
- Questions already running can finish after the daily limit is reached.
- Turn off response buffering in the proxy for `/v1/ask/stream`.
- Keep the headers `Authorization`, `X-Provider-Key` and `X-RPA-Session` out of the proxy's logs, and query strings too, since
  page requests can contain quotes.
- Check [the papers' licences](../corpus/README.md). The app shows pages from the PDFs to everyone who can reach it.

The log has one JSON line for each question, with its status, time, tokens and cost, but never the question itself.

The live demo is a smaller program with its own instructions: [`deploy/vercel`](../deploy/vercel/README.md).

## Evaluation

[`evals/questions.yaml`](../evals/questions.yaml) holds 10 single-fact questions, 10 comparisons, and 10 that need a paper
outside the index. Each has a gold answer and quotes that are checked against the papers.

```bash
uv run rpa eval run eval_runs/first
```

```bash
uv run rpa eval score eval_runs/first
```

```bash
uv run rpa eval traces eval_runs/first
```

```bash
uv run rpa eval report eval_runs/first
```

1. **run** answers all 30 with plain RAG, with the agent, and with no papers at all, which shows what the model already
   knew. It asks before spending: at most about $45 with the default limits. If it stops, run it again to continue.
2. **score** shows each answer beside the gold one, without saying which system wrote it. You give 0, 1 or 2.
3. **traces** shows the agent's steps, and you say whether its choice of tools was sensible.
4. **report** gives quality, tokens, seconds and cost for each question type, says which types justify the agent, and
   works out what routing would have saved.

The rule was fixed in advance: the agent is worth it for a question type if it wins more questions than it loses there.
Ten questions a type is few, so the report shows intervals. The questions were written by Claude while building this, so
check the gold answers as you score.

The [recorded run](../evals/results/2026-12-24-gemini-3.5-flash-lite/) cost $0.45 at list prices. It has 90 answers and no scores yet.

To do the first step on GitHub, add the repository secret `GEMINI_API_KEY`, start the **Evaluation** workflow and download
its `eval-run` artifact. It tries one question before paying for the rest, and removes the papers' text from the traces.

## Troubleshooting

| What you see | What to do |
| --- | --- |
| The library is empty, or `/readyz` says the index is not ready | Run `uv run rpa ingest`. If you changed `RPA_PLAIN_PDF`, the new reader needs its own index. |
| The index is already open in another process | Stop the other `rpa` command or server. The built-in index allows one at a time. |
| "Session expired" | Sign in again. `RPA_SESSION_MINUTES` changes how long a session lasts. |
| The provider rejects the key | Check that the key belongs to the provider you selected and can use the model |
| New papers could not be checked | arXiv is refusing requests from your address. Try again later. |
| No matching passages | Name a paper and a specific term. Passage search does not guess what you meant. |
