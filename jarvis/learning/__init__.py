"""Pattern Learning System for JARVIS.

Auto-learns user patterns, aliases, and preferences to provide
personalized and intelligent command interpretation.

Components:
- UserAliasRegistry: Learn and resolve custom aliases (yt → youtube)
- CommandPatternMatcher: Normalize commands (abre X → X)
- PreferenceLearner: Learn implicit preferences (youtube → chrome)
- SemanticMatcher: ML-based semantic similarity (optional)
"""

from .alias_registry import UserAliasRegistry
from .pattern_learner import PatternLearner
from .pattern_matcher import CommandPatternMatcher
from .preference_learner import PreferenceLearner

__all__ = [
    'UserAliasRegistry',
    'CommandPatternMatcher',
    'PreferenceLearner',
    'PatternLearner',
]
