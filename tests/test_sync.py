from supportbot.convert import to_markdown
from supportbot.sync import Document, content_hash, estimate_chunks, sync


def article(id, body="<p>x</p>"):
    url = f"https://support.optisigns.com/hc/en-us/articles/{id}-T"
    return {"id": id, "title": "T", "html_url": url, "body": body}


class FakeStore:
    """In-memory stand-in for the vector store."""

    def __init__(self, fail_on=()):
        self.documents: dict[str, Document] = {}
        self.events: list[tuple[str, str]] = []
        self.fail_on = set(fail_on)
        self.counter = 0

    def list_documents(self):
        return list(self.documents.values())

    def upload(self, article_id, digest, filename, text):
        if article_id in self.fail_on:
            raise RuntimeError("boom")
        self.counter += 1
        name = f"doc-{self.counter}"
        self.documents[name] = Document(name, article_id, digest, active=True)
        self.events.append(("upload", article_id))

    def delete(self, name):
        self.events.append(("delete", self.documents.pop(name).article_id))


def seeded(*articles):
    store = FakeStore()
    sync(store, list(articles))
    store.events.clear()
    return store


def test_first_run_adds_everything():
    result = sync(FakeStore(), [article(1), article(2)])
    assert (result.added, result.updated, result.skipped, result.removed) == (2, 0, 0, 0)
    assert result.chunks == 2


def test_second_run_without_changes_uploads_nothing():
    store = seeded(article(1), article(2))
    result = sync(store, [article(1), article(2)])
    assert (result.added, result.updated, result.skipped, result.chunks) == (0, 0, 2, 0)
    assert store.events == []


def test_changed_article_is_uploaded_before_old_copy_is_removed():
    store = seeded(article(1), article(2))
    result = sync(store, [article(1, "<p>new</p>"), article(2)])
    assert (result.added, result.updated, result.skipped) == (0, 1, 1)
    assert store.events == [("upload", "1"), ("delete", "1")]
    assert len(store.documents) == 2


def test_article_gone_from_source_is_removed():
    store = seeded(article(1), article(2))
    result = sync(store, [article(1)])
    assert result.removed == 1
    assert store.events == [("delete", "2")]


def test_document_that_failed_indexing_is_uploaded_again():
    store = seeded(article(1))
    (name, old), = store.documents.items()
    store.documents[name] = Document(name, old.article_id, old.content_hash, active=False)
    result = sync(store, [article(1)])
    assert result.updated == 1
    assert [d.active for d in store.documents.values()] == [True]


def test_leftover_duplicate_is_deleted_without_reupload():
    store = seeded(article(1))
    digest = content_hash(to_markdown(article(1)))
    store.documents["extra"] = Document("extra", "1", digest, active=True)
    result = sync(store, [article(1)])
    assert (result.skipped, result.updated) == (1, 0)
    assert store.events == [("delete", "1")]


def test_one_failed_upload_is_counted_and_keeps_the_old_copy():
    store = seeded(article(1))
    store.fail_on = {"1"}
    result = sync(store, [article(1, "<p>new</p>"), article(2)])
    assert (result.failed, result.added, result.updated) == (1, 1, 0)
    assert sorted(d.article_id for d in store.documents.values()) == ["1", "2"]


def test_estimates_chunks_from_words_and_overlap():
    assert estimate_chunks("w " * 512, size=512, overlap=100) == 1
    assert estimate_chunks("w " * 513, size=512, overlap=100) == 2
    assert estimate_chunks("w " * 1336, size=512, overlap=100) == 3
    assert estimate_chunks("w " * 1337, size=512, overlap=100) == 4
