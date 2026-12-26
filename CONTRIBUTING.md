# Contributing

Thank you for helping. Please follow the [code of conduct](CODE_OF_CONDUCT.md).

## Report a problem

- **A wrong or unsupported answer:** use the [wrong answer form](https://github.com/BSujanK/CiteFold/issues/new?template=wrong-answer.yml).
  The question and the paper's page are the most useful things you can give.
- **Something broken:** use the [bug form](https://github.com/BSujanK/CiteFold/issues/new?template=bug.yml).
- **A security problem:** report it [privately](SECURITY.md), not in an issue.

For a large change, open an issue first so we can agree on the direction.

## Set up

You need [uv](https://docs.astral.sh/uv/) and, for the web page, Node 22.

```bash
uv sync --locked
```

The tests need no network, API key or papers. To run the app itself, follow the [quick start](README.md#quick-start).

## Run the checks

CI runs these on every push.

```bash
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

```bash
cd web && npm ci && npm run lint && npm test && npm run build
```

`npm run build` writes to `src/rpa/static`, which is committed so that running CiteFold does not need Node. Commit it with your
change; CI fails if it is out of date. While you work, `npm run dev` runs against a server started with `uv run rpa serve`.

## What a good change looks like

- **A fix comes with a test** that fails without it.
- **A change to search, routing or prompts comes with a measurement.** Run `uv run rpa eval retrieval` before and after for search;
  it needs the Docling index but no key. Do not tune against `evals/questions.yaml`. Those 30 questions are the test.
- **Claims in the docs have evidence.** Link to the result, and say what was not measured.
- **No paper content is committed.** PDFs and parsed text stay in `data/`.
- **No keys**, in code, tests, traces or screenshots.

By contributing, you agree that your work is shared under the [MIT License](LICENSE).

[Architecture](docs/ARCHITECTURE.md) shows where each part of the code lives.
