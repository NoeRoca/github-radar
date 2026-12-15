"""Builds the copy-and-paste prompt for the "For you" tab. Contains nothing personal."""

PROMPT = """You know me from our past conversations and your memory of me. Below is this week's list of new and fast-rising open-source projects from my "GitHub Radar".

Pick the 5 that would be most interesting or useful for me, based on everything you know about me (my devices, hobbies, projects, work, habits and goals). For each one give me:
1. What it does, in one plain sentence (I'm not a developer, so no jargon).
2. Why it fits me specifically.
3. How easy it is to try: no technical skill needed, or needs some.

Flag anything that looks risky (very new, few stars, unknown author). Don't pad the list: if fewer than 5 fit me, show fewer. Finish with one theme from this week that I should keep an eye on.

Here is the list:
"""


def _groups(selection, topic_names):
    yield "Top new projects of the week (created in the last 7 days, AI included)", selection.get("top_week", [])
    yield "Trending on GitHub this week (most stars gained, includes older projects)", selection.get("trending", [])
    yield "New and rising projects", selection["discover"]
    yield "New and rising AI projects", selection["ai"]
    yield "Off the beaten path (small, young projects)", selection["off_path"]
    for name in topic_names:
        yield f"Topic: {name}", selection["topics"].get(name, [])


def has_projects(selection) -> bool:
    return bool(selection.get("top_week") or selection.get("trending") or selection["discover"] or selection["ai"] or selection["off_path"] or selection["hn"]
                or any(selection["topics"].values()))


def build_prompt(selection, topic_names) -> str:
    from .render import truncate  # imported here to avoid a circular import

    from .flags import drop_very_new

    top_names = {r.name for r in selection.get("top_week", [])}
    gains = {r.name: r.gained for r in selection.get("trending", []) if r.gained is not None}
    lines, seen = [PROMPT], set()
    for title, repos in _groups(selection, topic_names):
        fresh = [r for r in repos if r.name not in seen]
        if not fresh:
            continue
        lines.append(f"\n## {title}")
        for r in fresh:
            seen.add(r.name)
            desc = truncate(r.description) if r.description and r.description.strip() else "No description"
            note = selection.get("flags", {}).get(r.name, [])
            if r.name in top_names:
                note = drop_very_new(note)
            warn = f" [WARNING: {'; '.join(note)}]" if note else ""
            facts = [f"stars: {r.stars:,}"]
            if r.name in gains:
                facts.append(f"+{gains[r.name]:,} stars this week")
            if r.updated:
                facts.append(f"updated {r.updated}")
            lines.append(f"- {r.name}: {desc} ({', '.join(facts)}){warn} {r.url}")
    if selection["hn"]:
        lines.append("\n## Top Show HN posts (people showing off what they built)")
        for p in selection["hn"]:
            lines.append(f"- {p.title} ({p.points:,} points) {p.url}")
    return "\n".join(lines) + "\n"
