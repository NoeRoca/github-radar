"""Plain-English helpers: a 'what kind of thing is this' label and a glossary."""
import re

from .classify import is_ai

# Order matters: the first rule that matches wins.
_RULES = [
    ("A connector that lets AI assistants use other tools", ["mcp", "model context protocol"]),
    ("A browser add-on (extra feature for your web browser)",
     ["browser extension", "browser-extension", "chrome extension", "chrome-extension", "firefox addon",
      "firefox-addon", "firefox extension", "extension", "userscript"]),
    ("An automated bot (a program that acts on its own, often inside chat apps)",
     ["discord bot", "discord-bot", "telegram bot", "telegram-bot", "slack bot", "slack-bot", "bot"]),
    ("A phone app", ["ios", "android", "iphone", "flutter", "react-native", "react native", "mobile app",
                     "mobile"]),
    ("A tool you use by typing commands (no buttons or windows)",
     ["cli", "command-line", "command line", "terminal", "tui"]),
    ("A desktop app for your computer", ["desktop app", "desktop", "electron", "tauri", "macos", "menubar"]),
    ("An app you run on your own computer or server instead of a company's", ["self-hosted", "selfhosted",
                                                                               "self hosted"]),
    ("A game", ["game", "gamedev", "game-dev"]),
    ("A website or web app you open in your browser", ["web app", "webapp", "web-app", "website", "pwa",
                                                      "dashboard"]),
    ("A starting template that developers copy to begin a project", ["template", "boilerplate", "starter"]),
    ("A curated list of links", ["awesome", "awesome-list", "curated list"]),
    ("A building block for developers (not an app you use directly)",
     ["library", "sdk", "framework", "package", "api", "wrapper"]),
]
_COMPILED = [
    (label, re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(k) for k in kws) + r")(?![a-z0-9])"))
    for label, kws in _RULES
]
_LANGUAGE = {
    "Jupyter Notebook": "A notebook mixing code and notes (often for data work or learning)",
    "Shell": "A script that automates tasks on your computer",
    "HTML": "A website or web page",
    "CSS": "A website design or style",
    "Swift": "Probably an iPhone, iPad or Mac app",
    "Kotlin": "Probably an Android app",
    "Dart": "Probably a phone app",
}
GENERIC = "A software project (its text does not say what kind)"


def kind_label(repo) -> str:
    text = " ".join([*repo.topics, repo.description or ""]).lower()
    for label, pattern in _COMPILED:
        if pattern.search(text):
            return label
    if is_ai(repo):
        return "An AI-powered tool or helper"
    return _LANGUAGE.get(repo.language or "", GENERIC)


GLOSSARY = [
    ("Repository", "A project's home on GitHub: its files, its history and its page. People often say \"repo\"."),
    ("Warning badges", "A \u26a0 note under a project when something looks unusual: a very high number of copies (forks) compared with stars, a project created in the last 14 days, or wording like \"unofficial\" or \"VIP\". It is a reason to look closer, not proof of a problem."),
    ("Trending", "GitHub\u2019s own list of projects that gained the most stars recently. Unlike \"Top of the week\", it also includes older projects that suddenly became popular. \"+1,200 stars this week\" is how many new stars it got."),
    ("Stars", "Like bookmarks or likes. More stars usually means more people find the project interesting."),
    ("Open source", "The code is public and free to look at, and usually free to use and copy."),
    ("Rising", "On this page, a project created in the last 30 days, ranked by stars. It is an estimate of buzz, not proof of quality."),
    ("Off the beaten path", "Small, young projects (20 to 200 stars) that were still being worked on this week. Hidden gems, if you are lucky."),
    ("Show HN", "A post on Hacker News (a popular tech news site) where someone shows off something they built."),
    ("Last updated", "The last time the project's creators changed something. Old dates can mean the project is abandoned."),
    ("Library", "A ready-made piece of code that developers plug into their own software. Not something you would use directly."),
    ("Framework", "A bigger ready-made base that developers build whole apps on top of."),
    ("SDK", "A toolkit that helps developers connect their software to a specific service."),
    ("API", "A doorway that lets one program talk to another, for example to ask a service for data."),
    ("CLI", "Command-line tool: a program you use by typing short commands instead of clicking buttons."),
    ("Self-hosted", "You run the app yourself, on your own computer or server, instead of using a company's website. You keep your data."),
    ("Plugin / extension", "A small add-on that gives an existing app (like your browser) extra abilities."),
    ("Template / boilerplate", "A ready-made starting point that developers copy so they do not begin from zero."),
    ("Automation", "Getting the computer to do repetitive tasks for you, automatically."),
    ("Workflow", "A chain of steps that run one after another, often set up once and then left to run."),
    ("Scraper", "A program that automatically collects information from websites."),
    ("Docker", "A way to package an app with everything it needs so it runs the same on any computer."),
    ("LLM", "Large language model: the kind of AI behind ChatGPT and Claude. It reads and writes text."),
    ("AI agent", "An AI that does not just answer questions but takes actions for you, such as browsing, writing files or booking things."),
    ("RAG", "A way to let an AI answer using your own documents, by looking things up first."),
    ("MCP", "A standard way to plug tools and data (your calendar, files...) into AI assistants."),
    ("Chatbot", "A program you talk to in everyday language."),
    ("Prompt", "The instruction or question you type to an AI."),
]
