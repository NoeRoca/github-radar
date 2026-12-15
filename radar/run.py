"""Entry point: fetch data, pick projects, write the site into site/."""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from .render import write_site
from .select import build_selection, shown_repos
from .summarize import make_post, summarize
from .sources import SourceError, fetch_github, fetch_hn, make_fetcher, make_text_fetcher
from .trending import fetch_trending

ROOT = Path(__file__).resolve().parent.parent


class BothSourcesFailed(Exception):
    pass


def load_topics(path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
            isinstance(v, list) and all(isinstance(k, str) for k in v) for v in data.values()):
        raise ValueError("topics.json must map each topic name to a list of keywords")
    return data


def build(out_dir, topics: dict, now: datetime, fetch, summarize_fn=None, fetch_text=None) -> list:
    """Fetch everything first; write files only if at least one source worked."""
    today = now.date()
    warnings, github, hn = [], None, None
    try:
        github = fetch_github(topics, today, fetch)
    except SourceError as exc:
        warnings.append(f"GitHub data could not be loaded this week ({exc}). Projects are missing.")
    try:
        hn = fetch_hn(now, fetch)
    except SourceError as exc:
        warnings.append(f"Hacker News data could not be loaded this week ({exc}). Show HN posts are missing.")
    if github is None and hn is None:
        raise BothSourcesFailed("; ".join(warnings))
    trending = None
    if fetch_text:
        try:
            trending = fetch_trending(fetch_text)
        except SourceError as exc:
            warnings.append(f"GitHub Trending could not be loaded this week ({exc}). The Trending tab is empty.")
    selection = build_selection(github, hn, today, trending)
    if summarize_fn:
        repos = shown_repos(selection)
        try:
            summaries = summarize_fn(repos)
        except Exception:
            summaries = {}
        if repos and not summaries:
            warnings.append("AI summaries were not available this week, so simple labels are shown instead.")
        selection["summaries"] = summaries
    write_site(out_dir, selection, list(topics), today, warnings)
    return warnings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build the GitHub Discovery Radar site.")
    parser.add_argument("--out", default=str(ROOT / "site"))
    parser.add_argument("--topics", default=str(ROOT / "config" / "topics.json"))
    args = parser.parse_args(argv)
    try:
        topics = load_topics(args.topics)
        fetch = make_fetcher(os.environ.get("GITHUB_TOKEN"))
        gemini_key = os.environ.get("GEMINI_API_KEY")
        summarize_fn = (lambda repos: summarize(repos, make_post(gemini_key))) if gemini_key else None
        warnings = build(args.out, topics, datetime.now(timezone.utc), fetch, summarize_fn, make_text_fetcher())
    except BothSourcesFailed as exc:
        print(f"ERROR: both data sources failed, nothing was changed. {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    print(f"Site written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
