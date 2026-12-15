from radar.models import Repo, HNPost


def test_repo_from_github_item_reads_fields():
    item = {
        "full_name": "a/b", "description": "Hello", "stargazers_count": 42,
        "pushed_at": "2026-11-28T10:00:00Z", "created_at": "2026-11-01T10:00:00Z",
        "html_url": "https://github.com/a/b", "topics": ["x", "y"],
        "fork": False, "archived": False,
    }
    r = Repo.from_github(item)
    assert r.name == "a/b"
    assert r.description == "Hello"
    assert r.stars == 42
    assert r.updated == "2026-11-28"
    assert r.created == "2026-11-01"
    assert r.url == "https://github.com/a/b"
    assert r.topics == ["x", "y"]


def test_repo_missing_description_is_none_and_topics_empty():
    r = Repo.from_github({"full_name": "a/b", "description": None, "stargazers_count": 1,
                          "pushed_at": "2026-11-28T10:00:00Z", "created_at": "2026-11-01T10:00:00Z",
                          "html_url": "u"})
    assert r.description is None
    assert r.topics == []


def test_hnpost_from_hit():
    p = HNPost.from_hit({"title": "Show HN: X", "points": 120, "objectID": "99", "url": "https://x.io"})
    assert p.title == "Show HN: X"
    assert p.points == 120
    assert p.url == "https://x.io"


def test_hnpost_without_url_links_to_hn_discussion():
    p = HNPost.from_hit({"title": "Show HN: X", "points": None, "objectID": "99"})
    assert p.points == 0
    assert p.url == "https://news.ycombinator.com/item?id=99"


def test_repo_reads_language_and_defaults_to_none():
    base = {"full_name": "a/b", "description": "d", "stargazers_count": 1,
            "pushed_at": "2026-11-28T10:00:00Z", "created_at": "2026-11-01T10:00:00Z", "html_url": "u"}
    assert Repo.from_github({**base, "language": "Python"}).language == "Python"
    assert Repo.from_github(base).language is None


def test_repo_reads_forks_and_defaults_to_zero():
    base = {"full_name": "a/b", "description": "d", "stargazers_count": 1,
            "pushed_at": "2026-11-28T10:00:00Z", "created_at": "2026-11-01T10:00:00Z", "html_url": "u"}
    assert Repo.from_github({**base, "forks_count": 77}).forks == 77
    assert Repo.from_github(base).forks == 0


def test_repo_gained_defaults_to_none():
    r = Repo(name="a/b", description=None, stars=1, updated="", created="", url="u")
    assert r.gained is None
