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


def test_top_week_includes_ai_only_last_7_days_sorted_and_capped():
    fresh = [repo(f"u/w{i}", stars=1000 + i, created="2026-11-28") for i in range(25)]
    ai = repo("u/ai", 99999, "An LLM agent", created="2026-11-30")
    old = repo("u/old", 88888, created="2026-11-10")
    edge = repo("u/edge", 5, created="2026-11-24")      # exactly 7 days ago: included
    too_old = repo("u/tooold", 77777, created="2026-11-23")
    out = select.select_top_week(fresh + [ai, old, edge, too_old], TODAY)
    names = [r.name for r in out]
    assert len(out) == 15 and names[0] == "u/ai"
    assert "u/old" not in names and "u/tooold" not in names
    assert [r.stars for r in out] == sorted([r.stars for r in out], reverse=True)
    assert select.select_top_week([edge], TODAY)[0].name == "u/edge"


def test_top_week_deduplicates():
    out = select.select_top_week([repo("u/a", 5, created="2026-11-30")] * 3, TODAY)
    assert len(out) == 1


def test_build_selection_has_top_week_and_flags_cover_it():
    odd = repo("u/odd", 5000, created="2026-11-30")
    odd.forks = 4000
    gh = {"rising": [], "off_path": [], "topics": {}, "week": [odd]}
    s = select.build_selection(gh, [], TODAY)
    assert [r.name for r in s["top_week"]] == ["u/odd"]
    assert "u/odd" in s["flags"]


def test_build_selection_without_week_data_gives_empty_top_week():
    s = select.build_selection({"rising": [], "off_path": [], "topics": {}}, [], TODAY)
    assert s["top_week"] == []
    assert select.build_selection(None, None, TODAY)["top_week"] == []


def test_build_selection_carries_trending_and_flags_it():
    t = repo("u/t", 900, created="")
    t.gained = 300
    t.forks = 800
    s = select.build_selection(None, None, TODAY, trending=[t])
    assert [r.name for r in s["trending"]] == ["u/t"]
    assert "u/t" in s["flags"]          # many copies still flagged
    assert select.build_selection(None, None, TODAY)["trending"] == []


def test_shown_repos_includes_trending():
    t = repo("u/t", 5, created="")
    s = select.build_selection(None, None, TODAY, trending=[t])
    assert t in select.shown_repos(s)
