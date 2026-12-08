import pytest
from solus.config import Config, Provider, load
from solus import dream, memfiles
from solus.store import Store


def _c():
    return Config(telegram_token_env="T", allowed_users=[1],
                  providers=[Provider(name="p", base_url="https://x",
                                      api_key_env="K", model="m")])


def test_defaults_and_validation(tmp_path):
    c = _c()
    assert (c.roll_every, c.summary_cap, c.recall_limit) == (30, 2500, 8)
    c.summary_cap = 10
    with pytest.raises(ValueError, match="summary_cap"):
        c.validate()


def test_apply_tuning_reaches_modules(tmp_path):
    c = _c()
    c.dream_max_add, c.memfile_versions, c.constraints_max, c.recall_limit = 2, 3, 2, 1
    c.apply_tuning()
    try:
        assert dream.MAX_ADD == 2 and memfiles.KEEP_VERSIONS == 3
        st = Store(str(tmp_path))
        st.constraint_add("a"); st.constraint_add("b")
        with pytest.raises(ValueError):
            st.constraint_add("c")
        st.remember("fact", "tea is good"); st.remember("fact", "tea is hot")
        assert len(st.recall("tea")) == 1
    finally:
        _c().apply_tuning()


def test_yaml_section(tmp_path):
    p = tmp_path / "config.yaml"
    BASE = "services:\n  app_api: true\ntelegram_token_env: T\nallowed_users: [1]\nproviders:\n  - name: p\n    base_url: https://x\n    api_key_env: K\n    model: m\n"
    p.write_text(BASE + "memory:\n  roll_every: 7\n  recall_limit: 3\n")
    c = load(str(p))
    assert c.roll_every == 7 and c.recall_limit == 3 and c.summary_cap == 2500
    p.write_text(BASE + "memory:\n")           # empty section is fine
    assert load(str(p)).roll_every == 30


def test_nightly_due_rules(tmp_path):
    from test_core import make_app
    app, srv = make_app(tmp_path, [])
    app.cfg.nightly_hour = 3
    assert app._nightly_due(3, "d1") and not app._nightly_due(2, "d1")
    assert app._nightly_due(14, "d1")                 # missed night catches up
    app.cfg.nightly_catch_up = False
    assert not app._nightly_due(14, "d1") and app._nightly_due(3, "d1")
    app.cfg.nightly_catch_up = True
    app.store.kv_set("last_prune", "d1")
    assert not app._nightly_due(3, "d1") and app._nightly_due(3, "d2")
    app.cfg.nightly_hour = -1
    assert not app._nightly_due(3, "d3")              # off
    srv.stop()
