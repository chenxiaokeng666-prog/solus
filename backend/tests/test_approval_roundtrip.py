"""POST /v1/approval answers a phone-gate card whose id has a double dash
("ap--<n>": the pending key is negative) and the waiting task resumes."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))


def test_phone_gate_card_round_trips_through_the_api():
    from evals.env import Env

    async def go():
        env = Env()
        app = env.build([])
        await env.start()
        t = asyncio.create_task(app._phone_approve('Tap "Send"', "external"))
        card = await env.wait_for(lambda: env.approvals(), "a phone card")
        aid = card[-1]["approval"]["id"]
        assert aid.startswith("ap--"), aid
        s, b = await env.call("POST", "/v1/approval",
                              {"id": aid, "decision": "yes"})
        assert s == 200, (s, b)
        assert await asyncio.wait_for(t, 5) is True     # the gate resumed
        # a second answer to the same card is refused, not replayed
        s, _ = await env.call("POST", "/v1/approval",
                              {"id": aid, "decision": "yes"})
        assert s in (404, 409), s
        # and a deny on a fresh card releases it as refused
        t2 = asyncio.create_task(app._phone_approve('Tap "Pay"', "external"))
        card = await env.wait_for(lambda: env.approvals()[1:], "second card")
        s, _ = await env.call("POST", "/v1/approval",
                              {"id": card[-1]["approval"]["id"],
                               "decision": "no"})
        assert s == 200
        assert await asyncio.wait_for(t2, 5) is False
    asyncio.run(go())
