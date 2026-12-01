from datetime import date

from radar import select
from radar.models import HNPost, Repo

TODAY = date(2026, 12, 1)


def repo(name, stars=100, desc="a tool", topics=(), updated="2026-11-30", created="2026-11-15"):
    return Repo(name=name, description=desc, stars=stars, updated=updated, created=created,
                url="https://github.com/" + name, topics=list(topics))


def test_discover_excludes_ai_sorts_by_stars_and_caps_at_15():
    repos = [repo(f"u/r{i}", stars=i) for i in range(1, 40)] + [repo("u/ai", 9999, "An LLM tool")]
    out = select.select_discover(repos)
    assert len(out) == 15
    assert "u/ai" not in [r.name for r in out]
    assert [r.stars for r in out] == sorted([r.stars for r in out], reverse=True)
    assert out[0].stars == 39


def test_ai_page_only_ai_and_cap_15():
    repos = [repo(f"u/a{i}", stars=i, desc="AI agent") for i in range(1, 30)] + [repo("u/plain", 5000)]
    out = select.select_ai(repos)
    assert len(out) == 15
    assert all("a" in r.name for r in out) and "u/plain" not in [r.name for r in out]


def test_topics_capped_at_10_and_deduplicated():
    repos = [repo(f"u/r{i}", stars=i) for i in range(30)] + [repo("u/r5", 5)]
    out = select.select_topics({"finance": repos, "empty": []})
    assert len(out["finance"]) == 10
    assert len({r.name for r in out["finance"]}) == 10
    assert out["empty"] == []


def test_off_the_beaten_path_rules():
    ok = repo("u/ok", 50)
    too_big = repo("u/big", 500)
    too_small = repo("u/small", 5)
    stale = repo("u/stale", 50, updated="2026-11-01")
    old = repo("u/old", 50, created="2026-06-01")
    ai = repo("u/ai", 50, desc="GPT thing")
    edge_low, edge_high = repo("u/e20", 20), repo("u/e200", 200)
    out = select.select_off_path([ok, too_big, too_small, stale, old, ai, edge_low, edge_high], TODAY)
    assert {r.name for r in out} == {"u/ok", "u/e20", "u/e200"}


def test_off_path_capped():
    out = select.select_off_path([repo(f"u/r{i}", 50 + i) for i in range(30)], TODAY)
    assert len(out) == 6


def test_build_selection_full():
    gh = {"rising": [repo("u/a", 10), repo("u/b", 20, "LLM")], "off_path": [repo("u/c", 30)],
          "topics": {"finance": [repo("u/d", 5)]}}
    hn = [HNPost("Show HN: x", 5, "u")]
    s = select.build_selection(gh, hn, TODAY)
    assert [r.name for r in s["discover"]] == ["u/a"]
    assert [r.name for r in s["ai"]] == ["u/b"]
    assert [r.name for r in s["off_path"]] == ["u/c"]
    assert s["topics"]["finance"][0].name == "u/d"
    assert s["hn"] == hn


def test_build_selection_when_a_source_failed():
    s = select.build_selection(None, None, TODAY)
    assert s["discover"] == [] and s["ai"] == [] and s["off_path"] == [] and s["hn"] == []
    assert s["topics"] == {}


def test_build_selection_adds_flags_only_for_suspicious_projects():
    odd = repo("u/odd", 5000)
    odd.forks = 4000
    gh = {"rising": [odd, repo("u/fine", 10)], "off_path": [], "topics": {"x": [repo("u/fine", 10)]}}
    s = select.build_selection(gh, [], TODAY)
    assert "u/odd" in s["flags"] and any("many copies" in f for f in s["flags"]["u/odd"])
    assert "u/fine" not in s["flags"]
