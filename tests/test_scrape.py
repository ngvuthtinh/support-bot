import pytest

from supportbot.scrape import fetch_articles, save


def article(id, **extra):
    url = f"https://support.optisigns.com/hc/en-us/articles/{id}-Title"
    return {"id": id, "title": "Title", "html_url": url, "body": "<p>x</p>", "draft": False, **extra}


def page(articles, next_url=None):
    # Shape of a cursor-paginated Zendesk response.
    return {"articles": articles, "meta": {"has_more": bool(next_url)}, "links": {"next": next_url}}


def test_follows_cursor_links_and_skips_drafts():
    pages = {
        "p1": page([article(1), article(2, draft=True)], "p2"),
        "p2": page([article(3)]),
    }
    assert [a["id"] for a in fetch_articles(pages.__getitem__, "p1")] == [1, 3]


def test_refuses_empty_result():
    with pytest.raises(RuntimeError):
        fetch_articles(lambda url: page([]), "p1")


def test_save_writes_one_markdown_file_per_article(tmp_path):
    save([article(1), article(2)], tmp_path / "out")
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["title-1.md", "title-2.md"]
