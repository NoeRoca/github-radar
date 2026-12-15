from radar import foryou
from radar.models import HNPost, Repo


def repo(name, desc="A tool", stars=10):
    return Repo(name=name, description=desc, stars=stars, updated="2026-11-29", created="2026-11-10",
                url="https://github.com/" + name, topics=[])


def sel(**over):
    s = {"topics": {"finance": [repo("u/f", "Budget app", 77)]}, "discover": [repo("u/d", "Great thing", 1234)],
         "off_path": [repo("u/o", "Tiny gem", 50)], "ai": [repo("u/a", "AI helper", 900)],
         "hn": [HNPost("Show HN: Cool", 321, "https://cool.example")]}
    s.update(over)
    return s


def test_prompt_starts_with_instructions_that_rely_on_chat_memory():
    p = foryou.build_prompt(sel(), ["finance"])
    assert p.startswith("You know me from our past conversations")
    assert "not a developer" in p and "Pick the 5" in p


def test_prompt_lists_every_kind_of_item_with_stars_and_links():
    p = foryou.build_prompt(sel(), ["finance"])
    for text in ("u/d", "Great thing", "1,234", "https://github.com/u/d", "u/a", "u/o", "u/f", "finance",
                 "Show HN: Cool", "321", "https://cool.example"):
        assert text in p, text


def test_same_project_is_listed_only_once():
    s = sel(topics={"finance": [repo("u/d", "Great thing", 1234)]})
    assert foryou.build_prompt(s, ["finance"]).count("https://github.com/u/d") == 1


def test_missing_description_never_shows_none():
    p = foryou.build_prompt(sel(discover=[repo("u/d", None)]), ["finance"])
    assert "No description" in p and "None" not in p


def test_long_description_is_shortened():
    p = foryou.build_prompt(sel(discover=[repo("u/d", "x" * 900)]), ["finance"])
    assert "x" * 300 not in p


def test_has_projects():
    assert foryou.has_projects(sel())
    assert not foryou.has_projects(sel(topics={}, discover=[], off_path=[], ai=[], hn=[]))


def test_prompt_includes_warning_flags():
    s = sel()
    s["flags"] = {"u/d": ["Very new: created 3 days ago"]}
    p = foryou.build_prompt(s, ["finance"])
    assert "Very new: created 3 days ago" in p


def test_prompt_lists_top_of_the_week_first():
    s = sel(top_week=[repo("u/hit", "Breakout", 4000)])
    p = foryou.build_prompt(s, ["finance"])
    assert "Top new projects of the week" in p and "u/hit" in p
    assert p.index("u/hit") < p.index("u/d")
    assert foryou.has_projects(sel(topics={}, discover=[], off_path=[], ai=[], hn=[],
                                   top_week=[repo("u/hit")]))


def test_prompt_drops_very_new_for_top_of_week_items_only():
    s = sel(top_week=[repo("u/hit", "Breakout", 4000)], discover=[repo("u/d", "Great thing", 1234)])
    s["flags"] = {"u/hit": ["Very new: created 2 days ago"],
                  "u/d": ["Very new: created 5 days ago"],
                  "u/f": ["Unusually many copies: 9 copies (forks) for 10 stars"]}
    p = foryou.build_prompt(s, ["finance"])
    assert "created 2 days ago" not in p
    assert "created 5 days ago" in p and "Unusually many copies" in p


def test_prompt_lists_trending_with_weekly_gain():
    t = repo("u/t", "Hot thing", 40817)
    t.gained = 4998
    p = foryou.build_prompt(sel(trending=[t]), ["finance"])
    assert "Trending on GitHub this week" in p and "u/t" in p
    assert "40,817" in p and "+4,998" in p


def test_prompt_shows_weekly_gain_even_if_project_was_listed_in_an_earlier_group():
    t = repo("u/d", "Great thing", 1234)
    t.gained = 777
    p = foryou.build_prompt(sel(trending=[t]), ["finance"])
    assert p.count("https://github.com/u/d") == 1 and "+777" in p


def test_prompt_without_updated_date_does_not_print_an_empty_one():
    t = repo("u/t", "Hot thing", 10)
    t.gained = 5
    t.updated = ""
    line = [l for l in foryou.build_prompt(sel(trending=[t]), ["finance"]).splitlines() if "u/t" in l][0]
    assert "updated" not in line


def test_has_projects_counts_trending():
    assert foryou.has_projects(sel(topics={}, discover=[], off_path=[], ai=[], hn=[],
                                   trending=[repo("u/t")]))
