import json

from annasetu.handlers.rest.health import handler


def test_health_returns_ok_json(monkeypatch):
    monkeypatch.setenv("STAGE", "dev")
    res = handler({}, None)
    assert res["statusCode"] == 200
    assert res["headers"]["Content-Type"] == "application/json"
    assert json.loads(res["body"]) == {"status": "ok", "stage": "dev"}
