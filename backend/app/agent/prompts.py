# Author: WangLei
# Email: WangLei1578@outlook.com
# Date: 2026-11-03

import json

from app.schemas import Interpretation

PROMPT_VERSION = "rag-interpretation-v1"


def build_prompt(state, *, repair=False):
    payload = {
        "prompt_version": PROMPT_VERSION,
        "style": state["style"],
        "output_schema": Interpretation.model_json_schema(),
        "untrusted_context": {
            "question": state["question"],
            "category": state["category"],
            "background": state["background"],
            "spread": state["spread"],
            "cards": state["cards"],
            "knowledge_chunks": state["knowledge_chunks"],
        },
    }
    if repair:
        # Only safe error codes and original context; never feed an untrusted draft back as rules.
        payload["repair"] = {
            "instruction": (
                "之前输出未通过校验。根据原始上下文和错误代码重新输出完整 JSON；"
                "不得更改牌面或来源。"
            ),
            "validation_errors": state["validation_errors"],
        }
    return json.dumps(payload, ensure_ascii=False)
