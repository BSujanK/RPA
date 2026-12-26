# The hosted demo

[citefold.vercel.app](https://citefold.vercel.app/) runs a smaller program than the one in `src/rpa`. It fits in a serverless
function: no Docling, no Qdrant, no agent.

| | Full version | Hosted demo |
| --- | --- | --- |
| Search | Meaning and keywords | Keywords |
| With a model | Plain RAG or the agent | One search, one model call |
| New papers from arXiv | Yes | No |
| Model answers | Quotes checked word for word | Must cite a listed passage; the wording is not checked |
| Provider key | Sent once, kept in server memory | Sent with each request, never stored |

> [!WARNING]
> The build copies the papers' PDFs and shows their pages to visitors. Before you deploy, make sure that each paper's licence allows
> that. [The list is here](../../corpus/README.md): 11 of the 25 have the arXiv non-exclusive licence, which does not.

## Build it

Do the [quick start](../../README.md#quick-start) first and leave the server running on port 8000. You also need Node. Then,
from the repository root:

```bash
uv run python deploy/vercel/stage.py
```

```bash
(cd web && npm ci && VITE_HOSTED=true npx vite build --outDir ../data/citefold/public --emptyOutDir)
```

```bash
uv run python deploy/vercel/render_pages.py
```

```bash
uv run python deploy/vercel/covers.py
```

The result is in `data/citefold`, about 200 MB.

## Check it

```bash
uv run python deploy/vercel/check_reader.py
```

```bash
(cd data/citefold && uv run --project ../.. python ../../deploy/vercel/check.py)
```

The first opens every page image. The second asks a question through each provider with fake replies, so it needs no key.

## Deploy it

```bash
(cd data/citefold && npx vercel deploy --prod)
```

`BLOB_READ_WRITE_TOKEN` is optional. With it, the function reads its index from Vercel Blob if that copy matches the bundled
one. Without it, the bundled copy is used.
