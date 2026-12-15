"""Turns the setup guide shipped with the agent into HTML, so the website and the download say the same thing.

Handles only what that file uses: headings, paragraphs, lists, fenced code, `code` and **bold**."""
import html
import re
from functools import cache
from pathlib import Path

GUIDE = Path(__file__).resolve().parent.parent / "agentkit/README.md"
ITEM = re.compile(r"(-|\d+\.) (.*)")


def inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)


def to_html(markdown: str) -> str:
    out = []
    # odd-numbered pieces are inside ``` fences
    for number, piece in enumerate(re.split(r"^```\w*\n", markdown, flags=re.M)):
        if number % 2:
            out.append(f"<pre><code>{html.escape(piece.rstrip(), quote=False)}</code></pre>")
            continue
        for block in filter(None, (b.strip() for b in piece.split("\n\n"))):
            lines = block.split("\n")
            if block.startswith("## "):
                out.append(f"<h2>{inline(block[3:])}</h2>")
            elif block.startswith("# "):
                continue  # the page has its own title
            elif first := ITEM.match(lines[0]):
                tag = "ul" if first[1] == "-" else "ol"
                start = "" if tag == "ul" else f" start={int(first[1][:-1])}"
                items = "".join(f"<li>{inline(ITEM.match(line)[2])}</li>" for line in lines)
                out.append(f"<{tag}{start}>{items}</{tag}>")
            else:
                out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "".join(out)


@cache
def guide() -> str:
    return to_html(GUIDE.read_text(encoding="utf-8"))
