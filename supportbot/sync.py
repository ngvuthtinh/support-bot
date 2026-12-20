"""Upload only the articles that are new or changed since the last run."""

import hashlib
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

from supportbot.convert import slug_for, to_markdown

# Chunking is done by the store; these are the limits it is given.
CHUNK_TOKENS = 512
CHUNK_OVERLAP = 100
WORKERS = 5

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Document:
    """What the vector store remembers about an uploaded article."""

    name: str
    article_id: str
    content_hash: str
    active: bool


class Store(Protocol):
    def list_documents(self) -> list[Document]: ...
    def upload(self, article_id: str, digest: str, filename: str, text: str) -> None: ...
    def delete(self, name: str) -> None: ...


@dataclass
class Result:
    added: int = 0
    updated: int = 0
    skipped: int = 0
    removed: int = 0
    failed: int = 0
    chunks: int = 0


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def estimate_chunks(text: str, size: int = CHUNK_TOKENS, overlap: int = CHUNK_OVERLAP) -> int:
    """The API does not report chunk counts, so mirror its whitespace chunking."""
    words = len(text.split())
    if words <= size:
        return 1
    step = size - overlap
    return 1 + -(-(words - size) // step)


def sync(store: Store, articles: list[dict]) -> Result:
    """Make the store match the articles. The store itself is the only state."""
    existing: dict[str, list[Document]] = defaultdict(list)
    for document in store.list_documents():
        existing[document.article_id].append(document)

    result = Result()
    uploads = []  # (article, text, digest, outdated documents)
    stale: list[Document] = []
    for article in articles:
        text = to_markdown(article)
        digest = content_hash(text)
        documents = existing.pop(str(article["id"]), [])
        current = next((d for d in documents if d.active and d.content_hash == digest), None)
        if current:
            result.skipped += 1
            stale += [d for d in documents if d != current]
        else:
            uploads.append((article, text, digest, documents))

    def upload(item) -> None:
        article, text, digest, outdated = item
        store.upload(str(article["id"]), digest, f"{slug_for(article)}.md", text)
        # Only after the new copy is in, so the article never disappears.
        for document in outdated:
            store.delete(document.name)

    with ThreadPoolExecutor(WORKERS) as pool:
        futures = [(item, pool.submit(upload, item)) for item in uploads]
        for done, ((article, text, _, outdated), future) in enumerate(futures, 1):
            if error := future.exception():
                result.failed += 1
                log.error("failed %s: %s", article["html_url"], error)
            else:
                result.chunks += estimate_chunks(text)
                if outdated:
                    result.updated += 1
                else:
                    result.added += 1
            if done % 25 == 0:
                log.info("uploaded %d/%d", done, len(uploads))

    removed_ids = list(existing)
    result.removed = len(removed_ids)
    for document in stale + [d for documents in existing.values() for d in documents]:
        store.delete(document.name)
    return result
