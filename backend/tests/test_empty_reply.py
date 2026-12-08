"""A model that answers with nothing, or only {} / [] / null, never sends
that to the owner (bug: literal "{}" after a failed phone_ping)."""

import asyncio
import json

import pytest

from solus.llm import is_void_text
from test_core import make_app, run


@pytest.mark.parametrize("t", [
    "", "  ", "\n", "{}", " { } ", "[]", "null", "NULL", "undefined",
    "```json\n{}\n```", '"{}"', "{}.", None])
def test_void_texts(t):
    assert is_void_text(t)


@pytest.mark.parametrize("t", [
    "ok", "None of them worked.", '{"a": 1}', "[1]", "Done.", "no",
    "The result is {}", "null pointer fixed"])
def test_real_texts_are_not_void(t):
    assert not is_void_text(t)


def _texts(app):
    return [b for k, b in app.tg.sent if k == "text"]


def test_front_bare_braces_never_reach_owner(tmp_path):
    # the model answers "{}" twice (retry also empty), then the guard speaks
    script = {"front": [{"content": "{}"}, {"content": "{}"},
                        {"content": "{}"}, {"content": "{}"}], "worker": []}
    app, srv = make_app(tmp_path, script)
    run(asyncio.wait_for(app.handle({"text": "ping my phone",
                                     "message_id": 1}), 30))
    srv.stop()
    texts = _texts(app)
    assert texts, "owner must get something"
    assert all(not is_void_text(t) for t in texts), texts
    assert not any(t.strip() in ("{}", "[]", "null") for t in texts)


def test_front_retries_once_then_answers(tmp_path):
    script = {"front": [{"content": "{}"}, {"content": "Phone is offline."}],
              "worker": []}
    app, srv = make_app(tmp_path, script)
    run(asyncio.wait_for(app.handle({"text": "is my phone on?",
                                     "message_id": 1}), 30))
    srv.stop()
    assert "Phone is offline." in _texts(app)
    assert not any(is_void_text(t) for t in _texts(app))


def test_front_whitespace_reply_is_not_sent(tmp_path):
    script = {"front": [{"content": "   "}] * 4, "worker": []}
    app, srv = make_app(tmp_path, script)
    run(asyncio.wait_for(app.handle({"text": "hello there",
                                     "message_id": 1}), 30))
    srv.stop()
    assert all(not is_void_text(t) for t in _texts(app))
    assert _texts(app)


def test_worker_bare_braces_final_is_not_delivered(tmp_path):
    app, srv = make_app(tmp_path, {"front": [], "worker": []})
    tid = app.store.task_create("Ping phone", "ping the phone")
    app.store.task_finish(tid, "done", "{}", [])
    sent = []

    async def send(t, reply_to=None, buttons=None):
        sent.append(t)
        return 1
    app.tg.send = send
    run(app._deliver({"task_id": tid, "ok": True, "text": "{}", "files": []}))
    srv.stop()
    assert not any(is_void_text(t) for t in sent), sent
    assert app.store.kv_get(f"empty_bounce:{tid}") == "1"   # re-run once


def test_worker_bare_braces_twice_says_couldnt_finish(tmp_path):
    app, srv = make_app(tmp_path, {"front": [], "worker": []})
    tid = app.store.task_create("Ping phone", "ping the phone")
    app.store.task_finish(tid, "done", "[]", [])
    app.store.kv_set(f"empty_bounce:{tid}", "1")
    sent = []

    async def send(t, reply_to=None, buttons=None):
        sent.append(t)
        return 1
    app.tg.send = send
    run(app._deliver({"task_id": tid, "ok": True, "text": "[]", "files": []}))
    srv.stop()
    assert sent and "Couldn't finish" in sent[0]
    assert not any(is_void_text(t) for t in sent)


def test_empty_marker_text_is_void():
    for t in ("(empty)", " (Empty). ", "(no reply)", "{}", ""):
        assert is_void_text(t), t
    assert not is_void_text("Empty the dishwasher at 6")
