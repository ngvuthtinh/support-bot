# CLAUDE.md

Take-home test for a Fullstack Developer Intern position: a mini clone of "OptiBot", a support bot
that answers from the public help center at support.optisigns.com.

## Constraints

- Deadline: **2026-12-20 23:45 (GMT+7)**. Scoped to ~8 focused hours; do not exceed it.
  If something is cut, say so in the README.
- Submission: GitHub repo link **and a video demonstrating every requirement**, sent as a reply to the invitation email.
- Never put "optisigns" in the repo name, description or topics.
- No hard-coded keys. Secrets come from env vars; keep `.env.sample` current; never commit `.env`.
- Do not commit the test PDF or the recruiting email.
- Small, clear commits, one logical change each.

## Requirements

1. **Scrape to Markdown**
   - At least 30 articles from support.optisigns.com (Zendesk Help Center API).
   - Clean Markdown, saved as `<slug>.md`. Keep relative links, code blocks and headings. Remove nav/ads.
2. **Vector store via API** (mandatory; no UI drag-and-drop)
   - A Python script uploads the Markdown files and attaches them to the vector store.
   - Explain the chunking strategy in the README.
   - Log how many files and chunks were embedded.
   - Assistant system prompt, verbatim:
     ```
     You are OptiBot, the customer-support bot for OptiSigns.com.
     • Tone: helpful, factual, concise.
     • Only answer using the uploaded docs.
     • Max 5 bullet points; else link to the doc.
     • Cite up to 3 "Article URL:" lines per reply.
     ```
   - Sanity check in the Playground: "How do I add a YouTube video?" must give a correct answer with
     citations. Screenshot it.
3. **Daily job**
   - `main.py` wraps scrape and upload. A `Dockerfile` packages it.
   - `docker run -e API_KEY=... <image>` runs once and exits 0.
   - Scheduled once per day on a cloud platform (DigitalOcean or similar).
   - Each run re-scrapes, detects new and updated articles, uploads only the delta.
   - Log `added`, `updated`, `skipped`. Provide a link to job logs or the last-run artefact.

**README (1 page max):** setup, how to run locally, link to daily job logs, screenshot of the assistant
answering a sample question, chunking strategy.

**Grading (pass = 70):** scrape and cleaning quality 25, API upload works 20, daily job and logs 15,
code clarity and README 10, bonus tests +5.

## Decisions

- Python 3.12. Provider: Gemini API free tier, `google-genai` SDK, File Search store.
- Model comes from `GEMINI_MODEL` (default `gemini-3.6-flash`; the lite fallback often drops the `Article URL:` label).
  The key is read from `API_KEY`, falling back to `GEMINI_API_KEY`. Store name: `STORE_NAME`.
- Check current API docs and the installed SDK before writing provider code; do not rely on memory.
- Host: GitHub Actions schedule (`.github/workflows/daily-sync.yml`) running the Docker image; no payment card,
  so DigitalOcean was ruled out. The key is the repository secret `API_KEY`.
- Keep it small: a few focused modules (`main.py` and `ask.py` at the root; `scrape`, `convert`, `sync`, `gemini_store` in `supportbot/`), no frameworks, no database, no web UI.

## Facts about the source data (checked 2026-12-20)

- `GET https://support.optisigns.com/api/v2/help_center/en-us/articles.json?page[size]=100`, cursor pagination (follow `links.next` while `meta.has_more`), as the Zendesk
  "List Articles" docs recommend. The incremental endpoint needs authentication (401), so it is not used.
  399 articles, none draft, about 4.1M characters of HTML.
- **Sync all articles, not just 30.** "How to Use YouTube with OptiSigns" (id 360051014713), which answers
  the sanity-check question, is around position 357 in the listing.
- Bodies contain `<pre>`, many tables, `<iframe>` videos, in-page `#` anchors and absolute support links.
  Leave hrefs as they are; turn iframes into plain links.

## Design rules

- Every file starts with the title and an `Article URL: <html_url>` line. Repeat the URL line under each
  `##` heading and inside long sections (about every 2000 characters) so that later chunks can still be cited.
- Change detection: SHA-256 of the final Markdown. Do not rely on `updated_at` alone.
- The job container is ephemeral: keep sync state in the vector store (document custom metadata `article_id`,
  `content_hash`), not on local disk.
- Updated article: attach the new file first, then remove the old one. Articles gone from the source are
  removed and logged as `removed`.
- A second run with no source changes must upload nothing.
- Chunking: `white_space_config`, 512 tokens with 100 overlap. The API reports no chunk count, so it is
  estimated from the word count and labelled as an estimate.
- Exit non-zero on failure, so that a broken run is visible.

## Commands

Python is not installed globally on this machine; use `uv` or Docker.

## Tests

`pytest`, offline, with fixtures: HTML to Markdown (code blocks, headings, links, tables) and delta
classification (added, updated, skipped, removed).
