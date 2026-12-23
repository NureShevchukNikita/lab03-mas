"""Базова лінія: один агент виконує роботу всієї команди Planning Poker за один виклик."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm
from pydantic import BaseModel

from .agents import LANGUAGE
from .schemas import EstimatorOutput, ModeratorVerdict


class SoloResult(BaseModel):
    dev_estimate: EstimatorOutput
    qa_estimate: EstimatorOutput
    security_estimate: EstimatorOutput
    verdict: ModeratorVerdict


def build_solo_agent(model: BaseLlm | str) -> Agent:
    return Agent(
        name="solo",
        model=model,
        instruction=f"""
You are an entire Scrum Planning Poker team in one person (no external knowledge base).
For the software engineering task below, produce:
1) dev_estimate (Backend/AI Developer perspective);
2) qa_estimate (QA/Eval Engineer perspective);
3) security_estimate (Security Engineer perspective);
4) verdict (Moderator summary and agreed final estimate).

Use ONLY Fibonacci story points (1, 2, 3, 5, 8, 13, 21), include 1-4 concrete risks per role,
and leave kb_refs empty since you have no knowledge base access.
{LANGUAGE}
""",
        output_schema=SoloResult,
        output_key="solo",
    )
