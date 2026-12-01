# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03

import asyncio
from collections.abc import Callable

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError

from app.agent.prompts import build_prompt
from app.agent.retrieval import RetrievalUnavailable
from app.agent.state import InterpretationState
from app.agent.validators import validate
from app.llm import ModelAdapter, ModelUnavailable

VALIDATION_CODES = {
    "MODEL_RESPONSE_TOO_LARGE",
    "CARD_MISMATCH",
    "SOURCE_MISMATCH",
    "MEANING_MISMATCH",
}
SAFE_MODEL_CODES = {
    "MODEL_UNAVAILABLE",
    "MODEL_NOT_CONFIGURED",
    "MODEL_RESPONSE_TOO_LARGE",
    "MODEL_INCOMPLETE",
}


def build_graph(
    load_context: Callable,
    persist_result: Callable,
    adapter: ModelAdapter,
    progress: dict,
    retrieve_knowledge: Callable | None = None,
):
    """Per-request graph; services/credentials stay in closures, never in serializable state."""

    def record(state, node, **updates):
        updates["nodes"] = [*state.get("nodes", []), node]
        # Only bounded operational metadata survives cancellation; no text or user data.
        for key in ("nodes", "repair_count", "model_calls", "usage", "validation_errors"):
            if key in updates:
                progress[key] = updates[key]
        return updates

    async def load(state):
        context = load_context()
        return record(state, "load_context", **context)

    async def build(state):
        prompt = build_prompt(state)
        if len(prompt) > 64000:
            return record(state, "build_context", error_code="CONTEXT_TOO_LARGE")
        return record(state, "build_context", prompt=prompt)

    async def retrieve(state):
        try:
            sources = (
                await retrieve_knowledge(state) if retrieve_knowledge else state["knowledge_chunks"]
            )
            return record(state, "retrieve_knowledge", knowledge_chunks=sources)
        except RetrievalUnavailable:
            return record(state, "retrieve_knowledge", error_code="RETRIEVAL_UNAVAILABLE")

    async def call_model(state, *, repair=False):
        node = "repair_interpretation" if repair else "generate_interpretation"
        prompt = build_prompt(state, repair=True) if repair else state["prompt"]
        if len(prompt) > 64000:
            return record(state, node, error_code="CONTEXT_TOO_LARGE", draft="")
        counts = {
            "model_calls": state.get("model_calls", 0) + 1,
            "repair_count": 1 if repair else 0,
        }
        updates = record(state, node, **counts)
        try:
            response = await adapter.generate(prompt)
            usage = dict(state.get("usage", {}))
            for key, value in response.usage.items():
                if (
                    key in {"prompt_tokens", "completion_tokens", "total_tokens"}
                    and type(value) is int
                    and value >= 0
                ):
                    usage[key] = usage.get(key, 0) + value
            updates.update(draft=response.text, error_code=None, usage=usage)
            progress["usage"] = usage
        except TimeoutError:
            updates.update(error_code="MODEL_TIMEOUT", draft="")
        except ModelUnavailable as exc:
            code = str(exc)
            updates.update(
                error_code=code if code in SAFE_MODEL_CODES else "MODEL_UNAVAILABLE", draft=""
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            updates.update(error_code="MODEL_UNAVAILABLE", draft="")
        return updates

    async def generate(state):
        return await call_model(state)

    async def repair(state):
        return await call_model(state, repair=True)

    async def validate_output(state):
        try:
            output = validate(state["draft"], state["cards"], state["knowledge_chunks"])
            return record(
                state,
                "validate_interpretation",
                final_result=output,
                error_code=None,
                validation_errors=[],
            )
        except ValidationError:
            code = "SCHEMA_VALIDATION_ERROR"
        except (ValueError, TypeError, AttributeError) as exc:
            code = (
                str(exc)
                if isinstance(exc, ValueError) and str(exc) in VALIDATION_CODES
                else "INVALID_MODEL_OUTPUT"
            )
        return record(
            state,
            "validate_interpretation",
            final_result=None,
            validation_errors=[code],
            error_code="INVALID_MODEL_OUTPUT",
        )

    async def persist(state):
        updates = record(state, "persist_result")
        response = persist_result({**state, **updates})
        return {**updates, "response": response, "draft": "", "prompt": ""}

    def after_call(state):
        return "persist_result" if state.get("error_code") else "validate_interpretation"

    def after_validation(state):
        if state.get("error_code") and state.get("repair_count", 0) < 1:
            return "repair_interpretation"
        return "persist_result"

    graph = StateGraph(InterpretationState)
    for name, node in (
        ("load_context", load),
        ("retrieve_knowledge", retrieve),
        ("build_context", build),
        ("generate_interpretation", generate),
        ("validate_interpretation", validate_output),
        ("repair_interpretation", repair),
        ("persist_result", persist),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "load_context")
    graph.add_conditional_edges(
        "load_context",
        lambda state: END if state.get("response") else "retrieve_knowledge",
        [END, "retrieve_knowledge"],
    )
    graph.add_conditional_edges(
        "retrieve_knowledge",
        lambda state: "persist_result" if state.get("error_code") else "build_context",
        ["persist_result", "build_context"],
    )
    graph.add_conditional_edges(
        "build_context",
        lambda state: "persist_result" if state.get("error_code") else "generate_interpretation",
        ["persist_result", "generate_interpretation"],
    )
    graph.add_conditional_edges(
        "generate_interpretation", after_call, ["persist_result", "validate_interpretation"]
    )
    graph.add_conditional_edges(
        "validate_interpretation", after_validation, ["repair_interpretation", "persist_result"]
    )
    graph.add_conditional_edges(
        "repair_interpretation", after_call, ["persist_result", "validate_interpretation"]
    )
    graph.add_edge("persist_result", END)
    # No checkpointer/store: sensitive state lives only for this request.
    return graph.compile()


async def run_graph(graph, initial, timeout):
    # Explicitly suppress external tracing even if LANGSMITH_TRACING was inherited from a shell.
    with tracing_context(enabled=False):
        return await asyncio.wait_for(
            graph.ainvoke(initial, config={"recursion_limit": 12, "callbacks": []}), timeout=timeout
        )
