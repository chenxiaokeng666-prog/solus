"""A chat turn parked on an approval card must outlive the turn timeout:
the card's own 10-minute clock governs, and stale cards never replay."""
import asyncio
from test_core import make_app, run


def _parked_turn(app, marker):
    async def stub(text, photo_id, reply_to, _queue=True):
        granted = await app._ask_request("create the daily stretch schedule")
        app.tg.sent.append(("text", marker.format(granted)))
    return stub


def test_parked_turn_survives_front_timeout(tmp_path):
    app, srv = make_app(tmp_path, {"front": [], "worker": []})
    app.cfg.front_timeout = 1
    app._front_turn_inner = _parked_turn(app, "granted={}")

    async def go():
        turn = asyncio.ensure_future(
            app._front_turn_body("remind me to stretch daily", None, 7))
        for _ in range(200):                       # wait for the card
            if any("Okay to run this" in b or "schedule" in b
                   for k, b in app.tg.sent if k == "text"):
                break
            await asyncio.sleep(0.05)
        rid = app._REQ_BASE + app._req_seq
        assert rid in app.pending_approvals
        await asyncio.sleep(1.5)                   # past the old turn cap
        assert rid in app.pending_approvals        # card still answerable
        await app.handle({"callback_id": "cb1", "data": f"ap:{rid}",
                          "message_id": 99})
        await asyncio.wait_for(turn, timeout=10)
    run(go())
    texts = [b for k, b in app.tg.sent if k == "text"]
    assert any("granted=True" in t for t in texts)
    assert not any("way too long" in t for t in texts)
    assert app._approval_awaiters == set()
    srv.stop()


def test_unparked_turn_still_times_out(tmp_path):
    app, srv = make_app(tmp_path, {"front": [], "worker": []})
    app.cfg.front_timeout = 1

    async def stub(text, photo_id, reply_to, _queue=True):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            app.tg.sent.append(("text", "stub-cancelled"))
            raise
    app._front_turn_inner = stub

    async def go():
        await app._front_turn_body("think about this for a while", None, 7)
    run(asyncio.wait_for(go(), timeout=15))
    texts = [b for k, b in app.tg.sent if k == "text"]
    assert any("way too long" in t for t in texts)
    assert any("stub-cancelled" in t for t in texts)
    srv.stop()


def test_card_timeout_closes_without_turn_kill(tmp_path):
    app, srv = make_app(tmp_path, {"front": [], "worker": []})
    app.cfg.front_timeout = 2

    async def stub(text, photo_id, reply_to, _queue=True):
        import solus.agent as ag
        orig = ag.asyncio.wait_for
        # shrink the card's 600s clock for the test
        ag.asyncio.wait_for = lambda aw, timeout: orig(aw, timeout=0.3)
        try:
            granted = await app._ask_request("create the schedule")
        finally:
            ag.asyncio.wait_for = orig
        app.tg.sent.append(("text", f"granted={granted}"))
    app._front_turn_inner = stub

    async def go():
        await app._front_turn_body("remind me daily", None, 7)
    run(asyncio.wait_for(go(), timeout=15))
    texts = [b for k, b in app.tg.sent if k == "text"]
    assert any("granted=False" in t for t in texts)
    assert not any("way too long" in t for t in texts)
    assert app.pending_approvals == {}
    srv.stop()
