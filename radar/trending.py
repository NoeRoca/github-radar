"""Read GitHub's own Trending page (there is no official feed, so this reads the web page)."""
import html as htmllib
import re
from typing import Callable, List, Optional

from .models import Repo
from .sources import SourceError

TRENDING_URL = "https://github.com/trending?since=weekly"
_ARTICLE = re.compile(r'<article\b[^>]*class="[^"]*Box-row[^"]*"[^>]*>(.*?)</article>', re.S)
_NAME = re.compile(r'<h2\b.*?<a\b[^>]*href="/([\w.-]+/[\w.-]+)"', re.S)
_DESC = re.compile(r'<p\b[^>]*class="[^"]*col-9[^"]*"[^>]*>(.*?)</p>', re.S)
_LANG = re.compile(r'itemprop="programmingLanguage">([^<]*)<')
_GAIN = re.compile(r"([\d,]+)\s+stars?\s+(?:today|this week|this month)")


def _text(fragment: str) -> str:
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def _number(fragment: Optional[str]) -> Optional[int]:
    digits = re.sub(r"[^\d]", "", _text(fragment or ""))
    return int(digits) if digits else None


def _count_link(block: str, name: str, kind: str) -> Optional[int]:
    m = re.search(rf'href="/{re.escape(name)}/{kind}"[^>]*>(.*?)</a>', block, re.S)
    return _number(m.group(1)) if m else None


def parse_trending(page: str) -> List[Repo]:
    repos = []
    for block in _ARTICLE.findall(page or ""):
        name_match = _NAME.search(block)
        if not name_match:
            continue
        name = name_match.group(1)
        stars = _count_link(block, name, "stargazers")
        if stars is None:
            continue
        desc = _DESC.search(block)
        lang = _LANG.search(block)
        gain = _GAIN.search(block)
        repos.append(Repo(
            name=name,
            description=(_text(desc.group(1)) or None) if desc else None,
            stars=stars, updated="", created="", url=f"https://github.com/{name}", topics=[],
            language=(lang.group(1).strip() or None) if lang else None,
            forks=_count_link(block, name, "forks") or 0,
            gained=int(gain.group(1).replace(",", "")) if gain else None,
        ))
    if not repos:
        raise SourceError("GitHub Trending page layout changed: no projects found")
    return repos


def fetch_trending(fetch_text: Callable[[str], str], limit: int = 15) -> List[Repo]:
    return parse_trending(fetch_text(TRENDING_URL))[:limit]
