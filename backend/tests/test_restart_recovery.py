"""A message the app was told 202 for survives a kill before its turn."""
import asyncio
import json

from solus.store import Store
from test_appapi import make, req, run


def test_accepted_message_is_pending_before_the_ack(tmp_path):
    async def go():
        api, got = make(tmp_path, on_message=lambda item: None)
        await api.start()
        s, r = await req(api, "POST", "/v1/message", {"text": "book the 7am train"})
        assert s == 202
        # simulate the kill right here: a brand-new process reads the db
        st2 = Store(str(tmp_path))
        pend = json.loads(st2.kv_get("pending_msgs", "{}"))
        assert list(pend.values()) == ["book the 7am train"]
        await api.stop()
    run(go())


def test_slash_commands_and_bad_input_are_not_pending(tmp_path):
    async def go():
        api, _ = make(tmp_path, on_message=lambda item: None)
        await api.start()
        assert (await req(api, "POST", "/v1/message", {"text": "/status"}))[0] == 202
        assert (await req(api, "POST", "/v1/message", {"text": ""}))[0] == 400
        assert (await req(api, "POST", "/v1/message", {"text": "x" * 100001}))[0] == 400
        await api.stop()
        pend = json.loads(Store(str(tmp_path)).kv_get("pending_msgs", "{}"))
        assert pend == {}
    run(go())


def test_long_unicode_text_is_cut_and_many_messages_all_kept(tmp_path):
    async def go():
        api, _ = make(tmp_path, on_message=lambda item: None)
        await api.start()
        await req(api, "POST", "/v1/message", {"text": "é" * 5000})
        for i in range(30):
            await req(api, "POST", "/v1/message", {"text": f"m{i}"})
            await asyncio.sleep(0.002)
        await api.stop()
        pend = json.loads(Store(str(tmp_path)).kv_get("pending_msgs", "{}"))
        assert len(pend) == 31
        assert max(len(v) for v in pend.values()) == 300
    run(go())


def test_boot_announces_the_dropped_message_and_offers_it(tmp_path):
    from test_core import make_app
    app, srv = make_app(tmp_path, [])
    app.store.kv_set("pending_msgs", json.dumps({"-1": "book the 7am train"}))
    run(app._boot_recovery())
    said = [b for k, b in app.tg.sent if k == "text"]
    assert any("book the 7am train" in t for t in said)
    assert json.loads(app.store.kv_get("pending_msgs", "{}")) == {}
    assert json.loads(app.store.kv_get("text_offer"))["text"] == "book the 7am train"
    # a second boot says nothing more
    n = len(app.tg.sent)
    run(app._boot_recovery())
    assert len(app.tg.sent) == n
    srv.stop()


def test_corrupt_pending_value_does_not_crash_boot(tmp_path):
    from test_core import make_app
    app, srv = make_app(tmp_path, [])
    app.store.kv_set("pending_msgs", "{not json")
    run(app._boot_recovery())
    srv.stop()
