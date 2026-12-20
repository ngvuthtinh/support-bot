"""Turn a Zendesk help-center article into clean Markdown."""

import re
from urllib.parse import unquote

from bs4 import BeautifulSoup
from markdownify import markdownify

MAX_SLUG_LENGTH = 80
# Roughly 500 tokens: less than one vector store chunk.
MAX_CHARS_WITHOUT_URL = 2000

# The advert that closes many articles. Matched sentence by sentence so real content stays.
ADVERT = re.compile(
    r"(?:OptiSigns is (?:the|a) leader in \[?digital signage software(?:\]\([^)]*\))?\.\s*)?"
    r"(?:If you have (?:any )?(?:additional |more )?questions[^\n.]*?feedback about OptiSigns"
    r"[^\n]*?support@optisigns\.com(?:\]\(mailto:[^)]*\))?\.?)"
    r"|OptiSigns is (?:the|a) leader in \[?digital signage software(?:\]\([^)]*\))?\."
)
# A sign-off heading with nothing left under it.
EMPTY_SIGN_OFF = re.compile(r"\n#{2,6} That.s [Aa]ll!?\s*$")


def slug_for(article: dict) -> str:
    """Readable file name from the article URL; the id keeps it unique."""
    last_part = unquote(article["html_url"].rstrip("/").rsplit("/", 1)[-1])
    title = last_part.removeprefix(f"{article['id']}-").lower()
    title = re.sub(r"[^a-z0-9]+", "-", title).strip("-")[:MAX_SLUG_LENGTH].strip("-")
    return f"{title}-{article['id']}" if title else str(article["id"])


def to_markdown(article: dict) -> str:
    """Markdown with the article URL at the top, under every H2 and inside long sections.

    The URL is repeated so that any chunk the vector store cuts can still be cited.
    """
    url_line = f"Article URL: {article['html_url']}"
    body = markdownify(
        str(_clean_html(article.get("body") or "")),
        heading_style="ATX",
        bullets="-",
        escape_underscores=False,
        escape_asterisks=False,
        table_infer_header=True,
    )
    body = EMPTY_SIGN_OFF.sub("", ADVERT.sub("", body).rstrip())
    lines = [f"# {article['title'].strip()}", "", url_line, ""]
    lines += _repeat_url(body.splitlines(), url_line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


def _repeat_url(body: list[str], url_line: str) -> list[str]:
    lines: list[str] = []
    in_code = False
    since_url = 0
    for line in body:
        line = line.rstrip()
        # Only split between top-level blocks, never inside code, lists or tables.
        starts_block = bool(line) and not line[0].isspace() and bool(lines) and not lines[-1]
        if starts_block and not in_code and since_url > MAX_CHARS_WITHOUT_URL:
            if not line.startswith("## "):
                lines += [url_line, ""]
                since_url = 0
        if line.lstrip().startswith("```"):
            in_code = not in_code
        lines.append(line)
        since_url += len(line) + 1
        if not in_code and line.startswith("## "):
            lines += ["", url_line]
            since_url = 0
    return lines


def _clean_html(html: str) -> BeautifulSoup:
    soup = BeautifulSoup(html.replace("\xa0", " ").replace("&nbsp;", " "), "html.parser")
    for tag in soup(["script", "style", "nav"]):
        tag.decompose()
    for frame in soup(["iframe", "video"]):
        source = frame.find("source")
        src = frame.get("src") or (source.get("src", "") if source else "")
        if src.startswith("//"):
            src = f"https:{src}"
        link = soup.new_tag("a", href=src)
        link.string = "Video"
        paragraph = soup.new_tag("p")
        paragraph.append(link)
        frame.replace_with(paragraph if src else "")
    for br in soup.select("pre br"):
        br.replace_with("\n")
    # Zendesk builds TIP and NOTE boxes as one-column tables.
    for table in soup("table"):
        rows = table.find_all("tr")
        cells = [row.find_all(["td", "th"], recursive=False) for row in rows]
        one_column = rows and all(len(row) == 1 for row in cells)
        if one_column and not table.find(["th", "table"]):
            quote = soup.new_tag("blockquote")
            for (cell,) in cells:
                cell.name = "div"
                quote.append(cell.extract())
            table.replace_with(quote)
    for heading in soup(re.compile(r"^h[1-6]$")):
        if heading.get_text(strip=True):
            for tag in heading(["strong", "b", "em", "i"]):
                tag.unwrap()
            # The article title is the only H1.
            if heading.name == "h1":
                heading.name = "h2"
        elif heading.find("img"):
            heading.name = "p"
        else:
            heading.decompose()
    return soup
