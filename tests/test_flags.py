from datetime import date

import pytest

from radar import flags
from radar.models import Repo

TODAY = date(2026, 12, 1)


def make(stars=1000, forks=10, created="2026-10-01", desc="A tool", topics=()):
    return Repo(name="a/b", description=desc, stars=stars, updated="2026-11-30", created=created,
                url="u", topics=list(topics), forks=forks)


def test_clean_project_has_no_flags():
    assert flags.flags(make(), TODAY) == []


def test_many_copies_flag_at_40_percent_or_more():
    out = flags.flags(make(stars=1000, forks=400), TODAY)
    assert len(out) == 1 and "Unusually many copies" in out[0]
    assert "400" in out[0] and "1,000" in out[0]
    assert flags.flags(make(stars=1000, forks=399), TODAY) == []


def test_many_copies_ignored_for_small_projects():
    assert flags.flags(make(stars=100, forks=90), TODAY) == []


def test_very_new_flag_under_14_days():
    out = flags.flags(make(created="2026-11-19"), TODAY)  # 12 days
    assert len(out) == 1 and "Very new" in out[0] and "12 days" in out[0]
    assert flags.flags(make(created="2026-11-17"), TODAY) == []  # exactly 14 days


def test_created_today_says_today():
    assert "today" in flags.flags(make(created="2026-12-01"), TODAY)[0]


@pytest.mark.parametrize("desc, topics", [
    ("Unofficial client for a streaming service", []),
    ("Cracked apps collection", []),
    ("Get VIP for free", []),
    ("Bypass the paywall", []),
    ("Game cheat menu", []),
    ("plain", ["vip"]),
    ("plain", ["unofficial"]),
])
def test_unofficial_or_rule_breaking_words(desc, topics):
    out = flags.flags(make(desc=desc, topics=topics), TODAY)
    assert len(out) == 1 and "Unofficial or may break rules" in out[0]


@pytest.mark.parametrize("desc", ["Cracking the coding interview", "A vipassana timer", "Bypassing is fun", None, ""])
def test_partial_words_are_not_flagged(desc):
    assert flags.flags(make(desc=desc), TODAY) == []


def test_several_flags_together():
    out = flags.flags(make(stars=12535, forks=9386, created="2026-11-25", desc="Unofficial app"), TODAY)
    assert len(out) == 3


def test_drop_very_new_removes_only_that_badge():
    items = ["Very new: created 3 days ago", "Unusually many copies: 5 copies (forks) for 9 stars"]
    assert flags.drop_very_new(items) == [items[1]]
    assert flags.drop_very_new(["Very new: created today"]) == []
    assert flags.drop_very_new([]) == []
