# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-10-30

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.visitors import _attempts
from app.models import AuthSession, Reading, ReadingCard, Spread, TarotCard, User
from app.scripts.seed_cards import seed_catalog
from app.services.visitors import VISITOR_MARKER, digest

DRAW = {"question": " 如何理解当前的处境？ ", "category": "growth", "spread_id": "single-card"}


def visitor(client):
    response = client.post("/api/v1/visitor-session")
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    return {"Authorization": "Bearer " + response.json()["access_token"]}


@pytest.fixture
def client(database_app, db_engine):
    _attempts.clear()
    seed_catalog(db_engine)
    with TestClient(database_app) as client:
        yield client
    _attempts.clear()


def draw(client, headers, key="draw-1", **changes):
    return client.post(
        "/api/v1/readings", headers={**headers, "Idempotency-Key": key}, json={**DRAW, **changes}
    )


def test_visitor_expiry_and_secret_is_hashed(client, db_engine):
    headers = visitor(client)
    reading = draw(client, headers).json()
    url = "/api/v1/readings/" + reading["id"]
    assert client.get(url, headers=headers).json() == reading
    with Session(db_engine) as session, session.begin():
        user = session.scalar(select(User))
        assert user.password_hash == VISITOR_MARKER
        assert user.email.endswith("@visitor.invalid")
        credential = session.scalar(select(AuthSession))
        assert credential.token_hash == digest(headers["Authorization"][7:])
        credential.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    assert client.get(url, headers=headers).status_code == 401


@pytest.mark.parametrize(
    "spread,count",
    [
        ("single-card", 1),
        ("three-card-past-present-future", 3),
        ("three-card-situation-challenge-advice", 3),
        ("five-card-reflection", 5),
    ],
)
def test_draw_and_idempotency(client, db_engine, spread, count):
    headers = visitor(client)
    response = draw(client, headers, spread_id=spread)
    assert response.status_code == 201, response.text
    reading = response.json()
    cards = reading["cards"]
    assert reading["question"] == DRAW["question"].strip()
    assert reading["status"] == "pending_interpretation"
    assert len(cards) == len({c["card_id"] for c in cards}) == count
    assert {c["position_index"] for c in cards} == set(range(count))
    assert all(c["orientation"] in {"upright", "reversed"} for c in cards)
    assert reading["draw_metadata"]["algorithm"] == "secrets-sample-v1"
    assert draw(client, headers, spread_id=spread).json() == reading
    assert draw(client, headers, question="另一个问题", spread_id=spread).status_code == 409
    with Session(db_engine) as session:
        assert session.scalar(select(func.count()).select_from(Reading)) == 1
        assert session.scalar(select(func.count()).select_from(ReadingCard)) == count


def test_snapshots_survive_catalog_edits_and_permissions(client, db_engine):
    owner, other = visitor(client), visitor(client)
    reading = draw(client, owner).json()
    from uuid import UUID

    with Session(db_engine) as session, session.begin():
        card = session.get(TarotCard, UUID(reading["cards"][0]["card_id"]))
        card.upright_meaning = "Changed later"
        spread = session.get(Spread, UUID(reading["spread"]["id"]))
        spread.name = "Changed later"
        spread.is_active = False
    url = "/api/v1/readings/" + reading["id"]
    assert client.get(url, headers=owner).json() == reading
    assert draw(client, owner).json() == reading  # replay even after spread disabled
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url).status_code == 401
    assert draw(client, {}).status_code == 401
    assert draw(client, other, key="other").status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"question": " "},
        {"question": "x" * 1001},
        {"background": "x" * 5001},
        {"category": "bad"},
        {"user_id": "other"},
        {"cards": []},
        {"orientation": "upright"},
    ],
)
def test_draw_input_rejects_overrides(client, changes):
    assert draw(client, visitor(client), **changes).status_code == 422


def test_visitor_rate_limit_and_disabled_owner(client, db_engine, monkeypatch):
    from app.config import settings

    headers = visitor(client)
    with Session(db_engine) as session, session.begin():
        session.scalar(select(User)).is_active = False
    assert draw(client, headers).status_code == 401
    monkeypatch.setattr(
        type(settings), "visitor_sessions_per_minute", property(lambda _: 1), raising=False
    )
    _attempts.clear()
    assert client.post("/api/v1/visitor-session").status_code == 201
    response = client.post("/api/v1/visitor-session")
    assert response.status_code == 429 and response.headers["Retry-After"] == "60"


def test_concurrent_idempotency_postgresql(client, db_engine):
    if db_engine.dialect.name != "postgresql":
        pytest.skip("Requires PostgreSQL row locks")
    headers = visitor(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: draw(client, headers), range(2)))
    assert [r.status_code for r in results] == [201, 201]
    assert results[0].json() == results[1].json()


def test_legacy_account_routes_and_tokens_are_disabled(client, db_engine):
    headers = visitor(client)
    record = draw(client, headers).json()
    with Session(db_engine) as session, session.begin():
        session.scalar(select(User)).password_hash = "$argon2id$legacy"
    url = "/api/v1/readings/" + record["id"]
    assert client.get(url, headers=headers).status_code == 401
    assert client.get(url, headers=visitor(client)).status_code == 404
    for route in ("login", "register", "logout"):
        assert client.post(f"/api/v1/auth/{route}").status_code == 404
    assert client.get("/api/v1/auth/me").status_code == 404
    with Session(db_engine) as session:
        assert session.scalar(select(func.count()).select_from(Reading)) == 1


def test_missing_idempotency_key_and_draw_rate_limit(client, monkeypatch):
    from dataclasses import replace

    from app.services import readings as service

    headers = visitor(client)
    assert client.post("/api/v1/readings", headers=headers, json=DRAW).status_code == 422
    monkeypatch.setattr(service, "settings", replace(service.settings, readings_per_minute=1))
    first = draw(client, headers)
    assert first.status_code == 201
    assert draw(client, headers, key="another").status_code == 429
    assert draw(client, headers).json() == first.json()
