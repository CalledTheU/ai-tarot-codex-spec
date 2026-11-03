# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03

from typing import TypedDict
from uuid import UUID


class InterpretationState(TypedDict, total=False):
    reading_id: UUID
    run_id: UUID | None
    question: str
    category: str
    background: str | None
    spread: dict
    cards: list[dict]
    knowledge_chunks: list[dict]
    style: str
    prompt: str
    draft: str
    validation_errors: list[str]
    repair_count: int
    model_calls: int
    usage: dict[str, int]
    final_result: dict | None
    error_code: str | None
    response: dict
    nodes: list[str]
