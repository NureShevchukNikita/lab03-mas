"""Підмінна модель для офлайн-тестів Planning Poker (підтримує tool calls)."""

import json
from collections.abc import AsyncGenerator
from pydantic import Field

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


class ScriptedLlm(BaseLlm):
    script: dict[str, list] = Field(default_factory=dict)
    calls: list[str] = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction or "") if llm_request.config else ""
        for marker, replies in self.script.items():
            if marker in instruction:
                self.calls.append(marker)
                reply = replies.pop(0) if len(replies) > 1 else replies[0]
                if isinstance(reply, types.Part):
                    part = reply
                elif isinstance(reply, str):
                    part = types.Part(text=reply)
                else:
                    part = types.Part(text=json.dumps(reply, ensure_ascii=False))
                yield LlmResponse(content=types.Content(role="model", parts=[part]))
                return
        raise AssertionError(f"no scripted reply for instruction: {instruction[:100]}")
