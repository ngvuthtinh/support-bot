# support-bot

A support assistant that answers from a public Zendesk help center. It scrapes the articles to Markdown,
loads them into a Gemini File Search store through the API, and syncs only what changed once a day.

## Setup and local run

Needs [uv](https://docs.astral.sh/uv/) or Docker, and a [Gemini API key](https://aistudio.google.com/apikey).
Copy `.env.sample` to `.env` and set `API_KEY`.

```bash
uv run --env-file .env python main.py     # scrape and upload the delta
uv run --env-file .env python ask.py "How do I add a YouTube video?"
uv run pytest                             # offline tests

docker build -t support-bot .
docker run -e API_KEY=... support-bot main.py   # runs once, exits 0
```

## Daily job

GitHub Actions runs the Docker image every day at 02:17 (GMT+7):
**[job logs](https://github.com/ngvuthtinh/support-bot/actions/workflows/daily-sync.yml)**. Each run shows
`added / updated / skipped / removed / failed` in its summary and in the `last-run-log` artifact
(GitHub sign-in required).

First full load: `added=399 failed=0`, 399 files, about 961 chunks. A run with no changes: `skipped=399`.

## How it works

- **Scrape:** Zendesk "List Articles" API with cursor pagination. All articles are synced, not just 30.
- **Clean:** headings, code blocks, tables and links are kept; videos become links; the closing advert is removed.
- **Chunking:** File Search whitespace chunking, 512 tokens with 100 overlap. The `Article URL:` line is
  repeated under each H2 and about every 2000 characters, so later chunks can still be cited. The API
  does not report chunk counts, so the log estimates them from word counts.
- **Delta:** a SHA-256 of each article's Markdown is stored as metadata on its document, so the job keeps no
  local state. A new copy is uploaded before the old one is deleted; articles gone from the source are removed.

## Assistant

The system prompt is used verbatim ([ask.py](ask.py)). The screenshots are from `ask.py` rather than AI Studio,
because I found no way to attach an API-created File Search store in the AI Studio Playground.

![The assistant answering "How do I add a YouTube video?" with a cited article URL](docs/assistant-answer.png)

A question the docs cannot answer directly:

![The assistant declining to report live weather and citing the weather app article](docs/out-of-scope-answer.png)

## Trade-offs

- **Gemini free tier.** `gemini-3.6-flash` follows the citation format but is sometimes overloaded (503);
  `ask.py` then falls back to `gemini-3.5-flash-lite`, which often omits the `Article URL:` label.
- **GitHub Actions instead of DigitalOcean**, which needs a payment card.
- **Full re-scrape each day.** Zendesk's incremental endpoint requires authentication here (HTTP 401).
- In-page `#` links are kept as written, but their targets do not exist in Markdown.
