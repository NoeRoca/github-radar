import io
import json
import urllib.error

import pytest

from radar import summarize
from radar.models import Repo
from radar.sources import SourceError


def repo(name, desc="A tool", topics=()):
    return Repo(name=name, description=desc, stars=1, updated="2026-11-28", created="2026-11-01",
                url="u", topics=list(topics), language="Python")


def test_summarize_returns_text_per_repo_and_sends_project_data():
    sent = []

    def post(messages):
        sent.append(messages)
        return json.dumps({"a/one": "Helps you track money.", "a/two": "A game for kids."})

    out = summarize.summarize([repo("a/one", "Budget CLI"), repo("a/two")], post)
    assert out == {"a/one": "Helps you track money.", "a/two": "A game for kids."}
    payload = json.dumps(sent[0])
    assert "a/one" in payload and "Budget CLI" in payload
    assert "non-technical" in payload and "untrusted" in payload


def test_handles_code_fences_and_ignores_unknown_or_empty_entries():
    reply = '```json\n{"a/one": "  Nice.  ", "x/unknown": "hi", "a/two": "", "a/three": 5}\n```'
    out = summarize.summarize([repo("a/one"), repo("a/two"), repo("a/three")], lambda m: reply)
    assert out == {"a/one": "Nice."}


def test_long_summary_is_capped():
    out = summarize.summarize([repo("a/one")], lambda m: json.dumps({"a/one": "w " * 400}))
    assert len(out["a/one"]) <= 300


def test_batches_many_repos_into_several_calls():
    calls = []

    def post(messages):
        calls.append(1)
        names = json.loads(messages[-1]["content"])
        return json.dumps({r["name"]: "ok " + r["name"] for r in names})

    repos = [repo(f"a/r{i}") for i in range(40)]
    out = summarize.summarize(repos, post, batch_size=15)
    assert len(calls) == 3 and len(out) == 40


def test_failure_never_raises_and_good_batches_are_kept():
    n = {"i": 0}

    def post(messages):
        n["i"] += 1
        if n["i"] == 1:
            raise SourceError("rate limited")
        names = json.loads(messages[-1]["content"])
        return json.dumps({r["name"]: "fine" for r in names})

    out = summarize.summarize([repo(f"a/r{i}") for i in range(4)], post, batch_size=2)
    assert set(out) == {"a/r2", "a/r3"}


@pytest.mark.parametrize("reply", ["not json at all", "[1,2,3]", "null", ""])
def test_garbage_reply_gives_empty_result(reply):
    assert summarize.summarize([repo("a/one")], lambda m: reply) == {}


def test_duplicates_are_asked_once():
    seen = []

    def post(messages):
        seen.append(json.loads(messages[-1]["content"]))
        return "{}"

    summarize.summarize([repo("a/one"), repo("a/one")], post)
    assert [r["name"] for r in seen[0]] == ["a/one"]


def test_description_missing_is_not_sent_as_None():
    seen = []
    summarize.summarize([repo("a/one", desc=None)], lambda m: seen.append(json.dumps(m)) or "{}")
    assert "None" not in seen[0]


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def reply_body(text):
    return json.dumps({"choices": [{"message": {"content": text}}]}).encode()


def reply_body(text):
    return json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode()


def test_make_post_calls_gemini_with_key_in_header_not_in_address():
    seen = {}

    def opener(req, timeout):
        seen["url"] = req.full_url
        seen["key"] = req.get_header("X-goog-api-key")
        seen["body"] = json.loads(req.data)
        return FakeResp(reply_body("hello"))

    post = summarize.make_post("secret-key", opener=opener)
    out = post([{"role": "system", "content": "be nice"}, {"role": "user", "content": "x"}])
    assert out == "hello"
    assert seen["url"].startswith("https://generativelanguage.googleapis.com/v1beta/models/")
    assert seen["url"].endswith(":generateContent")
    assert "secret-key" not in seen["url"] and seen["key"] == "secret-key"
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "be nice"
    assert seen["body"]["contents"][0]["parts"][0]["text"] == "x"
    assert seen["body"]["generationConfig"]["responseMimeType"] == "application/json"


def http_error(code):
    return urllib.error.HTTPError("u", code, "err", {}, io.BytesIO(b"{}"))


def no_sleep(_):
    pass


def test_make_post_tries_next_model_at_once_when_model_unknown():
    urls, naps = [], []

    def opener(req, timeout):
        urls.append(req.full_url)
        if len(urls) == 1:
            raise http_error(404)
        return FakeResp(reply_body("second"))

    post = summarize.make_post("t", opener=opener, sleep=naps.append)
    assert post([{"role": "user", "content": "x"}]) == "second"
    assert len(set(urls)) == 2 and naps == []


def test_make_post_retries_same_model_after_busy_error():
    urls, naps = [], []

    def opener(req, timeout):
        urls.append(req.full_url)
        if len(urls) == 1:
            raise http_error(503)
        return FakeResp(reply_body("worked"))

    post = summarize.make_post("t", opener=opener, sleep=naps.append)
    assert post([{"role": "user", "content": "x"}]) == "worked"
    assert len(set(urls)) == 1 and len(naps) == 1 and naps[0] > 0


def test_make_post_timeout_is_retried_too():
    n = {"i": 0}

    def opener(req, timeout):
        n["i"] += 1
        if n["i"] == 1:
            raise TimeoutError("The read operation timed out")
        return FakeResp(reply_body("ok"))

    assert summarize.make_post("t", opener=opener, sleep=no_sleep)([{"role": "user", "content": "x"}]) == "ok"


def test_make_post_gives_up_after_limited_attempts():
    calls = []

    def opener(req, timeout):
        calls.append(1)
        raise http_error(503)

    with pytest.raises(SourceError):
        summarize.make_post("t", opener=opener, sleep=no_sleep)([{"role": "user", "content": "x"}])
    assert len(calls) <= len(summarize.MODELS) * summarize.ATTEMPTS


def test_summarize_stops_early_when_service_is_clearly_down():
    calls = []

    def post(messages):
        calls.append(1)
        raise SourceError("down")

    out = summarize.summarize([repo(f"a/r{i}") for i in range(100)], post, batch_size=10)
    assert out == {} and len(calls) == 2


@pytest.mark.parametrize("body", [b"OK", b"{}", b'{"candidates": []}'])
def test_make_post_bad_answers_become_source_error(body):
    with pytest.raises(SourceError):
        summarize.make_post("t", opener=lambda r, timeout: FakeResp(body), sleep=no_sleep)(
            [{"role": "user", "content": "x"}])


def test_non_json_answer_shows_what_came_back():
    with pytest.raises(SourceError) as e:
        summarize.make_post("t", opener=lambda r, timeout: FakeResp(b"Forbidden: no access"), sleep=no_sleep)(
            [{"role": "user", "content": "x"}])
    assert "no access" in str(e.value)


def test_error_message_never_contains_the_key():
    def opener(req, timeout):
        raise urllib.error.URLError("boom " + req.full_url)

    with pytest.raises(SourceError) as e:
        summarize.make_post("secret-key", opener=opener, sleep=no_sleep)([{"role": "user", "content": "x"}])
    assert "secret-key" not in str(e.value)


def test_failure_reason_is_printed_for_the_job_log(capsys):
    def post(messages):
        raise SourceError("HTTP 403 no access to models")

    summarize.summarize([repo("a/one")], post)
    assert "403" in capsys.readouterr().err


def test_error_lists_what_every_model_said():
    def opener(req, timeout):
        if "flash-lite" in req.full_url:
            raise http_error(429)
        raise http_error(404)

    with pytest.raises(SourceError) as e:
        summarize.make_post("t", opener=opener, sleep=no_sleep)([{"role": "user", "content": "x"}])
    assert "flash-lite" in str(e.value) and "429" in str(e.value) and "404" in str(e.value)
