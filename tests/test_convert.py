import pytest

from supportbot.convert import slug_for, to_markdown

URL = "https://support.optisigns.com/hc/en-us/articles/123-How-to-Use-It"


def article(body, **extra):
    return {"id": 123, "title": "How to Use It", "html_url": URL, "body": body, **extra}


def test_starts_with_title_and_article_url():
    assert to_markdown(article("<p>Hi</p>")) == f"# How to Use It\n\nArticle URL: {URL}\n\nHi\n"


def test_repeats_article_url_under_each_h2_only():
    md = to_markdown(article("<h2>One</h2><p>a</p><h3>Sub</h3><h2>Two</h2>"))
    assert f"## One\n\nArticle URL: {URL}\n\na" in md
    assert f"## Two\n\nArticle URL: {URL}" in md
    assert md.count("Article URL:") == 3


def test_body_h1_becomes_h2_so_title_stays_the_only_h1():
    md = to_markdown(article("<h1>Section</h1>"))
    assert f"## Section\n\nArticle URL: {URL}" in md


def test_keeps_code_block_lines_split_by_br():
    md = to_markdown(article("<pre>a = 1<br>b = 2\n# not a heading</pre>"))
    assert "```\na = 1\nb = 2\n# not a heading\n```" in md


def test_does_not_add_url_inside_code_block():
    md = to_markdown(article("<pre>## comment</pre>"))
    assert md.count("Article URL:") == 1


def test_keeps_links_as_written():
    md = to_markdown(article('<p><a href="#h_1">jump</a> <a href="/hc/x">rel</a></p>'))
    assert "[jump](#h_1) [rel](/hc/x)" in md


def test_keeps_table_cells():
    md = to_markdown(article("<table><tr><th>Plan</th></tr><tr><td>Pro</td></tr></table>"))
    assert "| Plan |\n| --- |\n| Pro |" in md


def test_turns_iframe_into_video_link():
    md = to_markdown(article('<iframe src="//www.youtube.com/embed/abc"></iframe>'))
    assert "[Video](https://www.youtube.com/embed/abc)" in md


def test_drops_scripts_styles_and_non_breaking_spaces():
    md = to_markdown(article("<style>p{}</style><script>x()</script><p>a\xa0b</p>"))
    assert md.endswith("\n\na b\n")


def test_drops_empty_headings():
    md = to_markdown(article("<h2>&nbsp;</h2><p>a</p>"))
    assert "##" not in md


def test_slug_is_readable_and_unique_per_article():
    assert slug_for(article("")) == "how-to-use-it-123"


def test_slug_is_safe_and_short_for_odd_urls():
    slug = slug_for(article("", html_url="https://x/articles/123-%C3%A9t%C3%A9-" + "a" * 300))
    assert len(slug) <= 90 and slug.endswith("-123")
    assert set(slug) <= set("abcdefghijklmnopqrstuvwxyz0123456789-")


def test_turns_video_into_video_link():
    md = to_markdown(article('<p><video src="https://x/v.mp4" title="t"></video></p>'))
    assert "[Video](https://x/v.mp4)" in md


def test_turns_single_column_callout_table_into_quote():
    body = "<table><tr><td><strong>TIP</strong></td></tr><tr><td><p>Do it</p></td></tr></table>"
    md = to_markdown(article(body))
    assert "> **TIP**" in md and "> Do it" in md and "|" not in md


def test_headings_are_plain_text():
    assert "\n## Setup\n" in to_markdown(article("<h2><strong>Setup</strong></h2>"))


def test_keeps_image_that_was_marked_up_as_heading():
    md = to_markdown(article('<h2><img src="https://x/a.png" alt="shot"></h2>'))
    assert "![shot](https://x/a.png)" in md and "##" not in md


def test_repeats_article_url_inside_long_sections():
    md = to_markdown(article("".join(f"<p>{'word ' * 100}</p>" for _ in range(20))))
    assert max(len(part) for part in md.split("Article URL:")) < 3000


def test_does_not_split_code_block_to_add_url():
    md = to_markdown(article("<pre>" + "x = 1\n\ny = 2\n\n" * 400 + "</pre>"))
    assert md.count("Article URL:") == 1


FOOTER = (
    '<p>OptiSigns is the leader in <a href="https://www.optisigns.com/">digital signage software</a>.'
    " If you have any additional questions, concerns or any feedback about OptiSigns, feel free to"
    ' reach out to our support team at <a href="mailto:support@optisigns.com">support@optisigns.com</a>.</p>'
)


def test_drops_closing_advert_and_its_heading():
    md = to_markdown(article(f"<p>Real</p><h3>That’s all!</h3>{FOOTER}"))
    assert md.endswith("\n\nReal\n")


def test_keeps_real_content_around_closing_advert():
    md = to_markdown(article(f"<h2>That's all!</h2><p>Assign the wall to a screen.</p>{FOOTER}"))
    assert "## That's all!" in md and "Assign the wall" in md
    assert "leader in" not in md and "feedback about OptiSigns" not in md


def test_keeps_support_instructions_that_are_not_the_advert():
    md = to_markdown(article("<p>Email support@optisigns.com to delete your account.</p>"))
    assert "Email support@optisigns.com to delete your account." in md


@pytest.mark.parametrize(
    "sentence",
    [
        "If you have any additional questions or any feedback about OptiSigns, feel free to reach out to our support team at support@optisigns.com",
        "If you have more questions or feedback about OptiSigns, contact our support team at support@optisigns.com.",
        "If you have any additional questions or feedback about OptiSigns, please feel free to contact our support team at support@optisigns.com.",
    ],
)
def test_drops_advert_wording_variants(sentence):
    assert to_markdown(article(f"<p>Real</p><p>{sentence}</p>")).endswith("\n\nReal\n")
