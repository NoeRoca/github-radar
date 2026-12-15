import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from radar import run
from radar.sources import SourceError

FIX = Path(__file__).parent / "fixtures"
GH = json.loads((FIX / "github_search.json").read_text())
HN = json.loads((FIX / "hn_search.json").read_text())
NOW = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
TOPICS = {"finance": ["budget"], "fitness": ["workout"]}


def fetch_ok(url):
    return HN if "algolia" in url else GH


def fetch_hn_down(url):
    if "algolia" in url:
        raise SourceError("HN down")
    return GH


def fetch_gh_down(url):
    if "algolia" not in url:
        raise SourceError("GitHub down")
    return HN


def fetch_all_down(url):
    raise SourceError("down")


def test_load_topics_reads_real_config():
    t = run.load_topics(Path(__file__).parent.parent / "config" / "topics.json")
    assert {"productivity", "finance", "fitness", "automation"} <= set(t)
    assert all(isinstance(v, list) and v for v in t.values())


def test_load_topics_rejects_bad_file(tmp_path):
    p = tmp_path / "t.json"
    p.write_text('{"x": "not a list"}')
    with pytest.raises(ValueError):
        run.load_topics(p)


def test_build_with_both_sources_ok(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_ok)
    html = (tmp_path / "site" / "index.html").read_text()
    assert "alice/budgetly" in html and 'role="alert"' not in html
    assert (tmp_path / "site" / "archive" / "2026-12-01" / "ai.html").exists()


def test_build_when_hacker_news_fails_still_builds_with_banner(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_hn_down)
    html = (tmp_path / "site" / "discover.html").read_text()
    assert 'role="alert"' in html and "Hacker News" in html
    assert "alice/budgetly" in html


def test_build_when_github_fails_still_builds_with_banner(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_gh_down)
    html = (tmp_path / "site" / "index.html").read_text()
    assert 'role="alert"' in html and "GitHub" in html
    assert "Nothing new this week" in html
    assert "Show HN: Big thing" in (tmp_path / "site" / "discover.html").read_text()


def test_build_when_both_fail_raises_and_touches_nothing(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("previous version")
    with pytest.raises(run.BothSourcesFailed):
        run.build(site, TOPICS, NOW, fetch_all_down)
    assert [p.name for p in site.iterdir()] == ["index.html"]
    assert (site / "index.html").read_text() == "previous version"


def test_main_returns_error_code_when_both_fail(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(run, "make_fetcher", lambda token=None: fetch_all_down)
    code = run.main(["--out", str(tmp_path / "site")])
    assert code == 1
    assert not (tmp_path / "site").exists()
    assert "both" in capsys.readouterr().err.lower()


def test_main_success_returns_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "make_fetcher", lambda token=None: fetch_ok)
    assert run.main(["--out", str(tmp_path / "site")]) == 0
    assert (tmp_path / "site" / "index.html").exists()


def test_build_adds_ai_summaries_to_pages(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_ok,
              summarize_fn=lambda repos: {r.name: "Plain words for " + r.name for r in repos})
    html = (tmp_path / "site" / "discover.html").read_text()
    assert "Plain words for alice/budgetly" in html and 'role="alert"' not in html


def test_build_warns_but_still_builds_when_summaries_unavailable(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_ok, summarize_fn=lambda repos: {})
    html = (tmp_path / "site" / "discover.html").read_text()
    assert 'role="alert"' in html and "AI summaries" in html and "What it is:" in html


def test_build_survives_summary_function_crashing(tmp_path):
    def boom(repos):
        raise RuntimeError("surprise")

    run.build(tmp_path / "site", TOPICS, NOW, fetch_ok, summarize_fn=boom)
    assert "AI summaries" in (tmp_path / "site" / "index.html").read_text()


def test_build_without_summarizer_shows_no_warning(tmp_path):
    run.build(tmp_path / "site", TOPICS, NOW, fetch_ok)
    assert 'role="alert"' not in (tmp_path / "site" / "index.html").read_text()


def test_main_uses_gemini_key_only_when_present(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "make_fetcher", lambda token=None: fetch_ok)
    made = []
    monkeypatch.setattr(run, "make_post", lambda key: made.append(key) or (lambda m: "{}"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    run.main(["--out", str(tmp_path / "a")])
    assert made == []
    monkeypatch.setenv("GEMINI_API_KEY", "k123")
    run.main(["--out", str(tmp_path / "b")])
    assert made == ["k123"]


def test_build_writes_top_of_the_week_page_with_summaries(tmp_path):
    fresh = {**GH, "items": [{**it, "created_at": "2026-11-28T08:00:00Z"} for it in GH["items"]]}

    def fetch(url):
        return HN if "algolia" in url else fresh

    run.build(tmp_path / "site", TOPICS, NOW, fetch,
              summarize_fn=lambda repos: {r.name: "Plain words for " + r.name for r in repos})
    html = (tmp_path / "site" / "topweek.html").read_text()
    assert "alice/budgetly" in html and "dave/llm-box" in html
    assert "Plain words for dave/llm-box" in html
