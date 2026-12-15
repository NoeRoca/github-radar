import json
from datetime import date
from html.parser import HTMLParser

import pytest

from radar import render
from radar.models import HNPost, Repo

TODAY = date(2026, 12, 1)
NAMES = ["productivity", "finance"]


def repo(name="u/r", desc="A tool", stars=1234, url=None):
    return Repo(name=name, description=desc, stars=stars, updated="2026-11-29", created="2026-11-10",
                url=url or "https://github.com/" + name, topics=[])


def selection(**over):
    s = {"topics": {"productivity": [repo()], "finance": [repo("u/f")]},
         "discover": [repo("u/d")], "off_path": [repo("u/o", stars=50)], "ai": [repo("u/a")],
         "hn": [HNPost("Show HN: Cool", 321, "https://cool.example")]}
    s.update(over)
    return s


def page(key="index", sel=None, warnings=(), **kw):
    return render.render_page(key, sel or selection(), NAMES, TODAY, list(warnings), **kw)


class Checker(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.scripts = [], []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_script = True
            self.scripts.append(dict(attrs))
        if tag in ("li", "ul", "section", "main", "header", "nav"):
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False
        if tag in ("li", "ul", "section", "main", "header", "nav"):
            assert self.stack and self.stack[-1] == tag, f"bad nesting at </{tag}>"
            self.stack.pop()


def assert_well_formed(html):
    c = Checker()
    c.feed(html)
    assert c.stack == []
    return c


# --- must-not-break rules -------------------------------------------------

def test_missing_description_shows_no_description_never_none():
    for d in (None, "", "   "):
        html = page(sel=selection(discover=[repo(desc=d)]), key="discover")
        assert "No description" in html
        assert ">None<" not in html and "None" not in html.replace("Nothing", "")


def test_html_in_description_is_escaped():
    evil = '<script>alert("x")</script><img src=x onerror=alert(1)>'
    html = page("discover", selection(discover=[repo(desc=evil)]))
    assert "<script>alert" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html
    assert_well_formed(html)


def test_html_in_name_and_hn_title_is_escaped():
    html = page("discover", selection(discover=[repo(name='u/<b>x</b>')],
                                      hn=[HNPost("<i>hi</i>", 1, "https://x.test")]))
    assert "<b>x</b>" not in html and "<i>hi</i>" not in html


def test_empty_topic_shows_nothing_new_this_week():
    html = page("index", selection(topics={"productivity": [], "finance": [repo()]}))
    assert "Nothing new this week" in html
    assert html.count("Nothing new this week") == 1
    html = page("index", selection(topics={}))
    assert html.count("Nothing new this week") == 2


def test_empty_sections_say_nothing_new():
    html = page("discover", selection(discover=[], hn=[], off_path=[]))
    assert html.count("Nothing new this week") == 3
    assert "Nothing new this week" in page("ai", selection(ai=[]))


def test_truncate_long_text_to_200():
    out = render.truncate("x" * 500)
    assert len(out) == 200 and out.endswith("…")


def test_truncate_short_text_unchanged():
    assert render.truncate("short text") == "short text"


@pytest.mark.parametrize("text", ["😀" * 500, "日本語のテキスト" * 100, "Ünïcödé é" * 100, "a\n\n\tb " * 100])
def test_truncate_emoji_and_non_english(text):
    out = render.truncate(text)
    assert len(out) <= 200
    html = page("discover", selection(discover=[repo(desc=text)]))
    assert_well_formed(html)
    assert text not in html


def test_warning_banner_visible_when_given():
    html = page(warnings=["Hacker News could not be reached this week."])
    assert 'role="alert"' in html and "Hacker News could not be reached" in html
    assert 'role="alert"' not in page()


def test_warning_text_is_escaped():
    assert "<b>" not in page(warnings=["<b>bad</b>"])


# --- page content ---------------------------------------------------------

def test_project_shows_name_description_stars_date_link():
    html = page("discover", selection(discover=[repo("octo/cat", "Purr loudly", 1234)]))
    assert "octo/cat" in html and "Purr loudly" in html and "1,234" in html
    assert "2026-11-29" in html and 'href="https://github.com/octo/cat"' in html


def test_hn_post_shows_title_points_link():
    html = page("discover")
    assert "Show HN: Cool" in html and "321" in html and 'href="https://cool.example"' in html


def test_every_page_shows_last_updated():
    for key in ("index", "discover", "ai"):
        assert "2026-12-01" in page(key)


def test_dangerous_link_scheme_is_neutralised():
    html = page("discover", selection(discover=[repo(url="javascript:alert(1)")]))
    assert "javascript:" not in html


def test_pages_are_mobile_first_with_dark_mode_and_app_hooks():
    html = page()
    assert 'name="viewport"' in html
    assert "prefers-color-scheme: dark" in html
    assert 'rel="manifest"' in html and "serviceWorker" in html
    assert 'rel="apple-touch-icon"' in html
    assert_well_formed(html)


def test_nav_links_three_pages():
    html = page()
    for href in ("index.html", "discover.html", "ai.html"):
        assert href in html


def test_root_prefix_used_for_assets_in_archive_pages():
    html = page(root="../../")
    assert 'href="../../manifest.webmanifest"' in html and "../../sw.js" in html


def test_page_sections_per_key():
    assert "productivity" in page("index") and "finance" in page("index")
    d = page("discover")
    assert "Show HN" in d and "Off the beaten path" in d
    assert "AI" in page("ai")


# --- writing the site -----------------------------------------------------

def test_write_site_creates_pages_assets_and_archive(tmp_path):
    render.write_site(tmp_path, selection(), NAMES, TODAY, [])
    for f in ("index.html", "discover.html", "ai.html", "manifest.webmanifest", "sw.js",
              "icon-192.png", "icon-512.png", "apple-touch-icon.png", ".nojekyll"):
        assert (tmp_path / f).exists(), f
    for f in ("index.html", "discover.html", "ai.html"):
        assert (tmp_path / "archive" / "2026-12-01" / f).exists()
    assert (tmp_path / "icon-192.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    m = json.loads((tmp_path / "manifest.webmanifest").read_text())
    assert m["display"] == "standalone" and m["start_url"] and m["icons"]
    assert "caches" in (tmp_path / "sw.js").read_text()


def test_archive_index_lists_all_weeks_newest_first(tmp_path):
    (tmp_path / "archive" / "2026-11-24").mkdir(parents=True)
    (tmp_path / "archive" / "2026-11-24" / "index.html").write_text("old")
    render.write_site(tmp_path, selection(), NAMES, TODAY, [])
    idx = (tmp_path / "archive" / "index.html").read_text()
    assert idx.index("2026-12-01") < idx.index("2026-11-24")
    assert 'href="2026-11-24/index.html"' in idx
    assert (tmp_path / "archive" / "2026-11-24" / "index.html").read_text() == "old"


def test_service_worker_cache_name_changes_with_date(tmp_path):
    render.write_site(tmp_path, selection(), NAMES, TODAY, [])
    assert "2026-12-01" in (tmp_path / "sw.js").read_text()


# --- plain-English helpers -----------------------------------------------

def test_each_project_shows_what_kind_of_thing_it_is():
    html = page("discover", selection(discover=[repo(desc="A fast CLI for notes")]))
    assert "What it is:" in html and "typing commands" in html


def test_every_page_links_to_jargon_page_and_explains_it():
    for key in ("index", "discover", "ai"):
        assert 'href="jargon.html"' in page(key)
    assert 'href="../../jargon.html"' in page(root="../../")


def test_jargon_page_lists_every_glossary_term():
    from radar import explain
    html = render.render_jargon(TODAY)
    for term, desc in explain.GLOSSARY:
        assert term in html
    assert_well_formed(html)
    assert "2026-12-01" in html


def test_write_site_creates_jargon_page_and_caches_it(tmp_path):
    render.write_site(tmp_path, selection(), NAMES, TODAY, [])
    assert (tmp_path / "jargon.html").exists()
    assert "jargon.html" in (tmp_path / "sw.js").read_text()


def test_ai_summary_replaces_label_when_available():
    sel = selection(discover=[repo("u/d", "A fast CLI")])
    sel["summaries"] = {"u/d": "Lets you jot notes <b>quickly</b>."}
    html = page("discover", sel)
    assert "In plain words:" in html and "Lets you jot notes" in html and "AI summary" in html
    assert "<b>quickly</b>" not in html
    assert "typing commands" not in html


def test_label_used_when_no_summary_for_that_project():
    sel = selection(discover=[repo("u/d", "A fast CLI")])
    sel["summaries"] = {"u/other": "x"}
    assert "What it is:" in page("discover", sel)


# --- "For you" tab ---------------------------------------------------------

def test_foryou_page_has_copy_button_prompt_and_project_list():
    html = page("foryou")
    assert "Copy" in html and "<textarea" in html and "You know me from our past conversations" in html
    assert "u/d" in html and "Show HN: Cool" in html
    assert "ChatGPT" in html and "Claude" in html
    assert_well_formed(html)


def test_foryou_page_escapes_hostile_text_inside_the_text_box():
    evil = "</textarea><script>alert(1)</script>"
    html = page("foryou", selection(discover=[repo(desc=evil)]))
    assert "&lt;/textarea&gt;&lt;script&gt;alert(1)" in html
    assert "<script>alert(1)" not in html and html.count("</textarea>") == 1


def test_foryou_page_with_nothing_says_nothing_new_and_has_no_copy_box():
    html = page("foryou", selection(topics={}, discover=[], off_path=[], ai=[], hn=[]))
    assert "Nothing new this week" in html and "<textarea" not in html


def test_nav_has_for_you_tab_and_it_is_written_and_cached(tmp_path):
    assert 'href="foryou.html"' in page("index")
    render.write_site(tmp_path, selection(), NAMES, TODAY, [])
    assert (tmp_path / "foryou.html").exists()
    assert (tmp_path / "archive" / "2026-12-01" / "foryou.html").exists()
    assert "foryou.html" in (tmp_path / "sw.js").read_text()


# --- warning badges ---------------------------------------------------------

def test_badges_are_shown_for_flagged_projects_and_escaped():
    sel = selection(discover=[repo("u/d")])
    sel["flags"] = {"u/d": ["Very new: created 3 days ago", "Unofficial <b>x</b>"]}
    html = page("discover", sel)
    assert "Very new: created 3 days ago" in html and 'class="badge"' in html
    assert "<b>x</b>" not in html
    assert_well_formed(html)


def test_no_badges_when_no_flags():
    assert 'class="badge"' not in page("discover")


def test_every_page_says_star_counts_are_from_monday_morning():
    for key in ("index", "discover", "ai", "foryou"):
        assert "Star counts are from" in page(key)


def test_jargon_page_explains_the_warning_badges():
    assert "Warning badges" in render.render_jargon(TODAY)


# --- "Top of the week" tab ---------------------------------------------------

def test_top_week_page_shows_projects_and_explains_the_rule():
    html = page("topweek", selection(top_week=[repo("u/hit", "Big new thing", 4321)]))
    assert "u/hit" in html and "Big new thing" in html and "4,321" in html
    assert "last 7 days" in html
    assert 'href="topweek.html"' in page("index")
    assert_well_formed(html)


def test_top_week_page_empty_says_nothing_new():
    assert "Nothing new this week" in page("topweek", selection(top_week=[]))


def test_top_week_shows_summary_and_badges():
    sel = selection(top_week=[repo("u/hit")])
    sel["summaries"] = {"u/hit": "Does a useful thing."}
    sel["flags"] = {"u/hit": ["Unusually many copies: 9 copies (forks) for 10 stars"]}
    html = page("topweek", sel)
    assert "Does a useful thing." in html and "Unusually many copies" in html


def test_top_week_written_cached_and_archived(tmp_path):
    render.write_site(tmp_path, selection(top_week=[repo("u/hit")]), NAMES, TODAY, [])
    assert (tmp_path / "topweek.html").exists()
    assert (tmp_path / "archive" / "2026-12-01" / "topweek.html").exists()
    assert "topweek.html" in (tmp_path / "sw.js").read_text()


def test_top_week_tab_hides_very_new_badge_but_keeps_others():
    sel = selection(top_week=[repo("u/hit")], discover=[repo("u/hit")])
    sel["flags"] = {"u/hit": ["Very new: created 2 days ago", "Unusually many copies: 9 copies (forks) for 10 stars"]}
    top = page("topweek", sel)
    assert "Very new" not in top and "Unusually many copies" in top
    assert "Very new" in page("discover", sel)


def test_top_week_tab_shows_no_badge_box_when_only_very_new():
    sel = selection(top_week=[repo("u/hit")])
    sel["flags"] = {"u/hit": ["Very new: created 2 days ago"]}
    assert 'class="badge"' not in page("topweek", sel)


# --- Trending tab ------------------------------------------------------------

def trending_repo(name="u/t", gained=4998, stars=40817):
    r = repo(name, "Hot thing", stars)
    r.gained = gained
    r.updated = ""
    return r


def test_trending_page_shows_gain_total_and_explains_itself():
    html = page("trending", selection(trending=[trending_repo()]))
    assert "u/t" in html and "Hot thing" in html and "40,817" in html and "4,998" in html
    assert "stars this week" in html and "Trending" in html
    assert "updated" not in html.split("u/t", 1)[1].split("</li>")[0]
    assert 'href="trending.html"' in page("index")
    assert_well_formed(html)


def test_trending_page_empty_says_nothing_new():
    assert "Nothing new this week" in page("trending", selection(trending=[]))


def test_trending_shows_summary_and_badges():
    sel = selection(trending=[trending_repo()])
    sel["summaries"] = {"u/t": "Does a useful thing."}
    sel["flags"] = {"u/t": ["Unusually many copies: 9 copies (forks) for 10 stars"]}
    html = page("trending", sel)
    assert "Does a useful thing." in html and "Unusually many copies" in html


def test_trending_written_cached_and_archived(tmp_path):
    render.write_site(tmp_path, selection(trending=[trending_repo()]), NAMES, TODAY, [])
    assert (tmp_path / "trending.html").exists()
    assert (tmp_path / "archive" / "2026-12-01" / "trending.html").exists()
    assert "trending.html" in (tmp_path / "sw.js").read_text()


def test_jargon_page_explains_trending():
    assert "Trending" in render.render_jargon(TODAY)
