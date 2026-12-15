"""Warning badges for projects whose numbers or wording look unusual. A prompt to look closer, not a verdict."""
import re
from datetime import date

COPY_SHARE = 0.40      # copies (forks) as a share of stars
COPY_MIN_STARS = 500   # ignore small projects
NEW_DAYS = 14
_RISKY = re.compile(
    r"(?<![a-z0-9])(?:unofficial|crack|cracked|keygen|vip|bypass|cheat|cheats|pirated)(?![a-z0-9])")


def flags(repo, today: date) -> list:
    out = []
    if repo.stars >= COPY_MIN_STARS and repo.forks >= repo.stars * COPY_SHARE:
        out.append(f"Unusually many copies: {repo.forks:,} copies (forks) for {repo.stars:,} stars")
    try:
        age = (today - date.fromisoformat(repo.created)).days
    except ValueError:
        age = None
    if age is not None and age < NEW_DAYS:
        out.append("Very new: created today" if age <= 0 else f"Very new: created {age} days ago")
    text = " ".join([*repo.topics, repo.description or ""]).lower()
    found = _RISKY.search(text)
    if found:
        out.append(f"Unofficial or may break rules: mentions “{found.group(0)}”")
    return out


def drop_very_new(items) -> list:
    """On "Top of the week" every project is new by definition, so that badge is just noise."""
    return [f for f in items if not f.startswith("Very new")]
