# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-10-30

import asyncio
import time
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.agent.context import source_context
from app.agent.graph import build_graph, run_graph
from app.agent.prompts import PROMPT_VERSION
from app.agent.retrieval import retrieve
from app.config import settings
from app.models import AgentRun, Reading
from app.repositories.readings import lock_user
from app.services.readings import require_owned

# shortcut: global model concurrency is per worker; run one worker until proxy-wide limits exist.
model_slots = BoundedSemaphore(settings.model_max_concurrency)


def result(reading, sources, include_sources):
    return {
        "reading_id": reading.id,
        "status": "completed",
        "interpretation": reading.interpretation,
        "sources": (
            reading.interpretation_sources
            if reading.interpretation_sources is not None
            else sources
        )
        if include_sources
        else [],
        "run_id": reading.active_run_id,
    }


def claim(session, user_id, reading_id, adapter):
    lock_user(session, user_id)
    reading = require_owned(session, reading_id, user_id, lock=True)
    cards, sources = source_context(reading)
    if reading.status == "completed":
        session.commit()
        return reading, cards, sources, None
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=settings.llm_timeout_seconds + 30)
    if reading.status == "processing":
        previous = session.get(AgentRun, reading.active_run_id) if reading.active_run_id else None
        started = previous.started_at if previous else reading.updated_at
        started = started.replace(tzinfo=UTC) if started.tzinfo is None else started.astimezone(UTC)
        if started > cutoff:
            raise HTTPException(409, "解读正在生成，请稍后刷新")
        if previous:
            previous.status, previous.error_code, previous.finished_at = (
                "failed",
                "RUN_EXPIRED",
                now,
            )
    runs = (
        select(AgentRun)
        .join(Reading, AgentRun.reading_id == Reading.id)
        .where(Reading.user_id == user_id)
    )
    active = session.scalar(
        select(func.count()).select_from(
            runs.where(AgentRun.status == "running", AgentRun.started_at > cutoff).subquery()
        )
    )
    if active:
        raise HTTPException(429, "你已有解读正在生成，请稍后重试")
    recent = session.scalar(
        select(func.count()).select_from(
            runs.where(AgentRun.started_at > now - timedelta(minutes=1)).subquery()
        )
    )
    if recent >= settings.model_requests_per_minute:
        raise HTTPException(429, "解读请求过于频繁", headers={"Retry-After": "60"})
    run = AgentRun(
        id=uuid4(),
        reading_id=reading.id,
        status="running",
        provider=adapter.provider,
        model_name=adapter.model_name,
        prompt_version=PROMPT_VERSION,
        started_at=now,
        diagnostics={"retry_count": 0},
    )
    reading.status, reading.active_run_id = "processing", run.id
    session.add(run)
    # Commit the claim and immutable context before any external work.
    session.commit()
    return reading, cards, sources, run.id


def finish(session, user_id, reading_id, run_id, output, error, diagnostics, sources=None):
    # The run ID fences late responses from an expired/crashed attempt.
    reading = require_owned(session, reading_id, user_id, lock=True)
    if reading.active_run_id != run_id or reading.status != "processing":
        raise HTTPException(409, "本次解读已过期，请刷新查看最新状态")
    run = session.get(AgentRun, run_id)
    run.status = "failed" if error else "completed"
    run.error_code = error
    run.finished_at = datetime.now(UTC)
    run.diagnostics = diagnostics
    reading.status = "failed" if error else "completed"
    if output is not None and error is None:
        reading.interpretation = output
        reading.interpretation_version = PROMPT_VERSION
        reading.interpretation_sources = sources
    session.commit()
    return reading


async def interpret(session, user, reading_id, options, adapter):
    user_id = user.id
    reading = require_owned(session, reading_id, user_id)
    if reading.status == "completed":
        return result(reading, source_context(reading)[1], options.include_sources)
    if not model_slots.acquire(blocking=False):
        raise HTTPException(429, "模型繁忙，请稍后重试")
    started = time.monotonic()
    progress = {
        "repair_count": 0,
        "model_calls": 0,
        "usage": {},
        "nodes": [],
        "validation_errors": [],
    }
    run_id, sources = None, []

    def load_context():
        nonlocal run_id, sources
        reading, cards, sources, run_id = claim(session, user_id, reading_id, adapter)
        if run_id is None:
            return {"response": result(reading, sources, options.include_sources)}
        context = {
            "reading_id": reading_id,
            "run_id": run_id,
            "question": reading.question,
            "category": reading.category,
            "background": reading.background,
            "spread": reading.spread_snapshot,
            "cards": cards,
            "knowledge_chunks": sources,
        }
        # Refreshing ORM values after claim may reopen a transaction; close before any model call.
        session.commit()
        return context

    def persist_result(state):
        reading = finish(
            session,
            user_id,
            reading_id,
            run_id,
            state.get("final_result"),
            state.get("error_code"),
            diagnostics(),
            sources=state["knowledge_chunks"],
        )
        return (
            result(reading, sources, options.include_sources) if not state.get("error_code") else {}
        )

    def diagnostics():
        return {
            **progress,
            "retry_count": progress["repair_count"],
            "elapsed_ms": int((time.monotonic() - started) * 1000),
        }

    async def retrieve_knowledge(state):
        return await retrieve(session, state["cards"], state["knowledge_chunks"], state["question"])

    try:
        graph = build_graph(load_context, persist_result, adapter, progress, retrieve_knowledge)
        try:
            state = await run_graph(
                graph,
                {
                    "reading_id": reading_id,
                    "style": options.style,
                    "repair_count": 0,
                    "model_calls": 0,
                    "usage": {},
                    "validation_errors": [],
                    "error_code": None,
                },
                settings.llm_timeout_seconds,
            )
        except (TimeoutError, asyncio.CancelledError) as exc:
            if run_id is not None:
                finish(
                    session,
                    user_id,
                    reading_id,
                    run_id,
                    None,
                    "MODEL_CANCELLED"
                    if isinstance(exc, asyncio.CancelledError)
                    else "MODEL_TIMEOUT",
                    diagnostics(),
                )
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise HTTPException(503, "模型暂时不可用，请保留原牌重试") from None
        except HTTPException:
            raise
        except SQLAlchemyError:
            # Preserve database failure handling; never hide a failed persist behind a model error.
            raise
        except Exception:
            if run_id is not None:
                finish(session, user_id, reading_id, run_id, None, "WORKFLOW_FAILED", diagnostics())
            raise HTTPException(503, "解读流程暂时不可用，请保留原牌重试") from None
        if state.get("error_code"):
            raise HTTPException(503, "模型暂时不可用，请保留原牌重试")
        return state["response"]
    finally:
        model_slots.release()
