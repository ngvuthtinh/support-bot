"""Download every help-center article and save it as Markdown."""

import logging
from collections.abc import Callable, Iterable
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from supportbot.convert import slug_for, to_markdown

# Zendesk "List Articles" with cursor pagination; anonymous requests must name the locale.
# https://developer.zendesk.com/api-reference/help_center/help-center-api/articles/#list-articles
ARTICLES_URL = (
    "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?page[size]=100"
)

log = logging.getLogger(__name__)


def http_get_json() -> Callable[[str], dict]:
    """A GET that retries rate limits and server errors, and fails loudly otherwise."""
    session = requests.Session()
    retry = Retry(total=5, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))

    def get_json(url: str) -> dict:
        response = session.get(url, timeout=30)
        response.raise_for_status()
        return response.json()

    return get_json


def fetch_articles(get_json: Callable[[str], dict], url: str = ARTICLES_URL) -> list[dict]:
    articles = []
    while url:
        page = get_json(url)
        articles += [a for a in page["articles"] if not a.get("draft")]
        url = page["links"]["next"] if page["meta"]["has_more"] else None
    # An empty listing would later look like "every article was deleted".
    if not articles:
        raise RuntimeError("Help center returned no articles")
    return articles


def save(articles: Iterable[dict], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for article in articles:
        path = directory / f"{slug_for(article)}.md"
        path.write_text(to_markdown(article), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    found = fetch_articles(http_get_json())
    save(found, Path("articles"))
    log.info("saved %d articles to articles/", len(found))
