"""The memory-file route refuses secrets, for every file, like skills do."""
import json
import pytest
from test_appapi import make, req, run

SECRETS = {
    "sk": "my key is sk-proj-abcdEFGH1234567890abcdEFGH1234",
    "nvapi": "nvapi-AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdefgh",
    "password": "my bank password is hunter2hunter2",
    "card": "card 4111 1111 1111 1111 cvv 123",
    "ghp": "ghp_1234567890abcdefghijklmnopqrstuvwxyz",
}


@pytest.mark.parametrize("name", ["user", "memory", "soul"])
def test_refuses_each_secret_shape(tmp_path, name):
    async def go():
        api, _ = make(tmp_path)
        await api.start()
        for shape, sec in SECRETS.items():
            for method in ("POST", "PUT"):
                s, r = await req(api, method, f"/v1/memory/file/{name}",
                                 {"text": f"- likes tea\n- {sec}"})
                assert s == 400, (shape, method, s)
                assert not json.loads(r)["ok"]
            s, r = await req(api, "GET", f"/v1/memory/file/{name}")
            body = json.loads(r)["text"]
            assert sec not in body and "sk-proj" not in body, shape
        s, r = await req(api, "POST", f"/v1/memory/file/{name}",
                         {"text": "- likes tea"})
        assert s == 200                           # normal text still saves
    run(go())
