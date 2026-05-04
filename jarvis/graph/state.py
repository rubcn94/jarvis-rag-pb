"""JarvisState — the shared state dict flowing through the LangGraph."""

from typing import Annotated, Any

from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class JarvisState(TypedDict, total=False):
    """State passed between every node in the JARVIS graph.

    Fields are populated incrementally; nodes only write what they produce.
    """

    # Input
    user_input: str

    # NLU output
    intent: str
    entities: dict[str, Any]
    nlu_confidence: float
    nlu_backend: str  # "rasa" | "regex"

    # Routing decision
    route: str  # "rag" | "tools" | "direct" | "sub_agent"
    sub_agent: str  # "researcher" | "coder" | "scheduler"

    # Tool / RAG results
    tool_results: list[dict[str, Any]]
    rag_results: list[dict[str, Any]]

    # LLM synthesis
    final_response: str

    # Persistent conversation context (updated each turn)
    conversation_history: Annotated[list[dict[str, str]], add_messages]

    # Error propagation
    error: str | None
