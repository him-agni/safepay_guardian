"""The hosted public demo: no keys allowed, a workspace per visitor, idle clean-up, and serving the frontend."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import demo
from app.main import create_app
from app.paypal import FakePayPal
from app.workspaces import COOKIE, EVICT_WHEN_FULL_AFTER_SECONDS, WorkspaceManager

from .conftest import FixedAssessor, make_settings


def demo_settings(tmp_path, **overrides):
    values = {"public_demo": True, "workspace_dir": str(tmp_path / "workspaces"), "ai_provider": "none", **overrides}
    return make_settings(tmp_path, **values)


def demo_app(tmp_path, risk=None, **overrides):
    return create_app(demo_settings(tmp_path, **overrides), gateway=FakePayPal(), assessor=risk or FixedAssessor("high"))


def pay(client, payee="Officer Collins", amount="500.00"):
    resp = client.post("/payments", json={"payee_name": payee, "amount": amount})
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------------------------------------------------------------- no keys on a public server

@pytest.mark.parametrize("override", [
    {"paypal_mode": "sandbox"},
    {"ai_provider": "gemini"},
    {"paypal_client_id": "abc"},
    {"paypal_client_secret": "abc"},
    {"sandbox_card_number": "4111111111111111"},
    {"gemini_api_key": "abc"},
])
def test_public_demo_refuses_keys_and_live_services(tmp_path, override):
    with pytest.raises(ValidationError, match="PUBLIC_DEMO refuses"):
        demo_settings(tmp_path, **override)


def test_public_demo_allows_fake_paypal_with_stored_ai_replies(tmp_path):
    settings = demo_settings(tmp_path, ai_provider="replay", ai_cache_dir="demo/ai-cache")
    assert settings.public_demo and settings.sandbox_only


# ---------------------------------------------------------------- one workspace per visitor

def test_visitors_never_see_each_others_payments(tmp_path):
    app = demo_app(tmp_path)
    with TestClient(app) as alice, TestClient(app) as bob:
        held = pay(alice)
        assert held["status"] == "HELD"
        assert held["id"] in [p["id"] for p in alice.get("/payments").json()["payments"]]
        assert held["id"] not in [p["id"] for p in bob.get("/payments").json()["payments"]]
        # Bob cannot read or decide Alice's payment, even knowing its id.
        assert bob.get(f"/payments/{held['id']}").status_code == 404
        assert bob.post(f"/payments/{held['id']}/approve").status_code == 404
        assert alice.get(f"/payments/{held['id']}").json()["status"] == "HELD"
        assert len(app.state.workspaces) == 2


def test_each_workspace_starts_with_margarets_history(tmp_path):
    with TestClient(demo_app(tmp_path)) as client:
        rows = client.get("/payments").json()["payments"]
        assert len(rows) == len(demo.SEED_PAYMENTS) and all(r["is_seed"] for r in rows)


def test_cookie_is_http_only_and_reused(tmp_path):
    app = demo_app(tmp_path)
    with TestClient(app) as client:
        first = client.get("/payments")
        assert COOKIE in first.cookies
        assert "httponly" in first.headers["set-cookie"].lower()
        assert "samesite=lax" in first.headers["set-cookie"].lower()
        second = client.get("/payments")
        assert "set-cookie" not in second.headers  # the same workspace, no new id
        assert len(app.state.workspaces) == 1


def test_a_forged_or_unknown_cookie_gets_a_fresh_workspace(tmp_path):
    app = demo_app(tmp_path)
    with TestClient(app) as alice:
        held = pay(alice)
        stolen_token = alice.cookies[COOKIE].split(".")[0]
        for forged in (f"{stolen_token}.{'0' * 24}", "../../etc", "x" * 49):
            with TestClient(app, cookies={COOKIE: forged}) as mallory:
                resp = mallory.get(f"/payments/{held['id']}")
                assert resp.status_code == 404
                assert resp.cookies.get(COOKIE) not in (None, forged)


def test_api_is_also_served_under_api_prefix_with_the_frontend(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><title>SafePay</title>", encoding="utf-8")
    with TestClient(demo_app(tmp_path, frontend_dist=str(dist))) as client:
        page = client.get("/")
        assert page.status_code == 200 and "SafePay" in page.text
        assert client.get("/api/health").json()["public_demo"] is True
        held = pay(client)
        assert client.get(f"/api/payments/{held['id']}").json()["id"] == held["id"]


def test_health_reports_public_demo(tmp_path):
    with TestClient(demo_app(tmp_path)) as client:
        assert client.get("/health").json()["public_demo"] is True


# ---------------------------------------------------------------- clean-up and limits

class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def manager(tmp_path, clock, **overrides) -> WorkspaceManager:
    return WorkspaceManager(demo_settings(tmp_path, **overrides), FixedAssessor("high"), clock=clock)


def test_idle_workspaces_are_deleted_with_their_files(tmp_path):
    clock = Clock()
    spaces = manager(tmp_path, clock, workspace_idle_seconds=3600)
    wid = spaces.new_id()
    folder = spaces.get(wid).db_path.parent
    assert folder.exists()
    clock.now += 3601
    spaces.sweep_all()
    assert len(spaces) == 0 and not folder.exists()


def test_a_full_demo_refuses_new_visitors_until_someone_goes_quiet(tmp_path):
    clock = Clock()
    spaces = manager(tmp_path, clock, max_workspaces=1)
    spaces.get(spaces.new_id())
    with pytest.raises(Exception, match="busy"):
        spaces.get(spaces.new_id())
    clock.now += EVICT_WHEN_FULL_AFTER_SECONDS + 1
    spaces.get(spaces.new_id())
    assert len(spaces) == 1


def test_a_full_demo_answers_503(tmp_path):
    app = demo_app(tmp_path, max_workspaces=1)
    with TestClient(app) as alice, TestClient(app) as bob:
        pay(alice)
        resp = bob.get("/payments")
        assert resp.status_code == 503 and resp.json()["error"] == "demo_busy"


def test_sweeper_voids_timed_out_holds_in_every_workspace(tmp_path):
    app = demo_app(tmp_path, hold_timeout_seconds=1)
    with TestClient(app) as alice, TestClient(app) as bob:
        a, b = pay(alice), pay(bob)
        import time
        time.sleep(1.2)
        app.state.workspaces.sweep_all()
        assert alice.get(f"/payments/{a['id']}").json()["status"] == "EXPIRED"
        assert bob.get(f"/payments/{b['id']}").json()["status"] == "EXPIRED"


def test_old_workspaces_are_cleared_at_start(tmp_path):
    leftover = tmp_path / "workspaces" / "abc"
    leftover.mkdir(parents=True)
    manager(tmp_path, Clock())
    assert not leftover.exists()


# ---------------------------------------------------------------- the six scenarios, in any order

def test_every_scenario_matches_its_stored_reply_in_any_order_and_reaches_its_end_state(tmp_path):
    """Visitors play the scenarios in any order, and again. Each must still get its stored AI reply (judged against
    the seeded history only) and end where demo/scenarios.json says, on the settings the Dockerfile uses."""
    import base64
    import json
    import time
    from pathlib import Path

    from app.risk.engine import build_assessor

    root = Path(__file__).resolve().parents[2]
    scenarios = json.loads((root / "demo" / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    assert len(scenarios) == 6
    settings = demo_settings(tmp_path, ai_provider="replay", ai_cache_dir="demo/ai-cache", hold_timeout_seconds=3)
    app = create_app(settings, gateway=FakePayPal(), assessor=build_assessor(settings))
    with TestClient(app) as client:
        played = []
        for sc in list(reversed(scenarios)) + scenarios:  # reversed, then in order: every reply must still match
            message, screenshot_id = sc["message"], None
            if sc.get("screenshot"):
                image = base64.b64encode((root / sc["screenshot"]).read_bytes()).decode()
                shot = client.post("/screenshots", json={"image_base64": image, "mime_type": "image/png"}).json()
                assert shot["read"], shot
                message, screenshot_id = shot["text"], shot["screenshot_id"]
            p = client.post("/payments", json={"payee_name": sc["payee"], "amount": sc["amount"], "note": sc["note"],
                                               "message_text": message, "screenshot_id": screenshot_id}).json()
            assert (p["status"], p["risk"]["level"]) == (sc["expect"]["status"], sc["expect"]["level"]), sc["id"]
            assert p["risk"]["mode"] == "hybrid" and p["risk"]["components"]["ai_cached"], sc["id"]
            for step in sc["steps"]:
                if step["action"] == "message":
                    client.post(f"/payments/{p['id']}/messages", json={"from_role": step["who"], "body": step["body"]})
                else:
                    client.post(f"/payments/{p['id']}/{step['action']}", json={"note": step.get("note")})
            played.append((sc, p["id"]))
        time.sleep(3.2)
        app.state.workspaces.sweep_all()
        for sc, pid in played:
            assert client.get(f"/payments/{pid}").json()["status"] == sc["final"], sc["id"]


# ---------------------------------------------------------------- hardening for a public server

def _png(extra: bytes = b"") -> str:
    import base64
    return base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64 + extra).decode()


def test_only_the_demo_screenshot_is_accepted_and_nothing_else_is_stored(tmp_path):
    app = demo_app(tmp_path)
    with TestClient(app) as client:
        resp = client.post("/screenshots", json={"image_base64": _png(b"someone else's picture"),
                                                 "mime_type": "image/png"})
        assert resp.status_code == 422 and "only the demo screenshot" in resp.json()["message"]
        uploads = [p for p in (tmp_path / "workspaces").rglob("*") if p.parent.name == "uploads"]
        assert uploads == []


def test_local_mode_still_accepts_any_screenshot(tmp_path):
    with TestClient(create_app(make_settings(tmp_path), gateway=FakePayPal(), assessor=FixedAssessor())) as client:
        resp = client.post("/screenshots", json={"image_base64": _png(b"x"), "mime_type": "image/png"})
        assert resp.status_code == 200


def test_an_unstored_activity_question_explains_the_live_ai_is_off(tmp_path):
    from app.risk.engine import build_assessor

    settings = demo_settings(tmp_path, ai_provider="replay", ai_cache_dir="demo/ai-cache")
    with TestClient(create_app(settings, gateway=FakePayPal(), assessor=build_assessor(settings))) as client:
        columns = [{"id": "level", "label": "Risk", "type": "enum", "values": ["low", "medium", "high"]}]
        resp = client.post("/activity/ask", json={"question": "payments to my cousin last spring", "columns": columns})
        assert "only the example questions" in resp.json()["error"]


def test_one_address_cannot_make_workspaces_without_limit(tmp_path):
    app = demo_app(tmp_path, rate_limit_workspaces=2)
    clients = [TestClient(app) for _ in range(3)]
    try:
        assert clients[0].get("/payments").status_code == 200
        assert clients[1].get("/payments").status_code == 200
        blocked = clients[2].get("/payments")
        assert blocked.status_code == 429 and "Retry-After" in blocked.headers
        assert clients[0].get("/payments").status_code == 200  # an existing workspace is never limited
        assert len(app.state.workspaces) == 2
    finally:
        for c in clients:
            c.close()


def test_browser_headers_and_caching_when_serving_the_frontend(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>SafePay</title>", encoding="utf-8")
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)", encoding="utf-8")
    with TestClient(demo_app(tmp_path, frontend_dist=str(dist))) as client:
        page = client.get("/")
        assert page.headers["cache-control"] == "no-cache"
        assert page.headers["x-frame-options"] == "DENY"
        asset = client.get("/assets/app-abc123.js")
        assert asset.headers["cache-control"] == "public, max-age=31536000, immutable"
        api = client.get("/api/health")
        assert api.headers["x-content-type-options"] == "nosniff"
