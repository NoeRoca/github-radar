"""Decide whether a project is an AI project (whole-word matching only)."""
import re

AI_WORDS = [
    "llm", "llms", "ai", "gpt", "agent", "agents", "machine-learning", "deep-learning",
    "rag", "chatbot", "openai", "anthropic", "claude", "copilot",
]
_PATTERN = re.compile(
    r"(?<![a-z0-9])(?:" + "|".join(re.escape(w) for w in AI_WORDS) + r"|machine learning|deep learning)(?![a-z0-9])"
)


def is_ai(repo) -> bool:
    text = " ".join([*repo.topics, repo.description or ""]).lower()
    return bool(_PATTERN.search(text))
