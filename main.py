"""Daily job: scrape the help center and upload what changed. Exits non-zero on failure."""

import logging
import sys

from supportbot.gemini_store import GeminiStore, make_client
from supportbot.scrape import fetch_articles, http_get_json
from supportbot.sync import sync

log = logging.getLogger("job")


def main() -> int:
    # Libraries log every request, which would bury the counts, so only ours are at INFO.
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(message)s")
    for ours in ("job", "supportbot"):
        logging.getLogger(ours).setLevel(logging.INFO)

    store = GeminiStore(make_client())
    articles = fetch_articles(http_get_json())
    log.info("scraped %d articles", len(articles))

    result = sync(store, articles)
    log.info(
        "added=%d updated=%d skipped=%d removed=%d failed=%d",
        result.added, result.updated, result.skipped, result.removed, result.failed,
    )
    stats = store.stats()
    log.info(
        "embedded this run: files=%d chunks~%d (estimated)",
        result.added + result.updated, result.chunks,
    )
    log.info(
        "store %s: active_files=%s size_bytes=%s",
        store.name, stats.active_documents_count, stats.size_bytes,
    )
    return 1 if result.failed else 0


if __name__ == "__main__":
    sys.exit(main())
