"""Professional console UI for JARVIS - Inspired by Claude's clean interface."""
import sys
from typing import Any


class Colors:
    """ANSI color codes for professional terminal UI."""
    # Base colors (professional palette)
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # Primary colors (Claude-inspired)
    PRIMARY = "\033[38;2;198;139;98m"      # Warm tan/beige
    SECONDARY = "\033[38;2;140;122;106m"   # Muted brown
    ACCENT = "\033[38;2;255;165;0m"        # Orange accent

    # Semantic colors
    SUCCESS = "\033[38;2;76;175;80m"       # Green
    ERROR = "\033[38;2;244;67;54m"         # Red
    WARNING = "\033[38;2;255;152;0m"       # Orange
    INFO = "\033[38;2;33;150;243m"         # Blue

    # Text colors
    TEXT_PRIMARY = "\033[38;2;255;255;255m"   # White
    TEXT_SECONDARY = "\033[38;2;180;180;180m" # Light gray
    TEXT_DIM = "\033[38;2;120;120;120m"       # Dark gray

    # Background colors
    BG_DARK = "\033[48;2;30;30;30m"
    BG_LIGHT = "\033[48;2;50;50;50m"
    BG_ACCENT = "\033[48;2;60;50;45m"


class Icons:
    """Unicode icons for visual feedback (fallback to ASCII if needed)."""
    USER = "[U]"
    ASSISTANT = "[J]"
    SUCCESS = "[+]"
    ERROR = "[X]"
    WARNING = "[!]"
    INFO = "[i]"
    ARROW_RIGHT = ">"
    ARROW_LEFT = "<"
    BULLET = "*"
    PROCESSING = "..."
    SPARKLE = "*"
    FOLDER = "[D]"
    FILE = "[F]"
    WEB = "[W]"
    APP = "[A]"
    SEARCH = "[?]"


class Console:
    """Professional console interface for JARVIS."""

    def __init__(self, use_colors: bool = True):
        """Initialize console.

        Args:
            use_colors: Enable ANSI colors (disable for non-terminal output)
        """
        self.use_colors = use_colors and sys.stdout.isatty()

    def _safe_print(self, text: str):
        """Safely print text, handling encoding errors."""
        try:
            print(text)
        except UnicodeEncodeError:
            # Fallback: replace problematic characters
            print(text.encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8'))

    def _apply_color(self, text: str, color: str) -> str:
        """Apply color if enabled."""
        if not self.use_colors:
            return text
        return f"{color}{text}{Colors.RESET}"

    def print_banner(self):
        """Print JARVIS welcome banner."""
        banner = f"""
{self._apply_color('='*74, Colors.PRIMARY)}
  {self._apply_color('JARVIS', Colors.BOLD + Colors.PRIMARY)} - {self._apply_color('Just A Rather Very Intelligent System', Colors.TEXT_SECONDARY)}
{self._apply_color('='*74, Colors.PRIMARY)}

  {self._apply_color('Version:', Colors.TEXT_DIM)} {self._apply_color('2.0', Colors.TEXT_PRIMARY)}  {self._apply_color('|', Colors.TEXT_DIM)}  {self._apply_color('Modo:', Colors.TEXT_DIM)} {self._apply_color('Interactivo', Colors.TEXT_PRIMARY)}

  {self._apply_color('Escribe tu consulta o usa comandos:', Colors.TEXT_SECONDARY)}
    {self._apply_color('/help', Colors.ACCENT)}      - Ver comandos disponibles
    {self._apply_color('/tools', Colors.ACCENT)}     - Listar herramientas
    {self._apply_color('/exit', Colors.ACCENT)}      - Salir

"""
        self._safe_print(banner)

    def print_user_input(self, query: str):
        """Format and print user input."""
        self._safe_print(f"\n{Icons.USER} {self._apply_color('Usuario:', Colors.BOLD + Colors.TEXT_PRIMARY)} {query}")

    def print_processing(self, message: str = "Procesando..."):
        """Show processing indicator."""
        self._safe_print(f"{Icons.PROCESSING} {self._apply_color(message, Colors.TEXT_SECONDARY)}")
        sys.stdout.flush()

    def print_response(self, response: str, role: str = "JARVIS"):
        """Format and print assistant response.

        Args:
            response: Response text
            role: Who's responding (default: JARVIS)
        """
        icon = Icons.ASSISTANT
        color = Colors.PRIMARY

        self._safe_print(f"{icon} {self._apply_color(f'{role}:', Colors.BOLD + color)} {response}\n")

    def print_error(self, error: str):
        """Print error message."""
        self._safe_print(f"{Icons.ERROR} {self._apply_color('Error:', Colors.BOLD + Colors.ERROR)} {error}\n")

    def print_success(self, message: str):
        """Print success message."""
        self._safe_print(f"{Icons.SUCCESS} {self._apply_color(message, Colors.SUCCESS)}\n")

    def print_warning(self, message: str):
        """Print warning message."""
        self._safe_print(f"{Icons.WARNING} {self._apply_color(message, Colors.WARNING)}\n")

    def print_info(self, message: str):
        """Print info message."""
        self._safe_print(f"{Icons.INFO} {self._apply_color(message, Colors.INFO)}\n")

    def print_section_header(self, title: str):
        """Print section header."""
        line = "-" * 70
        self._safe_print(f"\n{self._apply_color(line, Colors.TEXT_DIM)}")
        self._safe_print(f"{self._apply_color(title, Colors.BOLD + Colors.PRIMARY)}")
        self._safe_print(f"{self._apply_color(line, Colors.TEXT_DIM)}\n")

    def print_options(self, question: str, options: list[dict[str, Any]]):
        """Print interactive options menu.

        Args:
            question: Question to ask user
            options: List of options with 'label' and 'value' keys
        """
        # Question header
        self._safe_print(f"\n{Icons.ASSISTANT} {self._apply_color('JARVIS:', Colors.BOLD + Colors.PRIMARY)} {question}\n")

        # Options list (with professional styling)
        for i, opt in enumerate(options, 1):
            label = opt.get('label', f"Opcion {i}")

            # Detect type from label and add appropriate icon
            icon = Icons.BULLET
            # Check directory/folder first (more specific)
            if 'Carpeta:' in label or 'Folder:' in label or 'Directorio:' in label or 'Directory:' in label:
                icon = Icons.FOLDER
            elif 'Web:' in label or 'http' in label.lower():
                icon = Icons.WEB
            elif any(ext in label.lower() for ext in ['.pdf', '.docx', '.txt', '.md', '.py', '.js']):
                icon = Icons.FILE
            elif 'App:' in label or 'Application:' in label:
                icon = Icons.APP

            # Format option with box drawing
            num_text = self._apply_color(f'[{i}]', Colors.BOLD + Colors.ACCENT)
            label_text = self._apply_color(label.replace(f'{i}. ', ''), Colors.TEXT_PRIMARY)

            self._safe_print(f"  {num_text} {icon} {label_text}")

        # Prompt for selection
        self._safe_print(f"\n{self._apply_color('Elige una opcion [1-' + str(len(options)) + ']:', Colors.TEXT_SECONDARY)} ")
        sys.stdout.flush()

    def print_statistics(self, stats: dict[str, Any]):
        """Print system statistics in formatted layout."""
        self.print_section_header("Estadisticas del Sistema")

        # Tools
        if 'tools' in stats:
            self._safe_print(f"{Icons.APP} {self._apply_color('HERRAMIENTAS:', Colors.BOLD + Colors.PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Total: {self._apply_color(str(stats['tools']['total_tools']), Colors.TEXT_PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Categorias: {self._apply_color(str(stats['tools']['categories']), Colors.TEXT_PRIMARY)}")
            for cat, count in sorted(stats['tools']['tools_by_category'].items()):
                self._safe_print(f"    {self._apply_color('>', Colors.TEXT_DIM)} {cat}: {self._apply_color(str(count), Colors.TEXT_SECONDARY)}")
            self._safe_print("")

        # Memory
        if 'memory' in stats:
            self._safe_print(f"{Icons.SPARKLE} {self._apply_color('MEMORIA:', Colors.BOLD + Colors.PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Mensajes: {self._apply_color(str(stats['memory']['messages']), Colors.TEXT_PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Buffer size: {self._apply_color(str(stats['memory']['buffer_size']), Colors.TEXT_PRIMARY)}")
            self._safe_print("")

        # Security
        if 'security' in stats:
            self._safe_print(f"{Icons.SUCCESS} {self._apply_color('SEGURIDAD:', Colors.BOLD + Colors.PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Nivel: {self._apply_color(stats['security']['permission_level'], Colors.TEXT_PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Audit log: {self._apply_color('Activo' if stats['security']['audit_enabled'] else 'Inactivo', Colors.SUCCESS if stats['security']['audit_enabled'] else Colors.ERROR)}")
            self._safe_print("")

        # RAG
        if 'rag' in stats:
            self._safe_print(f"{Icons.SEARCH} {self._apply_color('RAG:', Colors.BOLD + Colors.PRIMARY)}")
            self._safe_print(f"  {Icons.BULLET} Estado: {self._apply_color('Habilitado' if stats['rag']['enabled'] else 'Deshabilitado', Colors.SUCCESS if stats['rag']['enabled'] else Colors.TEXT_DIM)}")
            self._safe_print(f"  {Icons.BULLET} Disponible: {self._apply_color('Si' if stats['rag']['available'] else 'No', Colors.SUCCESS if stats['rag']['available'] else Colors.WARNING)}")
            self._safe_print("")

    def print_tools_list(self, tools: list[dict[str, Any]]):
        """Print available tools in categorized format."""
        self.print_section_header("Herramientas Disponibles")

        # Group by category
        categories = {}
        for tool in tools:
            cat = tool.get('category', 'general')
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(tool)

        # Print by category
        for category in sorted(categories.keys()):
            self._safe_print(f"\n{Icons.FOLDER} {self._apply_color(category.upper(), Colors.BOLD + Colors.PRIMARY)}")

            for tool in categories[category]:
                name = tool.get('name', 'unknown')
                desc = tool.get('description', 'Sin descripcion')
                perm = tool.get('required_permission', 'unknown')

                self._safe_print(f"  {Icons.BULLET} {self._apply_color(name, Colors.ACCENT)}")
                self._safe_print(f"    {self._apply_color(desc, Colors.TEXT_SECONDARY)}")
                self._safe_print(f"    {self._apply_color(f'Permisos: {perm}', Colors.TEXT_DIM)}")

        self._safe_print(f"\n{self._apply_color(f'Total: {len(tools)} herramientas en {len(categories)} categorias', Colors.TEXT_SECONDARY)}\n")

    def print_help(self):
        """Print comprehensive help message."""
        help_text = f"""
{self._apply_color('='*71, Colors.PRIMARY)}
                            {self._apply_color('JARVIS - AYUDA', Colors.BOLD + Colors.PRIMARY)}
{self._apply_color('='*71, Colors.PRIMARY)}

{Icons.SPARKLE} {self._apply_color('EJEMPLOS DE CONSULTAS:', Colors.BOLD + Colors.PRIMARY)}

  {Icons.APP} {self._apply_color('Abrir aplicaciones y directorios:', Colors.TEXT_SECONDARY)}
    {Icons.ARROW_RIGHT} "abre netflix"
    {Icons.ARROW_RIGHT} "abre claude"
    {Icons.ARROW_RIGHT} "abre la carpeta proyectos"

  {Icons.FOLDER} {self._apply_color('Operaciones de archivos:', Colors.TEXT_SECONDARY)}
    {Icons.ARROW_RIGHT} "lee el archivo README.md"
    {Icons.ARROW_RIGHT} "lista los archivos .py"
    {Icons.ARROW_RIGHT} "info del archivo config.json"

  {Icons.SEARCH} {self._apply_color('Búsquedas:', Colors.TEXT_SECONDARY)}
    {Icons.ARROW_RIGHT} "busca archivos llamados 'test'"
    {Icons.ARROW_RIGHT} "encuentra 'import logging' en Python"

  {Icons.INFO} {self._apply_color('Sistema:', Colors.TEXT_SECONDARY)}
    {Icons.ARROW_RIGHT} "¿cuál es el uso de CPU?"
    {Icons.ARROW_RIGHT} "muestra la memoria del sistema"

{Icons.ASSISTANT} {self._apply_color('COMANDOS ESPECIALES:', Colors.BOLD + Colors.PRIMARY)}

  {self._apply_color('/help', Colors.ACCENT)}          - Mostrar esta ayuda
  {self._apply_color('/tools', Colors.ACCENT)}         - Listar herramientas disponibles
  {self._apply_color('/stats', Colors.ACCENT)}         - Mostrar estadísticas del sistema
  {self._apply_color('/history [N]', Colors.ACCENT)}   - Ver últimos N mensajes (default: 10)
  {self._apply_color('/clear', Colors.ACCENT)}         - Limpiar historial de conversación
  {self._apply_color('/debug', Colors.ACCENT)}         - Alternar modo debug
  {self._apply_color('/exit, /quit', Colors.ACCENT)}   - Salir de JARVIS

{Icons.SUCCESS} {self._apply_color('CARACTERÍSTICAS:', Colors.BOLD + Colors.PRIMARY)}

  {Icons.BULLET} 9 herramientas integradas (archivos, sistema, búsqueda)
  {Icons.BULLET} Detección automática de intención con NLU
  {Icons.BULLET} Seguridad integrada (archivos sensibles bloqueados)
  {Icons.BULLET} Memoria conversacional persistente
  {Icons.BULLET} RAG para búsqueda de documentación

{self._apply_color('='*71, Colors.PRIMARY)}
"""
        self._safe_print(help_text)

    def prompt(self, text: str = "JARVIS> ") -> str:
        """Get user input with styled prompt.

        Args:
            text: Prompt text

        Returns:
            User input string
        """
        prompt_text = self._apply_color(text, Colors.BOLD + Colors.PRIMARY)
        return input(prompt_text).strip()
