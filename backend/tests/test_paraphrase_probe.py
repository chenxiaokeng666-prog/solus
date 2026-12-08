import asyncio, json
from solus import dream
from solus.store import Store
from test_appapi import make, req, run


def _chat(reply):
    async def chat(msgs):
        return reply
    return chat


def test_probe_hits_and_misses(tmp_path):
    st = Store(str(tmp_path))
    st.remember("fact", "owner is allergic to peanuts")
    st.remember("fact", "owner banks with HDFC")
    async def chat(msgs):          # answer in the order the facts were listed
        qs = ["which nuts make him sick, allergic?" if "peanuts" in ln
              else "where is his account" for ln in msgs[0]["content"].split("\n")[1:]]
        return json.dumps(qs)
    out = asyncio.run(dream.paraphrase_probe(st, chat, 8, 0.9))
    assert out["ran"] and out["tested"] == 2
    assert out["hits"] == 1 and out["revisit"] is True      # one miss: rate .5 < .9
    assert json.loads(st.kv_get("paraphrase_probe"))["tested"] == 2


def test_probe_edges(tmp_path):
    st = Store(str(tmp_path))
    assert asyncio.run(dream.paraphrase_probe(st, _chat("[]")))["why"] == "no_facts"
    st.remember("fact", "owner likes jazz music")
    assert asyncio.run(dream.paraphrase_probe(st, _chat("garbage")))["why"] == "no_questions"
    assert asyncio.run(dream.paraphrase_probe(st, _chat('{"a":1}')))["ran"] is False
    async def boom(m):
        raise RuntimeError("x")
    assert asyncio.run(dream.paraphrase_probe(st, boom))["why"].startswith("model_error")
    assert dream.parse_probe('["a", 3, null]', 5) == ["a", "", ""]


def test_probe_api(tmp_path):
    async def go():
        api, _ = make(tmp_path)
        await api.start()
        s, r = await req(api, "GET", "/v1/memory/probe")
        assert s == 200 and json.loads(r)["last"] == {}
        api.store.kv_set("paraphrase_probe", json.dumps({"rate": 0.5}))
        assert json.loads((await req(api, "GET", "/v1/memory/probe"))[1])["last"]["rate"] == 0.5
    run(go())
