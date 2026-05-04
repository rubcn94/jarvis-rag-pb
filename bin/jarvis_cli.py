"""JARVIS Interactive CLI - Text-based interface with full system integration.

Features:
- Natural language queries
- Tool execution (9 built-in tools)
- Search operations
- Conversation history
- Statistics and help
- Debug mode
- Professional UI (Claude-inspired)
"""
import logging
import sys
from pathlib import Path

# Add project root to path (bin/ parent directory)
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import JarvisConfig
from jarvis.orchestrator import JarvisOrchestrator
from jarvis.ui import Console

# Setup logging
logging.basicConfig(
    level=logging.WARNING,  # Quiet by default
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


# Removed: Using Console.print_banner() instead


# Removed: Using Console.print_help() instead


def print_tools(jarvis: JarvisOrchestrator, console: Console):
    """Print available tools."""
    tools = jarvis.list_available_tools()
    tools_info = []

    for tool_name in tools:
        info = jarvis.get_tool_info(tool_name)
        if info:
            tools_info.append(info)

    console.print_tools_list(tools_info)


def print_stats(jarvis: JarvisOrchestrator, console: Console):
    """Print system statistics."""
    stats = jarvis.get_stats()
    console.print_statistics(stats)


def print_history(jarvis: JarvisOrchestrator, count: int = 10):
    """Print conversation history."""
    print(f"\n=== Historial (últimos {count} mensajes) ===\n")

    messages = jarvis.get_conversation_history(count)

    if not messages:
        print("(vacío)")
        return

    for msg in messages:
        role = msg['role'].upper()
        content = msg['content']
        timestamp = msg.get('timestamp', 'N/A')

        print(f"[{timestamp}] {role}:")
        print(f"  {content}\n")


def format_response(response: dict) -> str:
    """Format response for display.

    Args:
        response: Response dict from orchestrator

    Returns:
        Formatted string
    """
    answer = response.get('answer', 'Sin respuesta')
    success = response.get('success', False)

    # Add status indicator
    status = "[OK]" if success else "[ERROR]"

    # Add intent info in debug mode
    intent = response.get('intent', {})
    intent_type = intent.get('type', 'unknown')

    return f"{status} ({intent_type})\n{answer}"


def main():
    """Main CLI loop."""
    # Initialize console UI
    console = Console(use_colors=True)
    console.print_banner()

    # Initialize JARVIS
    console.print_processing("Inicializando JARVIS...")
    try:
        config = JarvisConfig()
        jarvis = JarvisOrchestrator(config)
        console.print_success("JARVIS inicializado correctamente")
    except Exception as e:
        console.print_error(f"No se pudo inicializar JARVIS: {e}")
        return 1

    # Print quick stats
    stats = jarvis.get_stats()
    print(f"  {console._apply_color('→', Colors.TEXT_DIM)} Herramientas: {stats['tools']['total_tools']}")
    print(f"  {console._apply_color('→', Colors.TEXT_DIM)} Permisos: {stats['security']['permission_level']}")
    print(f"  {console._apply_color('→', Colors.TEXT_DIM)} RAG: {'Disponible' if stats['rag']['available'] else 'No disponible'}")
    print()

    debug_mode = False

    # Main loop
    while True:
        try:
            # Prompt
            user_input = console.prompt()

            if not user_input:
                continue

            # Handle special commands
            if user_input.startswith('/'):
                cmd_parts = user_input.split()
                cmd = cmd_parts[0].lower()

                if cmd in ['/exit', '/quit']:
                    console.print_info("Apagando JARVIS... Hasta luego!")
                    break

                elif cmd == '/help':
                    console.print_help()

                elif cmd == '/tools':
                    print_tools(jarvis, console)

                elif cmd == '/stats':
                    print_stats(jarvis, console)

                elif cmd == '/history':
                    count = int(cmd_parts[1]) if len(cmd_parts) > 1 else 10
                    print_history(jarvis, count)

                elif cmd == '/clear':
                    jarvis.clear_conversation_history()
                    console.print_success("Historial limpiado")

                elif cmd == '/debug':
                    debug_mode = not debug_mode
                    level = logging.DEBUG if debug_mode else logging.WARNING
                    logging.getLogger().setLevel(level)
                    status = "ON" if debug_mode else "OFF"
                    console.print_info(f"Modo debug: {status}")

                else:
                    console.print_error(f"Comando desconocido: {cmd}")
                    print("Usa /help para ver comandos disponibles")

                continue

            # Show user input
            console.print_user_input(user_input)

            # Process query
            try:
                console.print_processing()
                response = jarvis.process_query(user_input)

                # Handle interactive responses (multiple choice)
                if response.get("requires_user_choice"):
                    question = response.get("answer", "¿Qué quieres hacer?")
                    options = response.get("options", [])

                    console.print_options(question, options)

                    # Get user choice
                    choice_input = input().strip()

                    # Handle choice
                    if choice_input.isdigit():
                        choice_response = jarvis.handle_user_choice(choice_input)
                        console.print_response(choice_response.get("answer", "Sin respuesta"))
                    else:
                        console.print_warning("Opción no válida. Cancelado.")
                else:
                    # Regular response
                    answer = response.get("answer", "Sin respuesta")
                    if response.get("success"):
                        console.print_response(answer)
                    else:
                        console.print_error(answer)

            except Exception as e:
                logger.exception("Error processing query")
                console.print_error(f"Error procesando consulta: {e}")

        except KeyboardInterrupt:
            console.print_warning("\nInterrumpido por usuario. Usa /exit para salir.")
            continue

        except EOFError:
            console.print_info("\nApagando JARVIS...")
            break

    return 0


if __name__ == "__main__":
    sys.exit(main())
