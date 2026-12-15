"""Turn the selection into static web pages that work as an installable app."""
import json
import math
import re
import struct
import zlib
from datetime import date
from html import escape
from pathlib import Path

from .explain import GLOSSARY, kind_label
from .flags import drop_very_new
from .foryou import build_prompt, has_projects

DESC_LIMIT = 200
PAGES = [("index", "My topics"), ("discover", "Discover"), ("ai", "AI"), ("topweek", "Top of the week"),
         ("trending", "Trending"), ("foryou", "For you")]
EMPTY = "Nothing new this week"
_DATE_DIR = re.compile(r"^\d{4}-\d{2}-\d{2}$")

CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--text:#1a1f29;--muted:#5b6575;--accent:#1f6feb;--line:#e1e5ea;--warn-bg:#fff4ce;--warn-text:#5c4400}
@media (prefers-color-scheme: dark){:root{--bg:#0d1117;--card:#161b22;--text:#e6edf3;--muted:#8b949e;--accent:#58a6ff;--line:#30363d;--warn-bg:#3a2f0b;--warn-text:#ffe08a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left)}
header,main,footer{max-width:46rem;margin:0 auto;padding:0 1rem}
h1{font-size:1.5rem;margin:1rem 0 .25rem}
h2{font-size:1.15rem;margin:1.6rem 0 .6rem}
.updated{color:var(--muted);font-size:.9rem;margin:0 0 .75rem}
nav{display:flex;flex-wrap:wrap;gap:.4rem;margin:.5rem 0 1rem}
nav a{padding:.45rem .8rem;border:1px solid var(--line);border-radius:2rem;color:var(--text);text-decoration:none;background:var(--card);font-size:.95rem}
nav a[aria-current=page]{background:var(--accent);border-color:var(--accent);color:#fff}
.warn{background:var(--warn-bg);color:var(--warn-text);padding:.7rem 1rem;border-radius:.6rem;margin:.5rem 0 1rem}
ul.list{list-style:none;margin:0;padding:0;display:grid;gap:.6rem}
li.item{background:var(--card);border:1px solid var(--line);border-radius:.7rem;padding:.75rem .9rem;overflow-wrap:anywhere}
li.item a.name{font-weight:600;color:var(--accent);text-decoration:none}
li.item p{margin:.3rem 0}
.meta{color:var(--muted);font-size:.85rem}
.badge{margin:.35rem 0;padding:.35rem .6rem;border-radius:.5rem;background:var(--warn-bg);color:var(--warn-text);font-size:.85rem}
.kind{color:var(--text);font-size:.9rem}
.kind::first-line{font-weight:500}
dl{margin:0}dt{font-weight:600;margin-top:.9rem}dd{margin:.15rem 0 0;color:var(--muted)}
.copy{background:var(--accent);color:#fff;border:0;border-radius:2rem;padding:.7rem 1.2rem;font-size:1rem;cursor:pointer}
textarea{width:100%;margin-top:.8rem;background:var(--card);color:var(--text);border:1px solid var(--line);border-radius:.6rem;padding:.6rem;font:.8rem/1.4 ui-monospace,Menlo,monospace}
ol{padding-left:1.2rem}
.empty{color:var(--muted);font-style:italic}
footer{color:var(--muted);font-size:.8rem;padding-bottom:2rem;margin-top:2rem}
"""

SW = """const CACHE = "radar-%(date)s";
const CORE = ["./", "index.html", "discover.html", "ai.html", "topweek.html", "trending.html", "foryou.html", "jargon.html", "manifest.webmanifest", "icon-192.png"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
        return res;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: true }))
  );
});
"""


def truncate(text: str, limit: int = DESC_LIMIT) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _safe_url(url: str) -> str:
    return url if re.match(r"^https?://", url or "", re.I) else "#"


def _meta(r) -> str:
    if r.gained is not None:
        updated = f" · updated {escape(r.updated)}" if r.updated else ""
        return f"★ {r.stars:,} · +{r.gained:,} stars this week{updated}"
    return f"★ {r.stars:,} · updated {escape(r.updated)}"


def _badges(items) -> str:
    return "".join(f'<p class="badge">\u26a0 {escape(f)}</p>' for f in items)


def _kind_line(r, summaries) -> str:
    if r.name in summaries:
        return (f'<p class="kind">In plain words: {escape(summaries[r.name])} '
                '<span class="meta">(AI summary)</span></p>')
    return f'<p class="kind">What it is: {escape(kind_label(r))}</p>'


def _project(r, summaries=None, flag_map=None) -> str:
    desc = truncate(r.description) if r.description and r.description.strip() else "No description"
    return (
        '<li class="item">'
        f'<a class="name" href="{escape(_safe_url(r.url), quote=True)}">{escape(r.name)}</a>'
        f"<p>{escape(desc)}</p>"
        f"{_kind_line(r, summaries or {})}"
        f"{_badges((flag_map or {}).get(r.name, []))}"
        f'<div class="meta">{_meta(r)}</div>'
        "</li>"
    )


def _hn(p) -> str:
    return (
        '<li class="item">'
        f'<a class="name" href="{escape(_safe_url(p.url), quote=True)}">{escape(p.title)}</a>'
        f'<div class="meta">{p.points:,} points</div>'
        "</li>"
    )


def _section(heading: str, items, fmt) -> str:
    body = f'<ul class="list">{"".join(fmt(i) for i in items)}</ul>' if items else f'<p class="empty">{EMPTY}</p>'
    return f"<section><h2>{escape(heading)}</h2>{body}</section>"


def _foryou(selection, topic_names) -> str:
    if not has_projects(selection):
        return f'<section><p class="empty">{EMPTY}</p></section>'
    prompt = build_prompt(selection, topic_names)
    return (
        "<section><h2>Let your own AI pick for you</h2>"
        "<p>ChatGPT and Claude already know you from your past chats. This page hands them this week's list, "
        "so they can pick what fits <em>you</em>. Nothing personal is stored here.</p>"
        "<ol><li>Tap <strong>Copy</strong>.</li>"
        "<li>Open ChatGPT or Claude (the one you chat with most).</li>"
        "<li>Paste, send, and read what it picks for you.</li></ol>"
        '<button type="button" class="copy" id="copy">Copy prompt and list</button> '
        '<span class="meta" id="copied" role="status"></span>'
        f'<textarea id="prompt" readonly rows="12" aria-label="Prompt and project list">{escape(prompt)}</textarea>'
        "<script>(function(){var b=document.getElementById('copy'),t=document.getElementById('prompt'),"
        "m=document.getElementById('copied');b.addEventListener('click',function(){"
        "function ok(){m.textContent='Copied. Now paste it in ChatGPT or Claude.';}"
        "function fb(){t.select();t.setSelectionRange(0,t.value.length);"
        "try{document.execCommand('copy');ok();}catch(e){m.textContent='Select the text below and copy it.';}}"
        "if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t.value).then(ok,fb);}"
        "else{fb();}});})();</script></section>"
    )


def _body(key, selection, topic_names) -> str:
    if key == "foryou":
        return _foryou(selection, topic_names)
    sums = selection.get("summaries", {})

    flag_map = selection.get("flags", {})

    def project(r):
        return _project(r, sums, flag_map)

    if key == "index":
        return "".join(_section(n, selection["topics"].get(n, []), project) for n in topic_names)
    if key == "discover":
        return (_section("Top new and rising projects", selection["discover"], project)
                + _section("Top Show HN posts", selection["hn"], _hn)
                + _section("Off the beaten path", selection["off_path"], project))
    if key == "trending":
        return ("<p>GitHub's own Trending list: the projects gaining the most stars this week, including "
                "older ones. Each shows its total stars and the stars it gained this week.</p>"
                + _section("Trending on GitHub this week", selection.get("trending", []), project))
    if key == "topweek":
        week_flags = {n: drop_very_new(f) for n, f in flag_map.items()}

        def week_project(r):
            return _project(r, sums, week_flags)

        return ("<p>The newest big hits: projects created in the last 7 days, ranked by stars. "
                "AI and non-AI projects are mixed together.</p>"
                + _section("Top new projects of the week", selection.get("top_week", []), week_project))
    return _section("New and rising AI projects", selection["ai"], project)


def _shell(title, heading, body, updated, warnings, root, nav) -> str:
    banner = "".join(f'<div class="warn" role="alert">⚠ {escape(w)}</div>' for w in warnings)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{escape(title)} · GitHub Radar</title>
<meta name="theme-color" content="#0d1117">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Radar">
<link rel="manifest" href="{root}manifest.webmanifest">
<link rel="apple-touch-icon" href="{root}apple-touch-icon.png">
<link rel="icon" href="{root}icon-192.png">
<style>{CSS}</style>
</head>
<body>
<header>
<h1>{escape(heading)}</h1>
<p class="updated">Last updated: {escape(str(updated))}</p>
<nav>{nav}</nav>
{banner}
</header>
<main>
{body}
</main>
<footer>Star counts are from Monday morning and keep changing. Estimates only: "rising" means created in the last 30 days, ranked by stars. A \u26a0 badge is a prompt to look closer, not a verdict.</footer>
<script>if ("serviceWorker" in navigator) {{ navigator.serviceWorker.register("{root}sw.js").catch(function () {{}}); }}</script>
</body>
</html>
"""


def render_page(key, selection, topic_names, updated, warnings, root="") -> str:
    title = dict(PAGES)[key]
    links = [f'<a href="{k}.html"' + (' aria-current="page"' if k == key else "") + f">{escape(t)}</a>"
             for k, t in PAGES]
    links.append(f'<a href="{root}jargon.html">Jargon</a>')
    if root:
        links.append(f'<a href="{root}index.html">Latest</a>')
    links.append(f'<a href="{root}archive/index.html">Archive</a>')
    return _shell(title, title, _body(key, selection, topic_names), updated, warnings, root, "".join(links))


def render_jargon(updated) -> str:
    body = ("<p>Short, plain-English meanings for words you will see on the other pages. "
            "Under each project, \"In plain words\" is a short summary written by an AI (it can occasionally be wrong). "
            "When it is not available, you see \"What it is\" instead: a simple automatic guess.</p><dl>"
            + "".join(f"<dt>{escape(t)}</dt><dd>{escape(d)}</dd>" for t, d in GLOSSARY) + "</dl>")
    nav = "".join(f'<a href="{k}.html">{escape(t)}</a>' for k, t in PAGES) + '<a href="jargon.html" aria-current="page">Jargon</a>'
    return _shell("Jargon", "Jargon, explained", f"<section>{body}</section>", updated, [], "", nav)


def _png(size: int) -> bytes:
    bg, fg = (13, 17, 23), (63, 185, 80)
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            d = math.hypot(x - size / 2, y - size / 2) / size
            on = abs(d - 0.38) < 0.025 or abs(d - 0.22) < 0.025 or d < 0.06
            row += bytes(fg if on else bg)
        rows.append(bytes(row))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


def _write_archive_index(out: Path, updated) -> None:
    dirs = sorted((d.name for d in (out / "archive").iterdir() if d.is_dir() and _DATE_DIR.match(d.name)),
                  reverse=True)
    items = "".join(f'<li class="item"><a class="name" href="{d}/index.html">{d}</a></li>' for d in dirs)
    body = f'<ul class="list">{items}</ul>' if items else f'<p class="empty">{EMPTY}</p>'
    nav = "".join(f'<a href="../{k}.html">{escape(t)}</a>' for k, t in PAGES) + '<a href="../jargon.html">Jargon</a>'
    (out / "archive" / "index.html").write_text(
        _shell("Archive", "Past weeks", body, updated, [], "../", nav), encoding="utf-8")


def write_site(out_dir, selection, topic_names, today: date, warnings) -> None:
    out = Path(out_dir)
    stamp = today.isoformat()
    archive = out / "archive" / stamp
    archive.mkdir(parents=True, exist_ok=True)
    for key, _ in PAGES:
        (out / f"{key}.html").write_text(
            render_page(key, selection, topic_names, stamp, warnings), encoding="utf-8")
        (archive / f"{key}.html").write_text(
            render_page(key, selection, topic_names, stamp, warnings, root="../../"), encoding="utf-8")
    (out / "jargon.html").write_text(render_jargon(stamp), encoding="utf-8")
    manifest = {
        "name": "GitHub Discovery Radar", "short_name": "Radar", "start_url": "./", "scope": "./",
        "display": "standalone", "background_color": "#0d1117", "theme_color": "#0d1117",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}],
    }
    (out / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out / "sw.js").write_text(SW % {"date": stamp}, encoding="utf-8")
    for name, size in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
        (out / name).write_bytes(_png(size))
    (out / ".nojekyll").write_text("", encoding="utf-8")
    _write_archive_index(out, stamp)
