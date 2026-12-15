"""Pick and rank what goes on each page."""
from datetime import date, timedelta

from .classify import is_ai
from .flags import flags

TOPIC_CAP = 10
DISCOVER_CAP = 15
AI_CAP = 15
TOP_WEEK_CAP = 15
OFF_PATH_CAP = 6


def _top(repos, cap):
    seen, unique = set(), []
    for r in sorted(repos, key=lambda r: r.stars, reverse=True):
        if r.name not in seen:
            seen.add(r.name)
            unique.append(r)
    return unique[:cap]


def select_topics(topic_repos):
    return {name: _top(repos, TOPIC_CAP) for name, repos in topic_repos.items()}


def select_discover(rising):
    return _top([r for r in rising if not is_ai(r)], DISCOVER_CAP)


def select_ai(rising):
    return _top([r for r in rising if is_ai(r)], AI_CAP)


def select_off_path(repos, today: date):
    pushed_after = (today - timedelta(days=7)).isoformat()
    created_after = (today - timedelta(days=90)).isoformat()
    keep = [r for r in repos
            if 20 <= r.stars <= 200 and r.updated >= pushed_after and r.created >= created_after
            and not is_ai(r)]
    return _top(keep, OFF_PATH_CAP)


def select_top_week(repos, today: date):
    """Newest big hits: created in the last 7 days, AI included, ranked by stars."""
    since = (today - timedelta(days=7)).isoformat()
    return _top([r for r in repos if r.created >= since], TOP_WEEK_CAP)


def shown_repos(selection) -> list:
    groups = (selection["top_week"], selection.get("trending", []), selection["discover"], selection["ai"], selection["off_path"],
              *selection["topics"].values())
    return [r for group in groups for r in group]


def build_selection(github, hn, today: date, trending=None) -> dict:
    github = github or {"rising": [], "off_path": [], "topics": {}}
    selection = {
        "topics": select_topics(github["topics"]),
        "discover": select_discover(github["rising"]),
        "off_path": select_off_path(github["off_path"], today),
        "ai": select_ai(github["rising"]),
        "top_week": select_top_week(github.get("week", []), today),
        "trending": list(trending or []),
        "hn": list(hn or []),
    }
    selection["flags"] = {r.name: f for r in shown_repos(selection) if (f := flags(r, today))}
    return selection
