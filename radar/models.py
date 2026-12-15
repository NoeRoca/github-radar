"""Plain data containers for GitHub projects and Hacker News posts."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Repo:
    name: str
    description: Optional[str]
    stars: int
    updated: str  # YYYY-MM-DD
    created: str  # YYYY-MM-DD
    url: str
    topics: List[str] = field(default_factory=list)
    language: Optional[str] = None
    forks: int = 0
    gained: Optional[int] = None  # stars gained this week (Trending page only)

    @classmethod
    def from_github(cls, item: dict) -> "Repo":
        return cls(
            name=item["full_name"],
            description=item.get("description"),
            stars=int(item.get("stargazers_count") or 0),
            updated=(item.get("pushed_at") or item.get("updated_at") or "")[:10],
            created=(item.get("created_at") or "")[:10],
            url=item["html_url"],
            topics=list(item.get("topics") or []),
            language=item.get("language"),
            forks=int(item.get("forks_count") or 0),
        )


@dataclass
class HNPost:
    title: str
    points: int
    url: str

    @classmethod
    def from_hit(cls, hit: dict) -> "HNPost":
        url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
        return cls(title=hit.get("title") or "", points=int(hit.get("points") or 0), url=url)
