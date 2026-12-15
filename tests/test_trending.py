import urllib.error
from pathlib import Path

import pytest

from radar import trending
from radar.sources import SourceError, make_text_fetcher

FIX = Path(__file__).parent / "fixtures" / "github_trending.html"


def art(name="o/r", desc="A description", lang="Python", stars="1,234", forks="56",
        gained="789 stars this week"):
    owner, repo = name.split("/")
    d = f'<p class="col-9 color-fg-muted my-1 pr-4">\n  {desc}\n</p>' if desc is not None else ""
    lg = f'<span itemprop="programmingLanguage">{lang}</span>' if lang else ""
    return (f'<article class="Box-row"><h2 class="h3 lh-condensed"><a href="/{name}" class="Link">'
            f'<span class="text-normal">{owner} /</span> {repo}</a></h2>{d}'
            f'<div class="f6">{lg}<a href="/{name}/stargazers" class="Link"><svg></svg>\n {stars}</a>'
            f'<a href="/{name}/forks" class="Link"><svg></svg> {forks}</a>'
            f'<span class="d-inline-block float-sm-right"><svg></svg> {gained}</span></div></article>')


def page(*articles):
    return "<html><body>" + "".join(articles) + "</body></html>"


def test_parses_the_real_saved_page():
    repos = trending.parse_trending(FIX.read_text(encoding="utf-8"))
    assert [r.name for r in repos] == ["mksglu/context-mode", "BitterSecurity/Decepticon",
                                       "magnitudedev/magnitude"]
    first = repos[0]
    assert first.stars == 40817 and first.forks == 2697 and first.gained == 4998
    assert first.language == "JavaScript"
    assert first.url == "https://github.com/mksglu/context-mode"
    assert first.description.startswith("Free, local plugin that keeps tool output")
    assert "\n" not in first.description


def test_parses_all_fields_from_a_simple_block():
    [r] = trending.parse_trending(page(art()))
    assert (r.name, r.description, r.language, r.stars, r.forks, r.gained) == (
        "o/r", "A description", "Python", 1234, 56, 789)
    assert r.url == "https://github.com/o/r"
    assert r.updated == "" and r.created == "" and r.topics == []


def test_missing_description_and_language_are_none():
    [r] = trending.parse_trending(page(art(desc=None, lang=None)))
    assert r.description is None and r.language is None


def test_entities_in_description_are_decoded_not_double_escaped():
    [r] = trending.parse_trending(page(art(desc="Tom &amp; Jerry &lt;b&gt;fun&lt;/b&gt;")))
    assert r.description == "Tom & Jerry <b>fun</b>"


def test_today_and_month_gain_wording_also_parsed():
    [r] = trending.parse_trending(page(art(gained="55 stars today")))
    assert r.gained == 55
    [r] = trending.parse_trending(page(art(gained="1,000 stars this month")))
    assert r.gained == 1000


def test_block_without_a_name_is_skipped_and_others_kept():
    bad = '<article class="Box-row"><h2>no link here</h2></article>'
    repos = trending.parse_trending(page(bad, art("a/b"), bad))
    assert [r.name for r in repos] == ["a/b"]


def test_missing_gain_means_none_not_a_crash():
    [r] = trending.parse_trending(page(art(gained="")))
    assert r.gained is None


@pytest.mark.parametrize("html", ["", "<html><body>Sign in to continue</body></html>", "x" * 5000])
def test_page_with_no_projects_raises_a_clear_error(html):
    with pytest.raises(SourceError) as e:
        trending.parse_trending(html)
    assert "layout" in str(e.value).lower()


def test_fetch_trending_uses_weekly_url_and_caps_the_list():
    seen = []
    html = page(*[art(f"o/r{i}") for i in range(30)])
    repos = trending.fetch_trending(lambda url: seen.append(url) or html, limit=15)
    assert seen == ["https://github.com/trending?since=weekly"]
    assert len(repos) == 15 and repos[0].name == "o/r0"


def test_fetch_trending_passes_errors_up():
    def boom(url):
        raise SourceError("down")

    with pytest.raises(SourceError):
        trending.fetch_trending(boom)


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_text_fetcher_returns_page_text_and_sends_no_token():
    seen = {}

    def opener(req, timeout):
        seen["auth"] = req.get_header("Authorization")
        seen["ua"] = req.get_header("User-agent")
        return FakeResp("héllo".encode("utf-8"))

    assert make_text_fetcher(opener=opener)("https://github.com/trending") == "héllo"
    assert seen["auth"] is None and seen["ua"] == "github-radar"


def test_text_fetcher_network_error_becomes_source_error():
    def opener(req, timeout):
        raise urllib.error.URLError("no network")

    with pytest.raises(SourceError):
        make_text_fetcher(opener=opener)("https://github.com/trending")
