"""Persistent Memory System for JARVIS.

Manages JARVIS.md file for storing user preferences, context, and notes.
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class PersistentMemory:
    """Manages JARVIS persistent memory (JARVIS.md file)."""

    def __init__(self, memory_file: Path = None):
        """Initialize persistent memory.

        Args:
            memory_file: Path to JARVIS.md file (default: .jarvis/JARVIS.md)
        """
        if memory_file is None:
            # Default location: .jarvis/JARVIS.md in current directory
            memory_file = Path.cwd() / ".jarvis" / "JARVIS.md"

        self.memory_file = Path(memory_file)
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)

        # Create default if doesn't exist
        if not self.memory_file.exists():
            self._create_default_memory()

        logger.info(f"Persistent memory initialized: {self.memory_file}")

    def _create_default_memory(self):
        """Create default JARVIS.md template."""
        default_content = """# JARVIS - Memoria Persistente

> Este archivo almacena el contexto y preferencias de JARVIS para recordar entre sesiones.

---

## 👤 Usuario

**Nombre:** [Tu nombre]
**Preferencias:** [Tus preferencias]

---

## 📂 Directorios Importantes

- Proyectos: `[Ruta a tus proyectos]`
- Documentos: `[Ruta a documentos]`

---

## ⚙️ Preferencias

### Idioma
- **Principal:** Español

### Comunicación
- Explicaciones concisas y directas

---

## 📝 Notas de Sesión

### {date}
- Primera sesión con JARVIS

---

**Última actualización:** {date}
**Versión JARVIS:** 1.0
""".format(date=datetime.now().strftime("%Y-%m-%d"))

        self.memory_file.write_text(default_content, encoding='utf-8')
        logger.info("Created default JARVIS.md template")

    def load_memory(self) -> str:
        """Load memory content from file.

        Returns:
            Memory content as string
        """
        try:
            content = self.memory_file.read_text(encoding='utf-8')
            logger.debug(f"Loaded memory: {len(content)} chars")
            return content
        except Exception as e:
            logger.error(f"Error loading memory: {e}")
            return ""

    def append_note(self, note: str, category: str = "Notas de Sesión"):
        """Append a note to the memory file.

        Args:
            note: Note text to append
            category: Category section to append to (default: "Notas de Sesión")
        """
        try:
            content = self.load_memory()

            # Find the category section
            section_marker = f"## 📝 {category}"
            if section_marker not in content:
                # Create section if doesn't exist
                content += f"\n\n{section_marker}\n\n"

            # Add timestamped note
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            new_note = f"### {timestamp}\n{note}\n\n"

            # Insert after section marker
            parts = content.split(section_marker)
            if len(parts) == 2:
                # Find next section or end
                rest = parts[1]
                next_section_idx = rest.find("\n## ")
                if next_section_idx > 0:
                    before_next = rest[:next_section_idx]
                    after_next = rest[next_section_idx:]
                    updated = parts[0] + section_marker + before_next + new_note + after_next
                else:
                    updated = parts[0] + section_marker + rest + new_note
            else:
                updated = content + new_note

            self.memory_file.write_text(updated, encoding='utf-8')
            logger.info(f"Appended note to {category}")

        except Exception as e:
            logger.error(f"Error appending note: {e}")

    def update_section(self, section: str, content: str):
        """Update a specific section in memory.

        Args:
            section: Section name (e.g., "Preferencias")
            content: New content for section
        """
        try:
            memory = self.load_memory()

            section_marker = f"## ⚙️ {section}"
            if section_marker not in memory:
                logger.warning(f"Section '{section}' not found")
                return

            # Replace section content
            parts = memory.split(section_marker)
            if len(parts) == 2:
                rest = parts[1]
                next_section_idx = rest.find("\n## ")
                if next_section_idx > 0:
                    after_section = rest[next_section_idx:]
                    updated = parts[0] + section_marker + "\n\n" + content + "\n" + after_section
                else:
                    updated = parts[0] + section_marker + "\n\n" + content + "\n"

                self.memory_file.write_text(updated, encoding='utf-8')
                logger.info(f"Updated section: {section}")

        except Exception as e:
            logger.error(f"Error updating section: {e}")

    def get_context_summary(self) -> str:
        """Get a summary of memory for LLM context.

        Returns:
            Condensed memory summary for LLM prompts
        """
        try:
            full_memory = self.load_memory()

            # Extract key sections
            summary_parts = []

            # Extract user info
            if "## 👤 Usuario" in full_memory:
                user_section = full_memory.split("## 👤 Usuario")[1].split("## ")[0]
                summary_parts.append(f"Usuario: {user_section.strip()[:200]}")

            # Extract important directories
            if "## 📂 Directorios Importantes" in full_memory:
                dirs_section = full_memory.split("## 📂 Directorios Importantes")[1].split("## ")[0]
                summary_parts.append(f"Directorios: {dirs_section.strip()[:300]}")

            # Extract preferences
            if "## ⚙️ Preferencias" in full_memory:
                prefs_section = full_memory.split("## ⚙️ Preferencias")[1].split("## ")[0]
                summary_parts.append(f"Preferencias: {prefs_section.strip()[:200]}")

            summary = "\n\n".join(summary_parts)
            return summary[:1000]  # Limit to 1000 chars for context

        except Exception as e:
            logger.error(f"Error generating context summary: {e}")
            return ""

    def add_directory(self, path: str, description: str = None):
        """Add a directory to the important directories list.

        Args:
            path: Directory path
            description: Optional description
        """
        try:
            content = self.load_memory()

            section_marker = "### Directorios Frecuentes"
            if section_marker not in content:
                section_marker = "## 📂 Directorios Importantes"

            if section_marker in content:
                parts = content.split(section_marker)
                if len(parts) == 2:
                    rest = parts[1]
                    next_section_idx = rest.find("\n## ")

                    new_entry = f"- {description or Path(path).name}: `{path}`\n"

                    if next_section_idx > 0:
                        before_next = rest[:next_section_idx]
                        after_next = rest[next_section_idx:]
                        updated = parts[0] + section_marker + before_next + new_entry + after_next
                    else:
                        updated = parts[0] + section_marker + rest + new_entry

                    self.memory_file.write_text(updated, encoding='utf-8')
                    logger.info(f"Added directory to memory: {path}")

        except Exception as e:
            logger.error(f"Error adding directory: {e}")

    def get_memory_stats(self) -> dict[str, Any]:
        """Get statistics about memory file.

        Returns:
            Dict with stats (size, sections, last_modified)
        """
        try:
            content = self.load_memory()
            stat = self.memory_file.stat()

            return {
                "file_path": str(self.memory_file),
                "size_bytes": stat.st_size,
                "size_kb": stat.st_size / 1024,
                "last_modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "sections": content.count("## "),
                "lines": len(content.splitlines()),
                "chars": len(content)
            }

        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {}

    def save_app_preference(self, query: str, chosen_path: str, resource_type: str):
        """Save user's app/resource preference for a given query.

        Args:
            query: Original query (e.g., "cysa")
            chosen_path: Chosen resource path
            resource_type: Type of resource ('native_app', 'directory', 'web_service', 'file')
        """
        try:
            content = self.load_memory()

            # Create section if it doesn't exist
            section_marker = "## 🎯 Preferencias de Aplicaciones"
            if section_marker not in content:
                # Add section before "Notas de Sesión" or at the end
                if "## 📝 Notas de Sesión" in content:
                    parts = content.split("## 📝 Notas de Sesión")
                    content = parts[0] + f"\n{section_marker}\n\n---\n\n## 📝 Notas de Sesión" + parts[1]
                else:
                    content += f"\n\n{section_marker}\n\n---\n\n"

            # Find preferences section
            parts = content.split(section_marker)
            if len(parts) == 2:
                rest = parts[1]
                next_section_idx = rest.find("\n## ")

                # Parse existing preferences
                import json
                prefs_dict = {}

                # Look for existing JSON block
                if "```json" in rest:
                    json_start = rest.find("```json") + 7
                    json_end = rest.find("```", json_start)
                    if json_end > json_start:
                        try:
                            prefs_dict = json.loads(rest[json_start:json_end].strip())
                        except:
                            pass

                # Update preference (increment count if exists)
                if query not in prefs_dict:
                    prefs_dict[query] = {
                        "path": chosen_path,
                        "type": resource_type,
                        "count": 1,
                        "last_used": datetime.now().isoformat()
                    }
                else:
                    # Same choice: increment count
                    if prefs_dict[query]["path"] == chosen_path:
                        prefs_dict[query]["count"] += 1
                    else:
                        # Different choice: reset to new preference
                        prefs_dict[query] = {
                            "path": chosen_path,
                            "type": resource_type,
                            "count": 1,
                            "last_used": datetime.now().isoformat()
                        }
                    prefs_dict[query]["last_used"] = datetime.now().isoformat()

                # Format as JSON
                prefs_json = json.dumps(prefs_dict, indent=2, ensure_ascii=False)
                new_section = f"\n```json\n{prefs_json}\n```\n"

                # Reconstruct content
                if next_section_idx > 0:
                    after_next = rest[next_section_idx:]
                    updated = parts[0] + section_marker + new_section + "\n" + after_next
                else:
                    updated = parts[0] + section_marker + new_section + "\n"

                self.memory_file.write_text(updated, encoding='utf-8')
                logger.info(f"Saved app preference: {query} -> {chosen_path} (count: {prefs_dict[query]['count']})")

        except Exception as e:
            logger.error(f"Error saving app preference: {e}")
            import traceback
            traceback.print_exc()

    def get_app_preference(self, query: str) -> dict[str, Any] | None:
        """Get saved app preference for a query.

        Args:
            query: Query to lookup

        Returns:
            Preference dict or None if not found
        """
        try:
            content = self.load_memory()

            section_marker = "## 🎯 Preferencias de Aplicaciones"
            if section_marker not in content:
                return None

            # Extract JSON block
            parts = content.split(section_marker)
            if len(parts) == 2:
                rest = parts[1]
                if "```json" in rest:
                    json_start = rest.find("```json") + 7
                    json_end = rest.find("```", json_start)
                    if json_end > json_start:
                        import json
                        prefs_dict = json.loads(rest[json_start:json_end].strip())
                        return prefs_dict.get(query)

            return None

        except Exception as e:
            logger.error(f"Error getting app preference: {e}")
            return None
