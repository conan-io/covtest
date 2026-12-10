"""MkDocs hook: generate llms-full.txt during build."""
import re
from pathlib import Path


_FRONT_MATTER = re.compile(r'\A---\n.*?\n---\n', re.DOTALL)
_TAB = re.compile(r'^=== "(.*?)"\n((?:\n|    .*\n)+)', re.MULTILINE)
_PAGE_LINK = re.compile(r'\]\((?!https?://)([^)#]+)\.md(#[^)]*)?\)')


def _clean(text: str, site_url: str) -> str:
    text = _FRONT_MATTER.sub("", text)
    # Content tabs: keep the label as text and dedent the tab body
    text = _TAB.sub(lambda m: m.group(1) + ":\n" + re.sub(r"^    ", "", m.group(2), flags=re.MULTILINE), text)
    # Relative page links lead nowhere from llms-full.txt, point them to the site
    text = _PAGE_LINK.sub(lambda m: f"]({site_url}{m.group(1)}/{m.group(2) or ''})", text)
    # Collapse runs of 3+ blank lines down to two
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _pages_from_nav(nav) -> list:
    """Recursively extract page paths from the MkDocs nav structure."""
    pages = []
    for entry in nav:
        for value in entry.values():
            if isinstance(value, str):
                pages.append(value)
            elif isinstance(value, list):
                pages.extend(_pages_from_nav(value))
    return pages


def on_post_build(config):
    docs_dir = Path(config["docs_dir"])
    site_dir = Path(config["site_dir"])

    parts = []
    for page in _pages_from_nav(config["nav"]):
        path = docs_dir / page
        if path.suffix != ".md" or not path.exists():
            continue
        text = _clean(path.read_text(encoding="utf-8"), config["site_url"])
        if text:  # index.md has only front matter, its content is in overrides/home.html
            parts.append(text)

    output = "\n\n---\n\n".join(parts) + "\n"
    (site_dir / "llms-full.txt").write_text(output, encoding="utf-8")
