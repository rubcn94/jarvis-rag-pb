"""Graph node functions for the JARVIS LangGraph pipeline.

Each node receives the full JarvisState and returns a partial dict with
only the keys it updates.  LangGraph merges these automatically.

Node execution order (typical):
  nlu → router → (rag | tools | sub_agent | direct) → synthesize → END
"""

import json
import logging
import re
from typing import Any

from jarvis.graph.state import JarvisState

# Optional heavy deps — imported at module level so tests can patch them
try:
    from rag_pipeline import RAGPipeline
except Exception:
    RAGPipeline = None  # type: ignore[assignment,misc]

try:
    from jarvis.rasa_integration import get_rasa_adapter
except Exception:
    get_rasa_adapter = None  # type: ignore[assignment]

try:
    from jarvis.tools import ToolRegistry
except Exception:
    ToolRegistry = None  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# NLU node
# ---------------------------------------------------------------------------

# Lightweight regex fallback intent patterns (no Rasa required)
_INTENT_PATTERNS: list[tuple[str, re.Pattern]] = [
    (
        "search_rag",
        re.compile(r"\b(busca|search|encuentra|find|qué (sabes|dice)|what do you know)\b", re.I),
    ),
    (
        "ingest_document",
        re.compile(
            r"\b(ingiere|ingest|añade|add|indexa|index)\b.*\b(doc|archivo|file|pdf)\b", re.I
        ),
    ),
    (
        "read_file",
        re.compile(r"\b(lee|read|abre|open|muestra|show)\b.*\b(archivo|file|fichero)\b", re.I),
    ),
    ("list_directory", re.compile(r"\b(lista|list|dir|ls)\b", re.I)),
    ("git_status", re.compile(r"\b(git\s*status|estado\s*git|cambios\s*pendientes)\b", re.I)),
    ("git_commit", re.compile(r"\b(commit|confirmar cambios)\b", re.I)),
    ("system_info", re.compile(r"\b(sistema|system|cpu|ram|memoria|memory|disk|disco)\b", re.I)),
    ("web_search", re.compile(r"\b(busca en web|google|web search|navega|browse)\b", re.I)),
    ("research", re.compile(r"\b(investiga|research|analiza|analyze|resume|summarize)\b", re.I)),
    (
        "code_task",
        re.compile(
            r"\b(escribe código|write code|implementa|implement|refactoriza|refactor)\b", re.I
        ),
    ),
    ("schedule", re.compile(r"\b(agenda|schedule|recuérda|remind|calendario|calendar)\b", re.I)),
    ("greeting", re.compile(r"^(hola|hi|hello|hey|buenos días|good morning)\b", re.I)),
    ("farewell", re.compile(r"\b(adiós|bye|chao|hasta luego|goodbye)\b", re.I)),
]

_TOOL_INTENTS = {
    "read_file",
    "list_directory",
    "git_status",
    "git_commit",
    "system_info",
    "web_search",
    "ingest_document",
}
_RAG_INTENTS = {"search_rag"}
_SUB_AGENT_INTENTS = {
    "research": "researcher",
    "code_task": "coder",
    "schedule": "scheduler",
}


async def nlu_node(state: JarvisState) -> dict[str, Any]:
    """NLU: classify intent + extract entities from user_input.

    Tries Rasa first; falls back to regex patterns.
    """
    text = state.get("user_input", "")
    if not text:
        return {"intent": "unknown", "entities": {}, "nlu_confidence": 0.0, "nlu_backend": "none"}

    # Try Rasa adapter if available
    try:
        adapter = get_rasa_adapter() if get_rasa_adapter else None
        if adapter and adapter.is_available():
            result = await adapter.parse_async(text)
            if result and result.get("intent", {}).get("confidence", 0) >= 0.60:
                return {
                    "intent": result["intent"]["name"],
                    "entities": {e["entity"]: e["value"] for e in result.get("entities", [])},
                    "nlu_confidence": result["intent"]["confidence"],
                    "nlu_backend": "rasa",
                }
    except Exception:
        pass

    # Regex fallback
    for intent_name, pattern in _INTENT_PATTERNS:
        if pattern.search(text):
            return {
                "intent": intent_name,
                "entities": {},
                "nlu_confidence": 0.75,
                "nlu_backend": "regex",
            }

    return {
        "intent": "general_query",
        "entities": {},
        "nlu_confidence": 0.5,
        "nlu_backend": "regex",
    }


# ---------------------------------------------------------------------------
# Router node
# ---------------------------------------------------------------------------


async def router_node(state: JarvisState) -> dict[str, Any]:
    """Decide which branch to take based on intent."""
    intent = state.get("intent", "general_query")

    if intent in _RAG_INTENTS:
        return {"route": "rag"}
    if intent in _TOOL_INTENTS:
        return {"route": "tools"}
    if intent in _SUB_AGENT_INTENTS:
        return {"route": "sub_agent", "sub_agent": _SUB_AGENT_INTENTS[intent]}

    return {"route": "direct"}


def route_logic(state: JarvisState) -> str:
    """Conditional edge: return the next node name from router decision."""
    return state.get("route", "direct")


# ---------------------------------------------------------------------------
# RAG node
# ---------------------------------------------------------------------------


async def rag_node(state: JarvisState) -> dict[str, Any]:
    """Query the RAG pipeline and collect relevant chunks."""
    query = state.get("user_input", "")
    results: list[dict[str, Any]] = []

    try:
        if RAGPipeline is None:
            raise ImportError("RAGPipeline not available")
        pipeline = RAGPipeline()
        raw = pipeline.query(query, top_k=5)
        results = [
            {
                "content": r.get("content", ""),
                "score": r.get("score", 0.0),
                "source": r.get("source", ""),
            }
            for r in (raw if isinstance(raw, list) else [])
        ]
        logger.info("RAG returned %d chunks for query: %r", len(results), query[:60])
    except Exception as exc:
        logger.warning("RAG node error: %s", exc)
        results = []

    return {"rag_results": results}


# ---------------------------------------------------------------------------
# Tools node
# ---------------------------------------------------------------------------


async def tools_node(state: JarvisState) -> dict[str, Any]:
    """Execute the appropriate JARVIS tool based on intent + entities."""
    intent = state.get("intent", "")
    entities = state.get("entities", {})
    tool_results: list[dict[str, Any]] = []

    _INTENT_TO_TOOL = {
        "read_file": ("read_file", {"path": entities.get("path", entities.get("file", ""))}),
        "list_directory": ("list_directory", {"path": entities.get("path", ".")}),
        "git_status": ("git_status", {}),
        "git_commit": ("git_commit", {"message": entities.get("message", "auto commit")}),
        "system_info": ("system_info", {}),
        "ingest_document": (
            "ingest_document",
            {"source": entities.get("source", entities.get("path", ""))},
        ),
        "web_search": ("web_browser", {"url": entities.get("query", entities.get("url", ""))}),
    }

    if intent not in _INTENT_TO_TOOL:
        return {"tool_results": [], "error": f"No tool mapping for intent: {intent}"}

    tool_name, params = _INTENT_TO_TOOL[intent]

    try:
        if ToolRegistry is None:
            raise ImportError("ToolRegistry not available")
        registry = ToolRegistry()
        # Tools need to be registered; try via MCP client stub or direct call
        result = registry.execute_tool(tool_name, skip_security=True, **params)
        tool_results.append(
            {
                "tool": tool_name,
                "success": result.success,
                "data": result.data,
                "error": result.error,
            }
        )
    except Exception as exc:
        logger.warning("Tool node error for %r: %s", tool_name, exc)
        tool_results.append({"tool": tool_name, "success": False, "error": str(exc)})

    return {"tool_results": tool_results}


# ---------------------------------------------------------------------------
# Synthesize node  (LLM-powered or template fallback)
# ---------------------------------------------------------------------------


async def synthesize_node(state: JarvisState) -> dict[str, Any]:
    """Compose the final response from RAG/tool results.

    Uses the configured LLM if available; otherwise builds a plain-text
    template response so the graph is fully functional without a cloud API key.
    """
    intent = state.get("intent", "general_query")
    user_input = state.get("user_input", "")
    rag_results = state.get("rag_results", [])
    tool_results = state.get("tool_results", [])
    error = state.get("error")

    # --- try LLM synthesis ---
    try:
        response = await _llm_synthesize(user_input, intent, rag_results, tool_results)
        if response:
            return {
                "final_response": response,
                "conversation_history": [
                    {"role": "user", "content": user_input},
                    {"role": "assistant", "content": response},
                ],
            }
    except Exception as exc:
        logger.debug("LLM synthesis unavailable: %s", exc)

    # --- template fallback ---
    response = _template_response(intent, user_input, rag_results, tool_results, error)
    return {
        "final_response": response,
        "conversation_history": [
            {"role": "user", "content": user_input},
            {"role": "assistant", "content": response},
        ],
    }


async def _llm_synthesize(
    user_input: str,
    intent: str,
    rag_results: list[dict],
    tool_results: list[dict],
) -> str | None:
    """Try Anthropic / OpenAI for synthesis; return None if unavailable."""
    context_parts = []
    if rag_results:
        context_parts.append(
            "Retrieved context:\n" + "\n---\n".join(r["content"] for r in rag_results[:3])
        )
    if tool_results:
        context_parts.append(
            "Tool results:\n" + json.dumps(tool_results, ensure_ascii=False, default=str)
        )

    system_prompt = (
        "You are JARVIS, a helpful AI assistant. "
        "Answer the user concisely, using the provided context when available. "
        "Respond in the same language as the user."
    )
    user_prompt = user_input
    if context_parts:
        user_prompt = "\n\n".join(context_parts) + "\n\nUser question: " + user_input

    # Try Anthropic
    try:
        import anthropic

        client = anthropic.Anthropic()
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=512,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return msg.content[0].text
    except Exception:
        pass

    # Try OpenAI
    try:
        import openai

        client = openai.OpenAI()
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            max_tokens=512,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return resp.choices[0].message.content
    except Exception:
        pass

    return None


def _template_response(
    intent: str,
    user_input: str,
    rag_results: list[dict],
    tool_results: list[dict],
    error: str | None,
) -> str:
    """Build a plain-text response without an LLM."""
    if error:
        return f"[Error] {error}"

    if rag_results:
        top = rag_results[0]
        return f"[RAG] {top.get('content', '')[:400]}"

    if tool_results:
        r = tool_results[0]
        if r.get("success"):
            data = r.get("data", "")
            text = (
                json.dumps(data, ensure_ascii=False, default=str)
                if not isinstance(data, str)
                else data
            )
            return f"[{r['tool']}] {text[:400]}"
        return f"[{r['tool']} error] {r.get('error', 'unknown error')}"

    # Generic
    greetings = {"greeting", "farewell", "general_query"}
    if intent in greetings:
        return "Hola, soy JARVIS. ¿En qué puedo ayudarte?"

    return (
        f"Entendido: {user_input}. (LLM no configurado — añade ANTHROPIC_API_KEY o OPENAI_API_KEY)"
    )
