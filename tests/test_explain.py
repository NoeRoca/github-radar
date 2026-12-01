import pytest

from radar import explain
from radar.models import Repo


def make(desc=None, topics=(), language=None):
    return Repo(name="a/b", description=desc, stars=1, updated="2026-11-28", created="2026-11-01",
                url="u", topics=list(topics), language=language)


@pytest.mark.parametrize("repo, expected", [
    (make("Chrome extension to block ads"), "browser add-on"),
    (make("x", ["firefox-addon"]), "browser add-on"),
    (make("A fast CLI for notes"), "typing commands"),
    (make("x", ["command-line"]), "typing commands"),
    (make("Telegram bot that tracks habits"), "automated bot"),
    (make("An iOS app for workouts"), "phone app"),
    (make("x", ["android", "flutter"]), "phone app"),
    (make("Server connecting assistants to tools", ["mcp"]), "AI assistants"),
    (make("Desktop app built with Tauri"), "desktop app"),
    (make("A self-hosted budget app"), "own computer or server"),
    (make("A 2D platformer game"), "game"),
    (make("A web app for habits"), "website"),
    (make("Starter template for Next"), "starting template"),
    (make("A curated awesome list of tools", ["awesome"]), "list of links"),
    (make("A Python library for dates"), "building block"),
    (make("Helps with things", ["llm"]), "AI"),
    (make("Notebook stuff", language="Jupyter Notebook"), "notebook"),
])
def test_kind_label(repo, expected):
    assert expected in explain.kind_label(repo)


@pytest.mark.parametrize("desc", [None, "", "zzz", "A comfortable chair", "Cliff diving log"])
def test_always_returns_some_text_and_no_partial_word_matches(desc):
    out = explain.kind_label(make(desc))
    assert out and "None" not in out
    assert "typing commands" not in out and "automated bot" not in out


def test_glossary_has_plain_entries_for_hard_words():
    terms = {t for t, _ in explain.GLOSSARY}
    for needed in ("Repository", "Stars", "Open source", "LLM", "AI agent", "CLI", "Library",
                   "Self-hosted", "API", "MCP", "RAG", "Show HN", "Rising"):
        assert needed in terms, needed
    assert all(len(d) > 20 for _, d in explain.GLOSSARY)
