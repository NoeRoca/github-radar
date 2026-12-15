import json
import urllib.error
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from radar import sources
from radar.sources import SourceError

FIX = Path(__file__).parent / "fixtures"
GH = json.loads((FIX / "github_search.json").read_text())
HN = json.loads((FIX / "hn_search.json").read_text())
TOPICS = {"finance": ["budget", "personal finance"], "fitness": ["workout"]}
TODAY = date(2026, 12, 1)


def params(url):
    return urllib.parse.parse_qs(urllib.parse.urlparse(url).query)


def test_build_query_with_keywords_and_filters():
    q = sources.build_query(keywords=["budget", "personal finance"], created_after=date(2026, 9, 2))
    assert '"budget"' in q and '"personal finance"' in q and " OR " in q
    assert "created:>=2026-09-02" in q
    assert "archived:false" in q and "fork:false" in q


def test_build_query_stars_and_pushed():
    q = sources.build_query(stars="20..200", pushed_after=date(2026, 11, 24))
    assert "stars:20..200" in q and "pushed:>=2026-11-24" in q


def test_fetch_github_skips_forks_and_archived_and_returns_repos():
    urls = []

    def fake(url):
        urls.append(url)
        return GH

    data = sources.fetch_github(TOPICS, TODAY, fetch=fake)
    names = [r.name for r in data["rising"]]
    assert "bob/forked-thing" not in names and "carol/old-archive" not in names
    assert "alice/budgetly" in names
    assert set(data["topics"]) == {"finance", "fitness"}
    assert data["off_path"]
    for u in urls:
        assert u.startswith("https://api.github.com/search/repositories?")
        assert params(u)["sort"] == ["stars"]


def test_fetch_github_rising_uses_30_day_window_and_topics_90():
    urls = []
    sources.fetch_github(TOPICS, TODAY, fetch=lambda u: urls.append(u) or GH)
    qs = [params(u)["q"][0] for u in urls]
    assert any("created:>=2025-11-01" not in q and "created:>=2026-11-01" in q for q in qs)  # 30 days
    assert any("created:>=2026-09-02" in q and '"budget"' in q for q in qs)  # topics: 90 days
    assert any("stars:20..200" in q and "pushed:>=2026-11-24" in q for q in qs)  # off the beaten path


def test_fetch_github_failure_raises_source_error():
    def boom(url):
        raise SourceError("rate limited")

    with pytest.raises(SourceError):
        sources.fetch_github(TOPICS, TODAY, fetch=boom)


def test_fetch_github_unexpected_shape_raises_source_error():
    with pytest.raises(SourceError):
        sources.fetch_github(TOPICS, TODAY, fetch=lambda u: {"message": "API rate limit exceeded"})


def test_fetch_hn_sorts_by_points_and_caps():
    now = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
    seen = []
    posts = sources.fetch_hn(now, fetch=lambda u: seen.append(u) or HN, limit=3)
    assert [p.points for p in posts] == [400, 120, 50]
    assert posts[1].url == "https://news.ycombinator.com/item?id=3"
    p = params(seen[0])
    assert seen[0].startswith("https://hn.algolia.com/api/v1/search?")
    assert p["tags"] == ["show_hn"]
    assert p["numericFilters"] == ["created_at_i>" + str(int(now.timestamp()) - 7 * 86400)]


def test_fetch_hn_bad_shape_raises():
    with pytest.raises(SourceError):
        sources.fetch_hn(datetime.now(timezone.utc), fetch=lambda u: {"oops": 1})


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_http_fetcher_sends_token_and_parses_json():
    seen = {}

    def opener(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        seen["url"] = req.full_url
        return FakeResp(b'{"a": 1}')

    f = sources.make_fetcher(token="abc", opener=opener)
    assert f("https://api.github.com/search/repositories") == {"a": 1}
    assert seen["auth"] == "Bearer abc"


def test_http_fetcher_without_token_has_no_auth_header():
    seen = {}

    def opener(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        return FakeResp(b"{}")

    sources.make_fetcher(opener=opener)("https://x.test/")
    assert seen["auth"] is None


def test_http_fetcher_network_error_becomes_source_error():
    def opener(req, timeout):
        raise urllib.error.URLError("no network")

    with pytest.raises(SourceError):
        sources.make_fetcher(opener=opener)("https://x.test/")


def test_http_fetcher_bad_json_becomes_source_error():
    with pytest.raises(SourceError):
        sources.make_fetcher(opener=lambda r, timeout: FakeResp(b"<html>"))("https://x.test/")


def test_token_is_only_sent_to_github_never_to_other_hosts():
    seen = {}

    def opener(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        return FakeResp(b"{}")

    sources.make_fetcher(token="secret", opener=opener)("https://hn.algolia.com/api/v1/search")
    assert seen["auth"] is None


def test_fetch_github_asks_for_projects_created_in_last_7_days_for_top_of_week():
    urls = []
    data = sources.fetch_github(TOPICS, TODAY, fetch=lambda u: urls.append(u) or GH)
    qs = [params(u)["q"][0] for u in urls]
    week = [q for q in qs if "created:>=2026-11-24" in q and "pushed" not in q and "stars:" not in q
            and '"' not in q]
    assert week, qs
    assert data["week"] and all(r.name != "bob/forked-thing" for r in data["week"])
