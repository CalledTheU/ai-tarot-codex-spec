# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03

import asyncio
import json
from types import SimpleNamespace
from uuid import UUID

import pytest
from langgraph.errors import GraphRecursionError
from langsmith import get_tracing_context
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_interpretation import interpret, valid_output
from test_interpretation import setup as interpretation_setup

from app.agent.context import source_context
from app.agent.graph import build_graph, run_graph
from app.llm import ModelResult, ModelUnavailable
from app.models import AgentRun, Reading, User
from app.schemas import InterpretRequest
from app.services import interpretation as service


@pytest.fixture(name="setup")
def graph_setup(database_app, db_engine):
    yield from interpretation_setup.__wrapped__(database_app, db_engine)


def snapshot(client, headers, reading):
    detail = client.get("/api/v1/readings/" + reading["id"], headers=headers).json()
    return {k: detail[k] for k in ("cards", "spread", "draw_metadata")}


@pytest.mark.parametrize("invalid", ["json", "source", "orientation"])
def test_graph_repairs_once_and_reuses_snapshot(setup, db_engine, invalid):
    client, headers, reading, model = setup
    original = snapshot(client, headers, reading)
    draft_marker = "untrusted-draft-canary-5c52d9"

    async def repairable(prompt):
        assert get_tracing_context()["enabled"] is False
        if len(model.prompts) == 1:
            output = valid_output(prompt)
            if invalid == "json":
                return ModelResult(draft_marker + ": not JSON", {"total_tokens": 11})
            output["summary"] = draft_marker
            if invalid == "source":
                output["card_interpretations"][0]["source_ids"] = [draft_marker]
            if invalid == "orientation":
                item = output["card_interpretations"][0]
                item["orientation"] = "reversed" if item["orientation"] == "upright" else "upright"
            return ModelResult(json.dumps(output), {"total_tokens": 11})
        return ModelResult(json.dumps(valid_output(prompt)), {"total_tokens": 22})

    model.behavior = repairable
    response = interpret(client, headers, reading)
    assert response.status_code == 200, response.text
    assert len(model.prompts) == 2
    first, repaired = map(json.loads, model.prompts)
    assert first["untrusted_context"] == repaired["untrusted_context"]
    assert "repair" not in first and repaired["repair"]["validation_errors"]
    assert draft_marker not in model.prompts[1]
    assert snapshot(client, headers, reading) == original
    with Session(db_engine) as session:
        run = session.scalar(select(AgentRun))
        assert run.status == "completed" and run.error_code is None
        assert run.provider == model.provider and run.model_name == model.model_name
        assert run.prompt_version == "rag-interpretation-v1"
        assert run.diagnostics["model_calls"] == 2
        assert run.diagnostics["repair_count"] == run.diagnostics["retry_count"] == 1
        assert run.diagnostics["usage"] == {"total_tokens": 33}
        assert run.diagnostics["nodes"] == [
            "load_context",
            "retrieve_knowledge",
            "build_context",
            "generate_interpretation",
            "validate_interpretation",
            "repair_interpretation",
            "validate_interpretation",
            "persist_result",
        ]
        assert draft_marker not in json.dumps(run.diagnostics)
    assert interpret(client, headers, reading).json() == response.json()
    assert len(model.prompts) == 2


@pytest.mark.parametrize(
    "failure,code",
    [
        ("invalid", "INVALID_MODEL_OUTPUT"),
        ("provider", "MODEL_UNAVAILABLE"),
        ("incomplete", "MODEL_INCOMPLETE"),
        ("timeout", "MODEL_TIMEOUT"),
    ],
)
def test_repair_failure_is_terminal_and_does_not_persist_draft(setup, db_engine, failure, code):
    client, headers, reading, model = setup
    original = snapshot(client, headers, reading)

    async def broken(prompt):
        if len(model.prompts) == 1 or failure == "invalid":
            return ModelResult("secret broken JSON", {"completion_tokens": 7})
        if failure == "timeout":
            raise TimeoutError("secret")
        if failure == "incomplete":
            raise ModelUnavailable("MODEL_INCOMPLETE")
        raise ModelUnavailable("secret")

    model.behavior = broken
    assert interpret(client, headers, reading).status_code == 503
    assert len(model.prompts) == 2
    assert snapshot(client, headers, reading) == original
    with Session(db_engine) as session:
        row = session.get(Reading, UUID(reading["id"]))
        run = session.scalar(select(AgentRun))
        assert row.status == run.status == "failed"
        assert row.interpretation is None and row.interpretation_version is None
        assert run.error_code == code and run.finished_at is not None
        assert run.diagnostics["repair_count"] == 1
        assert run.diagnostics["nodes"][-1] == "persist_result"
        assert "secret" not in json.dumps(run.diagnostics)
    model.behavior = None
    assert interpret(client, headers, reading).status_code == 200
    assert len(model.prompts) == 3
    assert snapshot(client, headers, reading) == original


def test_total_timeout_includes_repair(setup, db_engine, monkeypatch):
    from dataclasses import replace

    client, headers, reading, model = setup
    monkeypatch.setattr(service, "settings", replace(service.settings, llm_timeout_seconds=1))

    async def slow(prompt):
        if len(model.prompts) == 1:
            await asyncio.sleep(0.1)
            return ModelResult("bad JSON")
        await asyncio.sleep(10)

    model.behavior = slow
    assert interpret(client, headers, reading).status_code == 503
    with Session(db_engine) as session:
        run = session.scalar(select(AgentRun))
        assert run.error_code == "MODEL_TIMEOUT"
        assert run.diagnostics["model_calls"] == 2 and run.diagnostics["repair_count"] == 1
        assert session.get(Reading, UUID(reading["id"])).cards_snapshot == reading["cards"]
    model.behavior = None
    assert interpret(client, headers, reading).status_code == 200


def test_cancellation_marks_failed_and_releases_slot(setup, db_engine):
    client, headers, reading, model = setup

    async def cancel():
        entered = asyncio.Event()

        async def block(prompt):
            entered.set()
            await asyncio.sleep(10)

        model.behavior = block
        with Session(db_engine) as session:
            row = session.get(Reading, UUID(reading["id"]))
            user = session.get(User, row.user_id)
            task = asyncio.create_task(
                service.interpret(session, user, row.id, InterpretRequest(), model)
            )
            await asyncio.wait_for(entered.wait(), timeout=5)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(cancel())
    with Session(db_engine) as session:
        run = session.scalar(select(AgentRun))
        assert run.status == "failed" and run.error_code == "MODEL_CANCELLED"
        assert run.diagnostics["model_calls"] == 1
    model.behavior = None
    assert interpret(client, headers, reading).status_code == 200


def test_graph_unexpected_node_failure_is_sanitized(setup, db_engine, monkeypatch):
    import app.agent.graph as graph_module

    client, headers, reading, model = setup

    def broken(state, **kwargs):
        raise RuntimeError("private context and secret")

    monkeypatch.setattr(graph_module, "build_prompt", broken)
    response = interpret(client, headers, reading)
    assert response.status_code == 503 and "secret" not in response.text
    assert not model.prompts
    with Session(db_engine) as session:
        run = session.scalar(select(AgentRun))
        assert run.error_code == "WORKFLOW_FAILED" and run.status == "failed"
        assert session.get(Reading, UUID(reading["id"])).cards_snapshot == reading["cards"]


def test_graph_is_bounded_and_has_no_persistence_or_external_tracing(setup, monkeypatch):
    from langsmith import Client

    client, headers, reading, model = setup
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")

    def forbidden(*args, **kwargs):
        pytest.fail("Graph must not export private state")

    monkeypatch.setattr(Client, "create_run", forbidden)
    monkeypatch.setattr(Client, "update_run", forbidden)
    cards, sources = source_context(SimpleNamespace(cards_snapshot=reading["cards"]))
    context = {
        "question": reading["question"],
        "category": reading["category"],
        "background": None,
        "spread": reading["spread"],
        "cards": cards,
        "knowledge_chunks": sources,
    }
    saved = []
    graph = build_graph(
        lambda: context, lambda state: saved.append(state) or {"ok": True}, model, {}
    )
    assert graph.checkpointer is None and graph.store is None
    result = asyncio.run(run_graph(graph, {"style": "detailed"}, timeout=5))
    assert result["response"] == {"ok": True} and len(saved) == 1
    assert result["draft"] == result["prompt"] == ""
    assert result["model_calls"] == 1

    # Framework's independent ceiling prevents accidental cycles even if graph code changes.
    async def too_few_steps():
        from langsmith import tracing_context

        with tracing_context(enabled=False):
            await graph.ainvoke({"style": "detailed"}, {"recursion_limit": 1})

    with pytest.raises(GraphRecursionError):
        asyncio.run(too_few_steps())


def test_graph_requests_do_not_share_user_context(setup):
    client, headers, reading, model = setup
    cards, sources = source_context(SimpleNamespace(cards_snapshot=reading["cards"]))

    async def two_requests():
        def graph_for(question):
            return build_graph(
                lambda: {
                    "question": question,
                    "category": "growth",
                    "background": None,
                    "spread": reading["spread"],
                    "cards": cards,
                    "knowledge_chunks": sources,
                },
                lambda state: {"question": state["question"]},
                model,
                {},
            )

        return await asyncio.gather(
            run_graph(graph_for("first user"), {"style": "concise"}, 5),
            run_graph(graph_for("second user"), {"style": "detailed"}, 5),
        )

    first, second = asyncio.run(two_requests())
    assert first["response"] == {"question": "first user"}
    assert second["response"] == {"question": "second user"}
    assert first["nodes"] == second["nodes"] and first["model_calls"] == second["model_calls"] == 1


def test_persist_database_failure_is_not_reported_as_model_success(setup, db_engine, monkeypatch):
    from sqlalchemy.exc import OperationalError

    client, headers, reading, model = setup

    def unavailable(*args, **kwargs):
        raise OperationalError("private SQL", {}, Exception("secret connection"))

    monkeypatch.setattr(service, "finish", unavailable)
    response = interpret(client, headers, reading)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "private" not in response.text and "secret" not in response.text
    with Session(db_engine) as session:
        row = session.get(Reading, UUID(reading["id"]))
        assert row.status == "processing" and row.interpretation is None
        assert row.cards_snapshot == reading["cards"]
    # The committed claim is left for the existing timeout + 30s recovery path.


def test_completed_phase4_result_is_reused_without_graph_or_model(setup, db_engine, monkeypatch):
    client, headers, reading, model = setup
    assert interpret(client, headers, reading).status_code == 200
    with Session(db_engine) as session, session.begin():
        row = session.get(Reading, UUID(reading["id"]))
        row.interpretation_version = "basic-interpretation-v1"
        expected = row.interpretation

    def forbidden(*args):
        pytest.fail("Completed interpretation must not run a new graph")

    monkeypatch.setattr(service, "build_graph", forbidden)
    assert interpret(client, headers, reading).json()["interpretation"] == expected
    assert len(model.prompts) == 1


def test_graph_load_cache_race_skips_model_and_persistence(setup):
    client, headers, reading, model = setup

    def forbidden(state):
        pytest.fail("A completed record must not be persisted again")

    graph = build_graph(lambda: {"response": {"cached": True}}, forbidden, model, {})
    state = asyncio.run(run_graph(graph, {"style": "detailed"}, 5))
    assert state["response"] == {"cached": True} and state["nodes"] == ["load_context"]
    assert not model.prompts
