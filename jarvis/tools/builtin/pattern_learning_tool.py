"""Pattern Learning Tool - Manage learned patterns and aliases.

Allows user to:
- Teach aliases: "aprende que yt es youtube"
- View aliases: "muestra mis aliases"
- Remove aliases: "olvida alias yt"
- View stats: "estadísticas de aprendizaje"
"""

import logging

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)


class PatternLearningTool(BaseTool):
    """Manage pattern learning system."""

    def __init__(self, pattern_learner=None):
        """Initialize tool.

        Args:
            pattern_learner: PatternLearner instance (injected by orchestrator)
        """
        super().__init__()
        self.pattern_learner = pattern_learner

    @property
    def name(self) -> str:
        return "pattern_learning"

    @property
    def description(self) -> str:
        return ("Gestiona el sistema de aprendizaje: aliases, preferencias, estadísticas. "
                "Ejemplos: 'yt es youtube', 'muestra aliases', 'estadísticas'")

    def parameters(self) -> list:
        return [
            ToolParameter(
                name="action",
                type=ParameterType.STRING,
                description="Acción: 'learn', 'list', 'remove', 'stats', 'export'",
                required=True
            ),
            ToolParameter(
                name="alias",
                type=ParameterType.STRING,
                description="Alias corto (ej: 'yt')",
                required=False
            ),
            ToolParameter(
                name="canonical",
                type=ParameterType.STRING,
                description="Forma completa (ej: 'youtube')",
                required=False
            ),
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.READ  # Safe operation

    @property
    def category(self) -> str:
        return "system"

    def execute(
        self,
        action: str,
        alias: str = None,
        canonical: str = None
    ) -> ToolResult:
        """Execute pattern learning action.

        Args:
            action: Action to perform
            alias: Optional alias
            canonical: Optional canonical form

        Returns:
            ToolResult with operation result
        """
        if not self.pattern_learner:
            return ToolResult(
                success=False,
                error="PatternLearner not initialized"
            )

        action_lower = action.lower().strip()

        try:
            # LEARN: Teach new alias
            if action_lower in ['learn', 'aprende', 'teach']:
                if not alias or not canonical:
                    return ToolResult(
                        success=False,
                        error="Se requieren 'alias' y 'canonical' para aprender"
                    )

                success = self.pattern_learner.learn_alias(
                    alias=alias,
                    canonical=canonical,
                    confidence=1.0,
                    source='manual'
                )

                if success:
                    return ToolResult(
                        success=True,
                        data={
                            "action": "learned",
                            "alias": alias,
                            "canonical": canonical,
                            "message": f"✓ Aprendido: '{alias}' → '{canonical}'"
                        }
                    )
                else:
                    return ToolResult(
                        success=False,
                        error=f"No se pudo aprender alias '{alias}'"
                    )

            # LIST: Show all aliases
            elif action_lower in ['list', 'lista', 'show', 'muestra']:
                aliases = self.pattern_learner.alias_registry.get_all_aliases()

                if not aliases:
                    return ToolResult(
                        success=True,
                        data={
                            "action": "list",
                            "aliases": {},
                            "message": "No hay aliases aprendidos"
                        }
                    )

                # Format for display
                formatted = []
                for alias_name, data in sorted(aliases.items()):
                    formatted.append({
                        "alias": alias_name,
                        "canonical": data["canonical"],
                        "usage_count": data.get("usage_count", 0),
                        "confidence": data.get("confidence", 1.0),
                        "source": data.get("source", "unknown")
                    })

                return ToolResult(
                    success=True,
                    data={
                        "action": "list",
                        "aliases": formatted,
                        "total": len(formatted),
                        "message": f"Se encontraron {len(formatted)} aliases"
                    }
                )

            # REMOVE: Delete alias
            elif action_lower in ['remove', 'delete', 'forget', 'olvida']:
                if not alias:
                    return ToolResult(
                        success=False,
                        error="Se requiere 'alias' para eliminar"
                    )

                success = self.pattern_learner.alias_registry.remove_alias(alias)

                if success:
                    return ToolResult(
                        success=True,
                        data={
                            "action": "removed",
                            "alias": alias,
                            "message": f"✓ Eliminado alias: '{alias}'"
                        }
                    )
                else:
                    return ToolResult(
                        success=False,
                        error=f"No se encontró alias '{alias}'"
                    )

            # STATS: Show statistics
            elif action_lower in ['stats', 'statistics', 'estadisticas']:
                stats = self.pattern_learner.get_stats()

                return ToolResult(
                    success=True,
                    data={
                        "action": "stats",
                        "stats": stats,
                        "message": "Estadísticas del sistema de aprendizaje"
                    }
                )

            # EXPORT: Export all knowledge
            elif action_lower in ['export', 'exportar']:
                knowledge = self.pattern_learner.export_knowledge()

                return ToolResult(
                    success=True,
                    data={
                        "action": "export",
                        "knowledge": knowledge,
                        "message": "Conocimiento exportado"
                    }
                )

            # SUGGEST: Get suggestions for a query
            elif action_lower in ['suggest', 'sugerir']:
                if not alias:  # Using 'alias' param as query
                    return ToolResult(
                        success=False,
                        error="Se requiere query para sugerir"
                    )

                suggestions = self.pattern_learner.suggest_corrections(alias)

                return ToolResult(
                    success=True,
                    data={
                        "action": "suggest",
                        "query": alias,
                        "suggestions": suggestions,
                        "message": f"Encontradas {len(suggestions)} sugerencias"
                    }
                )

            else:
                return ToolResult(
                    success=False,
                    error=f"Acción desconocida: '{action}'. "
                          f"Usa: learn, list, remove, stats, export, suggest"
                )

        except Exception as e:
            logger.error(f"Error in pattern_learning tool: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"Error ejecutando acción: {str(e)}"
            )
