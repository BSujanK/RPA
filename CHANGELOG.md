# Changelog

Notable changes, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). There are no
tagged releases yet, so entries are grouped by date.

## Unreleased

### Added

- MIT License
- Architecture page, contributor and security guides, issue forms, and instructions for building the hosted demo
- Each paper's licence, in `corpus/README.md`
- Security headers for the hosted demo

### Fixed

- `ANTHROPIC_API_KEY` in `.env` was ignored outside Docker
- The hosted demo hid the reason when a provider refused a question
- Citations from the light PDF reader showed the page number twice
- Black corners on the page reader on high-density screens
- Licence notices for the Archivo font and Lenis were missing from the web page

## 2026-12-26

### Added

- The CiteFold name, landing page and hosted demo
- Passage search that works without an API key
- Sign-in with your own Gemini or Groq key, held in memory for the session
- A light PDF reader that needs no layout models
- Library picker, and answers saved as Markdown

## 2026-12-24

### Added

- The first version: Docling, Qdrant, a LangGraph agent with three tools, plain RAG, a router and quote checking
- Gemini support, and the web page with a map of the papers
- A recorded run of the 30 evaluation questions on Gemini 3.5 Flash-Lite
