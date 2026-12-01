import pytest
from radar.models import Repo
from radar.classify import is_ai


def make(desc=None, topics=()):
    return Repo(name="a/b", description=desc, stars=1, updated="2026-11-28",
                created="2026-11-01", url="u", topics=list(topics))


@pytest.mark.parametrize("desc", [
    "A fast LLM runtime", "An AI notebook", "GPT wrapper", "Autonomous agent framework",
    "many agents talking", "Machine-learning toolkit", "deep-learning lib", "RAG pipeline",
    "A chatbot for you", "OpenAI client", "Anthropic SDK", "Claude helper", "Copilot plugin",
])
def test_ai_words_in_description(desc):
    assert is_ai(make(desc))


@pytest.mark.parametrize("topic", ["llm", "ai", "gpt", "agents", "machine-learning", "rag", "chatbot"])
def test_ai_words_in_topics(topic):
    assert is_ai(make("plain tool", [topic]))


@pytest.mark.parametrize("desc", ["A comfortable chair", "Fair share tracker", "Maintain your garden",
                                  "Drag and drop", "Waiter app", "Email client", None, ""])
def test_not_ai_when_only_part_of_a_word(desc):
    assert not is_ai(make(desc))


def test_topic_substring_is_not_ai():
    assert not is_ai(make("x", ["chair", "paint"]))
