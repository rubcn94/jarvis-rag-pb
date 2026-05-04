r"""Preference Learner - Learn user preferences from behavior.

Learns implicit preferences:
- Preferred browser: youtube → chrome (not brave)
- Preferred mode: youtube → app (not web)
- Preferred time: gym → morning
- Preferred paths: security+ pdf → D:\Recursos\Sec+
"""

import json
import logging
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class PreferenceLearner:
    """Learn and apply user preferences from interaction history."""

    def __init__(self, storage_path: Path | None = None):
        """Initialize preference learner.

        Args:
            storage_path: Path to preferences.json (default: ~/.jarvis/user_preferences.json)
        """
        if storage_path is None:
            jarvis_dir = Path.home() / '.jarvis'
            jarvis_dir.mkdir(exist_ok=True)
            storage_path = jarvis_dir / 'user_preferences.json'

        self.storage_path = Path(storage_path)
        self.preferences: dict[str, dict] = {}
        self.interaction_history: list[dict] = []
        self._load()

    def _load(self):
        """Load preferences from storage."""
        if not self.storage_path.exists():
            logger.info("No existing preferences found, creating new registry")
            self._save()
            return

        try:
            with open(self.storage_path, encoding='utf-8') as f:
                data = json.load(f)
                self.preferences = data.get('preferences', {})
                self.interaction_history = data.get('history', [])[-100:]  # Keep last 100
            logger.info(f"Loaded preferences for {len(self.preferences)} resources")
        except Exception as e:
            logger.error(f"Error loading preferences: {e}")
            self.preferences = {}
            self.interaction_history = []

    def _save(self):
        """Save preferences to storage."""
        try:
            data = {
                'preferences': self.preferences,
                'history': self.interaction_history[-100:],  # Keep last 100
                'last_updated': datetime.now().isoformat()
            }
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.debug(f"Saved preferences for {len(self.preferences)} resources")
        except Exception as e:
            logger.error(f"Error saving preferences: {e}")

    def record_interaction(
        self,
        resource: str,
        choice: dict[str, Any],
        context: dict[str, Any] | None = None
    ):
        """Record an interaction to learn preferences.

        Args:
            resource: Resource name (e.g., "youtube", "chrome")
            choice: What was chosen (e.g., {"browser": "chrome", "mode": "web"})
            context: Optional context (time, location, etc.)
        """
        resource_lower = resource.lower().strip()

        # Record interaction
        interaction = {
            'resource': resource_lower,
            'choice': choice,
            'context': context or {},
            'timestamp': datetime.now().isoformat()
        }
        self.interaction_history.append(interaction)

        # Update preferences
        if resource_lower not in self.preferences:
            self.preferences[resource_lower] = {
                'choices': defaultdict(Counter),
                'total_uses': 0,
                'first_used': datetime.now().isoformat(),
                'last_used': datetime.now().isoformat()
            }

        pref = self.preferences[resource_lower]
        pref['total_uses'] += 1
        pref['last_used'] = datetime.now().isoformat()

        # Count choices
        for key, value in choice.items():
            if 'choices' not in pref:
                pref['choices'] = {}
            if key not in pref['choices']:
                pref['choices'][key] = {}

            value_str = str(value)
            pref['choices'][key][value_str] = pref['choices'][key].get(value_str, 0) + 1

        self._save()
        logger.debug(f"Recorded interaction: {resource} → {choice}")

    def get_preference(
        self,
        resource: str,
        preference_type: str,
        min_confidence: float = 0.7
    ) -> Any | None:
        """Get learned preference for a resource.

        Args:
            resource: Resource name
            preference_type: Type of preference (e.g., "browser", "mode")
            min_confidence: Minimum confidence threshold (0.0-1.0)

        Returns:
            Preferred value or None if no strong preference
        """
        resource_lower = resource.lower().strip()

        if resource_lower not in self.preferences:
            return None

        pref = self.preferences[resource_lower]
        choices = pref.get('choices', {}).get(preference_type, {})

        if not choices:
            return None

        # Calculate confidence (most common / total)
        total = sum(choices.values())
        most_common = max(choices.items(), key=lambda x: x[1])
        confidence = most_common[1] / total

        if confidence >= min_confidence:
            logger.debug(
                f"Found preference: {resource}.{preference_type} = {most_common[0]} "
                f"(confidence: {confidence:.2f})"
            )
            return most_common[0]

        return None

    def get_all_preferences(self, resource: str) -> dict[str, Any]:
        """Get all preferences for a resource.

        Args:
            resource: Resource name

        Returns:
            Dict of preferences with confidence scores
        """
        resource_lower = resource.lower().strip()

        if resource_lower not in self.preferences:
            return {}

        pref = self.preferences[resource_lower]
        choices = pref.get('choices', {})

        result = {}
        for pref_type, values in choices.items():
            if not values:
                continue

            total = sum(values.values())
            most_common = max(values.items(), key=lambda x: x[1])
            confidence = most_common[1] / total

            result[pref_type] = {
                'value': most_common[0],
                'confidence': confidence,
                'alternatives': [
                    {'value': k, 'count': v, 'percentage': v/total}
                    for k, v in sorted(values.items(), key=lambda x: -x[1])
                ]
            }

        return result

    def suggest_based_on_context(
        self,
        resource: str,
        context: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Suggest preferences based on context.

        Args:
            resource: Resource name
            context: Current context (e.g., {"time": "morning"})

        Returns:
            Suggested preferences or None
        """
        resource_lower = resource.lower().strip()

        # Find matching interactions
        matching = [
            i for i in self.interaction_history
            if i['resource'] == resource_lower
            and all(i['context'].get(k) == v for k, v in context.items())
        ]

        if not matching:
            return None

        # Aggregate choices from matching interactions
        aggregated = defaultdict(Counter)
        for interaction in matching:
            for key, value in interaction['choice'].items():
                aggregated[key][str(value)] += 1

        # Build suggestion
        suggestion = {}
        for pref_type, values in aggregated.items():
            total = sum(values.values())
            most_common = max(values.items(), key=lambda x: x[1])
            confidence = most_common[1] / total

            if confidence >= 0.6:  # Lower threshold for context-based
                suggestion[pref_type] = {
                    'value': most_common[0],
                    'confidence': confidence,
                    'based_on': len(matching),
                    'context': context
                }

        return suggestion if suggestion else None

    def get_stats(self) -> dict:
        """Get learning statistics.

        Returns:
            Statistics dict
        """
        if not self.preferences:
            return {
                'total_resources': 0,
                'total_interactions': len(self.interaction_history),
                'most_used': None
            }

        # Most used resource
        most_used = max(
            self.preferences.items(),
            key=lambda x: x[1].get('total_uses', 0)
        )

        # Recently learned
        recently_learned = max(
            self.preferences.items(),
            key=lambda x: x[1].get('first_used', '')
        )

        return {
            'total_resources': len(self.preferences),
            'total_interactions': len(self.interaction_history),
            'most_used': {
                'resource': most_used[0],
                'uses': most_used[1].get('total_uses', 0)
            },
            'recently_learned': {
                'resource': recently_learned[0],
                'first_used': recently_learned[1].get('first_used')
            }
        }

    def clear_resource(self, resource: str) -> bool:
        """Clear preferences for a specific resource.

        Args:
            resource: Resource name

        Returns:
            True if cleared, False if not found
        """
        resource_lower = resource.lower().strip()
        if resource_lower in self.preferences:
            del self.preferences[resource_lower]
            self._save()
            logger.info(f"Cleared preferences for: {resource_lower}")
            return True
        return False

    def export_history(self, resource: str | None = None) -> list[dict]:
        """Export interaction history.

        Args:
            resource: Optional resource filter

        Returns:
            List of interactions
        """
        if resource:
            resource_lower = resource.lower().strip()
            return [i for i in self.interaction_history if i['resource'] == resource_lower]
        return self.interaction_history.copy()
