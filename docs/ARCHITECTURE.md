# Architecture

This describes the full application in `src/rpa`. The live demo is a [smaller program](../deploy/vercel/README.md).

## From PDF to index

```mermaid
flowchart LR
    M[corpus/papers.yaml] --> D[Download from arXiv]
    D --> P{PDF reader}
    P -->|Docling| S[Sections, paragraphs, tables]
    P -->|light reader| T[Text by page]
    S --> C[Passages]
    T --> C
    C --> V[(Qdrant:<br/>meaning and keywords)]
```

Every passage keeps its paper, section and page, so a quote can always be traced to a place in the PDF. Reference lists are
kept but are not searchable. The index name records the model and the passage format it was built with, so an index that
does not match is refused rather than searched.

## From question to answer

```mermaid
sequenceDiagram
    participant U as Browser or command line
    participant S as Service
    participant A as Agent
    participant T as Tools
    participant V as Quote check
    U->>S: question
    S->>S: route: plain RAG or agent
    S->>A: question and limits
    loop until it can answer, or a limit is reached
        A->>T: search, read a section, or search arXiv
        T-->>A: numbered passages
        A->>A: grade the search, rewrite it once if weak
    end
    A->>V: answer with quotes
    V-->>A: bad quotes, for one repair
    V-->>U: checked answer
```

**Plain RAG** makes one search and one model call. It shares its search, model, answer format and quote check with the agent, so
comparing the two is fair.

**The agent** has three tools:

| Tool | Returns |
| --- | --- |
| `search_index(query)` | Up to 12 passages from the index |
| `read_section(paper_id, section)` | A section and its subsections. An unknown name returns the paper's outline. |
| `search_arxiv(query)` | Up to 5 papers with their abstracts. The agent can then open one with `read_section`. |

**Without a model**, `local.py` picks the best matching sentences from the search results. It writes no text of its own.

## Rules the code enforces

Each has a test.

1. No answer is called `answered` unless every quote in it was found in the passage it cites.
2. A question uses at most 5 tool calls and one query rewrite, whatever the model asks for.
3. A question cannot pass its time or cost limit by more than the step already running.
4. Every run leaves a trace, including one that crashes.
5. arXiv gets at most one request every 3 seconds from a process. Repeats come from a cache.
6. Papers are treated as untrusted. The tools only read, and only papers found in this run or named by the person can be opened.

Rule 1 proves that a quote exists. It does not prove that the quote supports the sentence. That is what hand scoring is for.

## Where things are

| Part | Files in `src/rpa/` |
| --- | --- |
| Settings and shared types | `config.py`, `models.py` |
| Getting and reading papers | `arxiv.py`, `parsing.py`, `structure.py`, `plain_pdf.py`, `library.py` |
| Search | `embed.py`, `index.py` |
| Models | `llm.py` (the shared interface, and Claude), `gemini.py`, `groq.py`, `prompts.py` |
| Answering | `service.py`, `router.py`, `baseline.py` (plain RAG), `agent.py`, `tools.py`, `local.py` |
| Checking | `answer.py` (quotes), `tables.py` (damaged table rows), `pages.py` (marks on the PDF page) |
| Running it | `api.py`, `sessions.py`, `ops.py` (daily budget, log, old traces), `trace.py`, `cli.py`, `inspection.py` |
| Evaluation | `evaluation/` |
| Web page | `static/`, built from `web/` |

Elsewhere: `corpus/` lists the papers, `evals/` holds the questions and recorded results, `tests/` needs no network, key or
papers, and `deploy/vercel/` builds the live demo.

## The browser and the server

The web page is React and TypeScript. It asks through `/v1/ask/stream`, which sends each step as it happens, so the map can
follow the search. A person's provider key goes to the server once, at sign-in. After that the browser sends a random session
token, and the key stays in the server's memory until the session ends.

Sessions, the daily budget and the arXiv limit live in one process. Running several copies would need them moved to a shared store.
