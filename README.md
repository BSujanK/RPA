<p align="center">
  <img src="web/src/icon.svg" alt="CiteFold logo" width="80">
</p>

<h1 align="center">CiteFold</h1>

<p align="center"><em>Ask a paper. Get the page.</em></p>

<p align="center">
  <a href="https://github.com/BSujanK/CiteFold/actions/workflows/ci.yml"><img src="https://github.com/BSujanK/CiteFold/actions/workflows/ci.yml/badge.svg" alt="Continuous integration"></a>
  <a href="https://citefold.vercel.app/"><img src="https://img.shields.io/badge/Open-CiteFold-ff5924" alt="Open CiteFold"></a>
  <img src="https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776ab" alt="Python 3.12 or 3.13">
  <a href="corpus/papers.yaml"><img src="https://img.shields.io/badge/Library-25%20papers-202020" alt="25 papers"></a>
</p>

<p align="center">
  <a href="https://citefold.vercel.app/">Live app</a> ·
  <a href="#results">Results</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="docs/GUIDE.md">Operator guide</a> ·
  <a href="docs/RETRIEVAL.md">Retrieval study</a>
</p>

---

CiteFold helps you check a research claim against the paper that made it. Ask a question across a library of PDFs, compare passages from different authors, and open a citation to read the surrounding paragraph on the original page.

**Try it without a key.** Open the [live app](https://citefold.vercel.app/), choose **Continue with local search**, and ask *Which embedding model did Voyager use for its skill library?* Click the first quote. On [page 6](https://arxiv.org/pdf/2305.16291#page=6), the authors name `text-embedding-ada-002` for text embeddings and GPT-4 for code generation. Seeing both in the same passage makes it clear which model did which job.

<p align="center">
  <img src="docs/assets/voyager.png" alt="Voyager search results alongside page 6 with the matching sentence highlighted" width="100%">
</p>

## What you can do

- **Find a passage.** Search 541 pages across [25 papers on memory in language agents](corpus/papers.yaml). Each cell on the paper map represents one page.
- **Compare papers.** Select two titles in the library and ask how their methods differ. Try *What do Mem0 and MemInsight each store about a conversation?*
- **Check the evidence.** Open the source page, read before and after the highlight, then download the answer and its references as Markdown.
- **Look beyond the library.** Run the full research agent locally to search arXiv when the starting collection lacks evidence.

<p align="center">
  <img src="docs/assets/workspace.png" alt="Question workspace with a map of all 541 pages" width="49%">
  <img src="docs/assets/library.png" alt="Library selector with titles, years, page counts and arXiv IDs" width="49%">
</p>

### Which version should I use?

| Where you run it | What answers the question | Can it search arXiv? |
| --- | --- | --- |
| [Hosted demo](https://citefold.vercel.app/) without a key | Keyword search returns passages from the hosted collection | No |
| Hosted demo with Gemini or Groq | The model writes an answer from retrieved passages | No |
| Local installation without a key | Hybrid search returns excerpts and page links | No |
| Local installation with a model | One retrieval pass or a multi-step research agent | Yes, in agent mode |

The [hosted backend](deploy/vercel/index.py) searches a fixed collection. If a search for *autoencoders* returns no matches, connecting a model alone won't add papers. Use the full agent for discovery, or add papers to the [manifest](corpus/papers.yaml) and rebuild the local index.

## Results

**How often did search find the evidence?** In a [retrieval study](docs/RETRIEVAL.md), each of 36 facts was queried twice, once with keywords and once in plain language. A hit means the top eight passages included the fact.

| Local retrieval method | Hits out of 72 | Mean reciprocal rank | Time per query |
| --- | ---: | ---: | ---: |
| Dense embeddings | 43 | 0.33 | 32 ms |
| BM25 | 46 | 0.42 | 5 ms |
| **Hybrid, selected** | **54** | **0.42** | **29 ms** |
| Hybrid with reranking | 53 | 0.50 | ~800 ms |

Hybrid search recorded eight more hits than BM25 across the 72 queries. Reranking improved mean reciprocal rank, but took about 800 ms per query and missed one more query. These timings come from a four-core CPU and measure retrieval alone.

**When did the agent help?** In the [recorded Gemini evaluation](evals/results/2026-12-24-gemini-3.5-flash-lite/), plain RAG and the agent both returned answers to all ten single-fact questions. Plain RAG took a median of 2.2 seconds, compared with 7.6 seconds for the agent. The clearest difference came when the question required a paper outside the index.

| Questions requiring a new paper | Answers returned | Median time | Median tokens | Median list cost |
| --- | ---: | ---: | ---: | ---: |
| Plain RAG | 0/10 | 2.0 s | 4,062 | $0.0022 |
| Agent | 8/10 | 52.6 s | 37,713 | $0.0118 |

**Answer coverage and accuracy are different measures.** The run contains 90 responses across 30 questions and three systems, including a closed-book baseline. Blind quality scores are still missing. See the [full breakdown](docs/GUIDE.md#results-so-far) and [scoring procedure](docs/GUIDE.md#evaluation).

## Quick start

Install [uv](https://docs.astral.sh/uv/) and use Python 3.12 or 3.13. Allow about 5 GB of disk space. The built web app ships with the Python package.

```bash
git clone https://github.com/BSujanK/CiteFold.git
cd CiteFold
uv sync --locked
```

For a first run without an API key, add these settings to a local `.env` file in the repository root.

```dotenv
RPA_PLAIN_PDF=true
RPA_LOCAL_ONLY=true
```

```bash
uv run rpa ingest
uv run rpa serve --host 127.0.0.1 --port 8000
```

Open [localhost:8000](http://127.0.0.1:8000). The first ingestion downloads the papers and embedding model. On later starts, run only the serve command. Check [readiness](http://127.0.0.1:8000/readyz) if the library appears empty.

**To enable model-backed answers**, change `RPA_LOCAL_ONLY` to `false`, set `RPA_DEFAULT_LOCAL=true`, and restart the server. Choose Gemini or Groq in the browser. Review [provider access and data handling](docs/GUIDE.md#privacy-and-deployment) before entering a key.

## How it works

```mermaid
flowchart TD
    Q[Question on the local server] --> L{Model connected?}
    L -->|No| S[Search the local index]
    S --> P[Passages and PDF pages]
    L -->|Yes| R{Search mode}
    R -->|Quick| B[Retrieve once]
    R -->|Full| A[Research agent]
    R -->|Auto| T[Router]
    T --> B
    T --> A
    B -->|Insufficient evidence in Auto| A
    A --> D[Search index, read sections or query arXiv]
    D -->|Refine within budget| A
    D --> V[Generate answer and check quotes]
    B -->|Evidence found| V
    V --> P
```

| Component | Implementation |
| --- | --- |
| PDF ingestion | [Docling](src/rpa/ingest.py) for document structure or [PDFium](src/rpa/plain_pdf.py) for embedded text |
| Retrieval | [Qdrant index](src/rpa/index.py) combining BM25 and BGE embeddings |
| Research | [Router](src/rpa/router.py), [LangGraph agent](src/rpa/agent.py) and [arXiv client](src/rpa/arxiv.py) |
| Evidence | [Quote verification](src/rpa/answer.py) and [PDF highlight coordinates](src/rpa/pages.py) |
| Interface | [FastAPI](src/rpa/api.py) streams progress to the [React and TypeScript workspace](web/src/App.tsx) |

The agent can revise a weak search and read a section before answering. Its [default limits](src/rpa/config.py) are five tool calls, 240 seconds and $0.75 per question. The [operator guide](docs/GUIDE.md#how-it-answers) explains the answer statuses and how to inspect a trace.

## Limitations and privacy

- **A matching quote establishes where the words appear.** Read the surrounding text to decide whether it supports the claim. For numerical comparisons, check the [original table and row labels](docs/PARSING_QA.md).
- The external search depends on arXiv availability. An unsuccessful search leaves the question open.
- Hosted local search runs on the server. With a provider connected, the provider receives your question and selected passages. The self-hosted server can also retain traces on disk. See [retention and deployment settings](docs/GUIDE.md#running-it-as-a-service).

## Development

```bash
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
cd web
npm ci
npm test
npm run lint
npm run build
```

Run `npm run dev` from `web/` alongside the Python server for live changes. Commit both the frontend source and the regenerated [static files](src/rpa/static). For retrieval or routing changes, include a question that demonstrates the difference and the evidence you expected to find.

[Evaluation commands](docs/GUIDE.md#evaluation) · [Docker and API setup](docs/GUIDE.md#running-it-as-a-service) · [Design notes](docs/PLAN.md) · [CI workflow](.github/workflows/ci.yml)

## Data and acknowledgements

The [paper list](corpus/papers.yaml) identifies the source documents. The PDFs belong to their respective authors and are excluded from Git. Thank you to arXiv for use of its open access interoperability. See the [arXiv API terms](https://info.arxiv.org/help/api/tou.html).
