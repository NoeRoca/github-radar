"""Fetch data from the GitHub search API and the Hacker News API."""
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Optional

from .models import HNPost, Repo

GITHUB_URL = "https://api.github.com/search/repositories"
HN_URL = "https://hn.algolia.com/api/v1/search"


class SourceError(Exception):
    """A data source could not be read."""


def make_fetcher(token: Optional[str] = None, opener=urllib.request.urlopen, timeout: int = 30) -> Callable[[str], dict]:
    def fetch(url: str) -> dict:
        headers = {"Accept": "application/json", "User-Agent": "github-radar"}
        if token and url.startswith("https://api.github.com/"):
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with opener(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise SourceError(f"Could not read {url.split('?')[0]}: {exc}") from exc

    return fetch


def make_text_fetcher(opener=urllib.request.urlopen, timeout: int = 30) -> Callable[[str], str]:
    """Reads a web page as text. Never sends any token."""
    def fetch(url: str) -> str:
        req = urllib.request.Request(url, headers={"Accept": "text/html", "User-Agent": "github-radar"})
        try:
            with opener(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise SourceError(f"Could not read {url.split('?')[0]}: {exc}") from exc

    return fetch


def build_query(keywords: Optional[List[str]] = None, created_after: Optional[date] = None,
                pushed_after: Optional[date] = None, stars: Optional[str] = None) -> str:
    parts = []
    if keywords:
        parts.append(" OR ".join(f'"{k}"' for k in keywords) + " in:name,description,topics")
    if created_after:
        parts.append(f"created:>={created_after.isoformat()}")
    if pushed_after:
        parts.append(f"pushed:>={pushed_after.isoformat()}")
    if stars:
        parts.append(f"stars:{stars}")
    parts += ["archived:false", "fork:false"]
    return " ".join(parts)


def _search(fetch, query: str, per_page: int = 100, page: int = 1) -> List[Repo]:
    qs = urllib.parse.urlencode({"q": query, "sort": "stars", "order": "desc",
                                 "per_page": per_page, "page": page})
    data = fetch(f"{GITHUB_URL}?{qs}")
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise SourceError(f"Unexpected GitHub answer: {str(data)[:120]}")
    repos = []
    for item in data["items"]:
        if item.get("fork") or item.get("archived"):
            continue
        try:
            repos.append(Repo.from_github(item))
        except KeyError as exc:
            raise SourceError(f"GitHub item missing {exc}") from exc
    return repos


def fetch_github(topics: Dict[str, List[str]], today: date, fetch) -> dict:
    d30, d90, d7 = (today - timedelta(days=n) for n in (30, 90, 7))
    rising = _search(fetch, build_query(created_after=d30), page=1)
    rising += _search(fetch, build_query(created_after=d30), page=2)
    off_path = _search(fetch, build_query(created_after=d90, pushed_after=d7, stars="20..200"))
    per_topic = {name: _search(fetch, build_query(keywords=kws, created_after=d90), per_page=30)
                 for name, kws in topics.items()}
    week = _search(fetch, build_query(created_after=d7))
    return {"rising": rising, "off_path": off_path, "topics": per_topic, "week": week}


def fetch_hn(now: datetime, fetch, limit: int = 10) -> List[HNPost]:
    since = int(now.timestamp()) - 7 * 86400
    qs = urllib.parse.urlencode({"tags": "show_hn", "hitsPerPage": 100,
                                 "numericFilters": f"created_at_i>{since}"})
    data = fetch(f"{HN_URL}?{qs}")
    if not isinstance(data, dict) or not isinstance(data.get("hits"), list):
        raise SourceError("Unexpected Hacker News answer")
    posts = [HNPost.from_hit(h) for h in data["hits"] if h.get("title")]
    posts.sort(key=lambda p: p.points, reverse=True)
    return posts[:limit]
