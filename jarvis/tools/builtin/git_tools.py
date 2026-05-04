"""Git tools for JARVIS - Interactive commit and branch management."""

import logging
import os
import subprocess
from pathlib import Path
from typing import Any

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ToolResult

logger = logging.getLogger(__name__)


class GitCommitTool(BaseTool):
    """Interactive tool for creating git commits with branch options.

    Features:
    - Choose between main branch or create new branch
    - Auto-generate commit message from changes
    - Option to push immediately or later
    - Show git status before commit
    """

    @property
    def name(self) -> str:
        return "git_commit"

    @property
    def description(self) -> str:
        return "Crea un commit de git de forma interactiva. Permite elegir rama (main/nueva), generar mensaje automático y hacer push."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="message",
                type=ParameterType.STRING,
                description="Mensaje del commit (opcional, se puede generar automáticamente)",
                required=False
            ),
            ToolParameter(
                name="branch_option",
                type=ParameterType.STRING,
                description="Opción de rama: 'main', 'new', 'ask' (default: ask)",
                required=False,
                default="ask"
            ),
            ToolParameter(
                name="new_branch_name",
                type=ParameterType.STRING,
                description="Nombre de la nueva rama si branch_option='new'",
                required=False
            ),
            ToolParameter(
                name="push",
                type=ParameterType.BOOLEAN,
                description="Hacer push automáticamente después del commit",
                required=False,
                default=False
            ),
            ToolParameter(
                name="auto_message",
                type=ParameterType.BOOLEAN,
                description="Generar mensaje de commit automáticamente basado en cambios",
                required=False,
                default=True
            ),
            ToolParameter(
                name="working_directory",
                type=ParameterType.STRING,
                description="Directorio donde ejecutar git (default: directorio actual)",
                required=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "git"

    def _run_git_command(self, args: list[str], cwd: str = None) -> tuple:
        """Execute git command and return (success, output, error).

        Args:
            args: Git command arguments
            cwd: Working directory (default: current)

        Returns:
            Tuple of (success, stdout, stderr)
        """
        try:
            result = subprocess.run(
                ['git'] + args,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )
            return (result.returncode == 0, result.stdout, result.stderr)
        except Exception as e:
            return (False, "", str(e))

    def _get_git_status(self) -> dict[str, Any]:
        """Get current git status.

        Returns:
            Dict with status info
        """
        success, output, error = self._run_git_command(['status', '--porcelain'])

        if not success:
            return {"error": error, "has_changes": False}

        # Parse status
        lines = output.strip().split('\n') if output.strip() else []

        modified = []
        added = []
        deleted = []
        untracked = []

        for line in lines:
            if not line.strip():
                continue

            # Git status --porcelain format: XY filename
            # where X = index status, Y = working tree status
            # Examples:
            # "M  README.md" → staged modification
            # " M file.txt"  → unstaged modification
            # "?? new.txt"   → untracked
            if len(line) < 3:
                continue

            status = line[:2]

            # Determine where filename starts
            # If there's NO space before the status codes, filename starts at position 2
            # If there IS a space before, filename starts at position 3
            # Check if position 2 is a space
            if len(line) > 2 and line[2] == ' ':
                filepath = line[3:].strip()
            else:
                filepath = line[2:].strip()

            # Check for modified (either position)
            if 'M' in status:
                modified.append(filepath)
            elif 'A' in status:
                added.append(filepath)
            elif 'D' in status:
                deleted.append(filepath)
            elif status.startswith('??'):
                untracked.append(filepath)

        return {
            "has_changes": len(lines) > 0,
            "modified": modified,
            "added": added,
            "deleted": deleted,
            "untracked": untracked,
            "total": len(lines)
        }

    def _get_current_branch(self) -> str:
        """Get current git branch name."""
        success, output, _ = self._run_git_command(['branch', '--show-current'])
        return output.strip() if success else "unknown"

    def _generate_commit_message(self, status: dict[str, Any]) -> str:
        """Generate commit message based on changes.

        Args:
            status: Git status dict

        Returns:
            Generated commit message
        """
        modified_count = len(status.get('modified', []))
        added_count = len(status.get('added', []))
        deleted_count = len(status.get('deleted', []))
        untracked_count = len(status.get('untracked', []))

        # Determine commit type
        if added_count > modified_count:
            commit_type = "feat"
            action = "Añadidos"
        elif deleted_count > 0:
            commit_type = "refactor"
            action = "Actualizados"
        else:
            commit_type = "update"
            action = "Modificados"

        # Build summary
        changes = []
        if modified_count:
            changes.append(f"{modified_count} modificados")
        if added_count:
            changes.append(f"{added_count} nuevos")
        if deleted_count:
            changes.append(f"{deleted_count} eliminados")

        change_summary = ", ".join(changes)

        # Get key files (first 3 modified/added)
        key_files = []
        key_files.extend(status.get('modified', [])[:2])
        key_files.extend(status.get('added', [])[:2])

        files_list = "\n".join([f"- {f}" for f in key_files[:3]])

        message = f"""{commit_type}: {action} {status['total']} archivos

Cambios: {change_summary}

Archivos principales:
{files_list}

🤖 Generated with [Claude Code](https://claude.com/claude-code)

Co-Authored-By: Claude <noreply@anthropic.com>"""

        return message

    def _format_status_output(self, status: dict[str, Any]) -> str:
        """Format git status for display.

        Args:
            status: Git status dict

        Returns:
            Formatted status string
        """
        output = "📊 Estado del repositorio:\n\n"

        if status.get('modified'):
            output += f"✏️  Modificados ({len(status['modified'])}):\n"
            for f in status['modified'][:5]:
                output += f"   - {f}\n"
            if len(status['modified']) > 5:
                output += f"   ... y {len(status['modified']) - 5} más\n"
            output += "\n"

        if status.get('added'):
            output += f"➕ Nuevos ({len(status['added'])}):\n"
            for f in status['added'][:5]:
                output += f"   - {f}\n"
            if len(status['added']) > 5:
                output += f"   ... y {len(status['added']) - 5} más\n"
            output += "\n"

        if status.get('deleted'):
            output += f"🗑️  Eliminados ({len(status['deleted'])}):\n"
            for f in status['deleted'][:5]:
                output += f"   - {f}\n"
            output += "\n"

        if status.get('untracked'):
            output += f"❓ Sin seguimiento ({len(status['untracked'])}):\n"
            for f in status['untracked'][:5]:
                output += f"   - {f}\n"
            if len(status['untracked']) > 5:
                output += f"   ... y {len(status['untracked']) - 5} más\n"

        output += f"\n📝 Total de cambios: {status['total']}"

        return output

    def execute(
        self,
        message: str | None = None,
        branch_option: str = "ask",
        new_branch_name: str | None = None,
        push: bool = False,
        auto_message: bool = True,
        working_directory: str | None = None
    ) -> ToolResult:
        """Execute git commit with interactive options.

        Args:
            message: Commit message (optional if auto_message=True)
            branch_option: 'main', 'new', or 'ask'
            new_branch_name: Name for new branch
            push: Whether to push after commit
            auto_message: Generate message automatically
            working_directory: Directory to execute git in (default: current dir)

        Returns:
            ToolResult with commit info and options for user
        """
        try:
            # Change to working directory if specified
            original_cwd = os.getcwd()
            if working_directory:
                resolved_path = Path(working_directory).resolve()
                if not resolved_path.exists():
                    return ToolResult(
                        success=False,
                        error=f"Directorio no encontrado: {working_directory}"
                    )
                os.chdir(str(resolved_path))
                logger.info(f"Changed working directory to: {resolved_path}")

            # Get current status
            status = self._get_git_status()

            if not status.get('has_changes'):
                return ToolResult(
                    success=False,
                    error="No hay cambios para hacer commit"
                )

            current_branch = self._get_current_branch()

            # Format status output
            status_output = self._format_status_output(status)

            # Generate commit message if needed
            if auto_message and not message:
                message = self._generate_commit_message(status)

            # Prepare response with options
            response_data = {
                "current_branch": current_branch,
                "status": status,
                "status_output": status_output,
                "proposed_message": message,
                "needs_user_choice": branch_option == "ask",
                "options": {
                    "branch": [
                        {"value": "main", "label": "Commit en rama actual (main)", "description": f"Hacer commit en '{current_branch}'"},
                        {"value": "new", "label": "Crear nueva rama", "description": "Crear una nueva rama antes de hacer commit"}
                    ],
                    "push": [
                        {"value": True, "label": "Push inmediato", "description": "Hacer push a origin después del commit"},
                        {"value": False, "label": "Push manual", "description": "No hacer push automáticamente"}
                    ]
                },
                "ready_to_commit": not (branch_option == "ask")
            }

            return ToolResult(
                success=True,
                data=response_data,
                metadata={
                    "tool": "git_commit",
                    "phase": "preparation",
                    "requires_confirmation": True
                }
            )

        except Exception as e:
            logger.error(f"Error in git commit tool: {e}")
            return ToolResult(
                success=False,
                error=f"Error preparando commit: {str(e)}"
            )
        finally:
            # Restore original working directory
            if working_directory and original_cwd:
                os.chdir(original_cwd)
                logger.debug(f"Restored working directory to: {original_cwd}")

    def confirm_and_execute(
        self,
        message: str,
        branch_option: str,
        new_branch_name: str | None = None,
        push: bool = False
    ) -> ToolResult:
        """Execute the actual commit after user confirmation.

        Args:
            message: Commit message
            branch_option: 'main' or 'new'
            new_branch_name: Name for new branch if creating
            push: Whether to push

        Returns:
            ToolResult with commit results
        """
        try:
            # Create new branch if requested
            if branch_option == "new":
                if not new_branch_name:
                    return ToolResult(
                        success=False,
                        error="Se requiere nombre para la nueva rama"
                    )

                # Create and checkout new branch
                success, output, error = self._run_git_command(['checkout', '-b', new_branch_name])
                if not success:
                    return ToolResult(
                        success=False,
                        error=f"Error creando rama: {error}"
                    )

                logger.info(f"Created new branch: {new_branch_name}")

            # Add all changes
            success, output, error = self._run_git_command(['add', '-A'])
            if not success:
                return ToolResult(
                    success=False,
                    error=f"Error añadiendo archivos: {error}"
                )

            # Create commit
            success, output, error = self._run_git_command(['commit', '-m', message])
            if not success:
                return ToolResult(
                    success=False,
                    error=f"Error creando commit: {error}"
                )

            commit_hash = self._run_git_command(['rev-parse', '--short', 'HEAD'])[1].strip()

            result_data = {
                "commit_hash": commit_hash,
                "branch": new_branch_name if branch_option == "new" else self._get_current_branch(),
                "message": message,
                "pushed": False
            }

            # Push if requested
            if push:
                current_branch = result_data['branch']
                success, output, error = self._run_git_command(['push', 'origin', current_branch])

                if success:
                    result_data['pushed'] = True
                    result_data['push_output'] = output
                else:
                    result_data['push_error'] = error

            return ToolResult(
                success=True,
                data=result_data,
                metadata={"tool": "git_commit", "phase": "completed"}
            )

        except Exception as e:
            logger.error(f"Error executing commit: {e}")
            return ToolResult(
                success=False,
                error=f"Error ejecutando commit: {str(e)}"
            )


class GitStatusTool(BaseTool):
    """Tool for checking git repository status."""

    @property
    def name(self) -> str:
        return "git_status"

    @property
    def description(self) -> str:
        return "Muestra el estado actual del repositorio git"

    def parameters(self) -> list:
        return []

    @property
    def required_permission(self) -> Permission:
        return Permission.READ

    @property
    def category(self) -> str:
        return "git"

    def execute(self) -> ToolResult:
        """Get git status."""
        try:
            result = subprocess.run(
                ['git', 'status', '--short'],
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode == 0:
                return ToolResult(
                    success=True,
                    data={"output": result.stdout, "has_changes": bool(result.stdout.strip())}
                )
            else:
                return ToolResult(
                    success=False,
                    error=result.stderr
                )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Error obteniendo git status: {str(e)}"
            )


class GitUpdateTool(BaseTool):
    """Tool for updating git repositories (pull/fetch/push).

    Features:
    - git pull: Update from remote
    - git fetch: Fetch without merging
    - git push: Push local commits
    - Multi-repo support: Update all repos in a directory
    - Auto-detect current repo or use specified path
    """

    @property
    def name(self) -> str:
        return "git_update"

    @property
    def description(self) -> str:
        return "Actualiza repositorios git (pull/fetch/push). Puede actualizar el repo actual o todos los repos en una carpeta."

    def parameters(self) -> list:
        from ..tool_registry import ParameterType, ToolParameter
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operación: 'pull', 'fetch', 'push', 'sync' (pull+push)",
                required=False,
                default="pull"
            ),
            ToolParameter(
                name="repo_path",
                type=ParameterType.STRING,
                description="Ruta del repositorio o carpeta con repositorios (default: repo actual)",
                required=False
            ),
            ToolParameter(
                name="multi_repo",
                type=ParameterType.BOOLEAN,
                description="Actualizar todos los repos en la carpeta especificada",
                required=False,
                default=False
            ),
            ToolParameter(
                name="branch",
                type=ParameterType.STRING,
                description="Rama específica (default: rama actual)",
                required=False
            )
        ]

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE

    @property
    def category(self) -> str:
        return "git"

    def _run_git_command(self, args: list[str], cwd: str = None) -> tuple:
        """Execute git command and return (success, output, error).

        Args:
            args: Git command arguments
            cwd: Working directory (default: current)

        Returns:
            Tuple of (success, stdout, stderr)
        """
        try:
            result = subprocess.run(
                ['git'] + args,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding='utf-8'
            )
            return (result.returncode == 0, result.stdout, result.stderr)
        except Exception as e:
            return (False, "", str(e))

    def _is_git_repo(self, path: str) -> bool:
        """Check if path is a git repository."""
        git_dir = Path(path) / '.git'
        return git_dir.exists()

    def _get_current_branch(self, repo_path: str) -> str:
        """Get current git branch name."""
        success, output, _ = self._run_git_command(['branch', '--show-current'], cwd=repo_path)
        return output.strip() if success else "unknown"

    def _find_repos_in_directory(self, directory: str) -> list[str]:
        """Find all git repositories in a directory.

        Args:
            directory: Directory to search

        Returns:
            List of repository paths
        """
        repos = []
        directory_path = Path(directory)

        if not directory_path.exists():
            return repos

        # Check subdirectories (1 level deep)
        for item in directory_path.iterdir():
            if item.is_dir() and self._is_git_repo(str(item)):
                repos.append(str(item))

        return repos

    def _pull_repo(self, repo_path: str, branch: str | None = None) -> dict[str, Any]:
        """Pull changes from remote.

        Args:
            repo_path: Repository path
            branch: Specific branch (optional)

        Returns:
            Result dict
        """
        current_branch = branch or self._get_current_branch(repo_path)

        # ✅ NUEVO: Verificar cambios locales ANTES de intentar pull
        status_success, status_out, _ = self._run_git_command(['status', '--porcelain'], cwd=repo_path)
        has_local_changes = bool(status_out.strip()) if status_success else False

        if has_local_changes:
            local_changes_count = len(status_out.strip().split('\n'))

            # Analizar tipos de cambios
            modified_files = []
            deleted_files = []
            untracked_files = []

            for line in status_out.strip().split('\n'):
                if not line.strip():
                    continue
                status_code = line[:2]
                file_path = line[3:].strip()

                if 'M' in status_code:
                    modified_files.append(file_path)
                elif 'D' in status_code:
                    deleted_files.append(file_path)
                elif '?' in status_code:
                    untracked_files.append(file_path)

            # Ofrecer opciones INMEDIATAMENTE sin intentar pull
            return {
                "success": False,
                "operation": "pull",
                "branch": current_branch,
                "has_local_changes": True,
                "local_changes_count": local_changes_count,
                "modified_files": modified_files,
                "deleted_files": deleted_files,
                "untracked_files": untracked_files,
                "requires_user_choice": True,
                "error": f"Tienes {local_changes_count} cambios sin commitear. Debes decidir qué hacer antes de actualizar.",
                "suggested_actions": [
                    {
                        "action": "commit_and_pull",
                        "description": f"Hacer commit en rama actual ({current_branch}) y luego pull"
                    },
                    {
                        "action": "new_branch_commit_pull",
                        "description": "Crear nueva rama, hacer commit allí, volver a main y pull"
                    },
                    {
                        "action": "stash_and_pull",
                        "description": "Guardar cambios temporalmente (git stash) y luego pull"
                    },
                    {
                        "action": "discard_and_pull",
                        "description": "⚠️ PELIGROSO: Descartar todos los cambios y pull"
                    },
                    {
                        "action": "cancel",
                        "description": "Cancelar y revisar cambios manualmente"
                    }
                ]
            }

        # Fetch first
        success, fetch_out, fetch_err = self._run_git_command(['fetch', 'origin'], cwd=repo_path)

        if not success:
            return {
                "success": False,
                "operation": "pull",
                "branch": current_branch,
                "error": fetch_err
            }

        # Pull
        success, pull_out, pull_err = self._run_git_command(['pull', 'origin', current_branch], cwd=repo_path)

        # Parse output
        already_up_to_date = "Already up to date" in pull_out or "Ya está actualizado" in pull_out

        # Check for merge conflicts
        has_merge_conflict = "would be overwritten by merge" in pull_err or "Please commit your changes or stash them" in pull_err

        # Extract conflicting files if merge conflict
        conflicting_files = []
        if has_merge_conflict:
            # Parse error message for file names
            import re
            file_matches = re.findall(r'^\s+(.+)$', pull_err, re.MULTILINE)
            conflicting_files = [f.strip() for f in file_matches if f.strip() and not f.strip().startswith('error:') and not f.strip().startswith('Please')]

        result = {
            "success": success,
            "operation": "pull",
            "branch": current_branch,
            "output": pull_out,
            "error": pull_err if not success else None,
            "already_up_to_date": already_up_to_date,
            "has_local_changes": False,
            "local_changes_count": 0,
            "has_merge_conflict": has_merge_conflict,
            "conflicting_files": conflicting_files
        }

        # Add suggested actions if conflict
        if has_merge_conflict:
            result["suggested_actions"] = [
                {"action": "commit", "description": "Hacer commit de los cambios locales primero"},
                {"action": "stash", "description": "Guardar cambios temporalmente (git stash) y luego pull"},
                {"action": "discard", "description": "Descartar cambios locales (PELIGROSO)"}
            ]

        return result

    def _push_repo(self, repo_path: str, branch: str | None = None) -> dict[str, Any]:
        """Push local commits to remote.

        Args:
            repo_path: Repository path
            branch: Specific branch (optional)

        Returns:
            Result dict
        """
        current_branch = branch or self._get_current_branch(repo_path)

        success, output, error = self._run_git_command(['push', 'origin', current_branch], cwd=repo_path)

        # Check if nothing to push
        nothing_to_push = "Everything up-to-date" in output or "Todo está actualizado" in output

        return {
            "success": success,
            "operation": "push",
            "branch": current_branch,
            "output": output,
            "error": error if not success else None,
            "nothing_to_push": nothing_to_push
        }

    def _fetch_repo(self, repo_path: str) -> dict[str, Any]:
        """Fetch changes from remote without merging.

        Args:
            repo_path: Repository path

        Returns:
            Result dict
        """
        success, output, error = self._run_git_command(['fetch', 'origin'], cwd=repo_path)

        return {
            "success": success,
            "operation": "fetch",
            "output": output,
            "error": error if not success else None
        }

    def _sync_repo(self, repo_path: str, branch: str | None = None) -> dict[str, Any]:
        """Sync repository (pull + push).

        Args:
            repo_path: Repository path
            branch: Specific branch (optional)

        Returns:
            Result dict
        """
        # Pull first
        pull_result = self._pull_repo(repo_path, branch)

        if not pull_result["success"]:
            return pull_result

        # Then push
        push_result = self._push_repo(repo_path, branch)

        return {
            "success": push_result["success"],
            "operation": "sync",
            "branch": pull_result["branch"],
            "pull": pull_result,
            "push": push_result
        }

    def execute(
        self,
        operation: str = "pull",
        repo_path: str | None = None,
        multi_repo: bool = False,
        branch: str | None = None
    ) -> ToolResult:
        """Execute git update operation.

        Args:
            operation: 'pull', 'fetch', 'push', or 'sync'
            repo_path: Repository path or directory (default: current dir)
            multi_repo: Update all repos in directory
            branch: Specific branch

        Returns:
            ToolResult with update results
        """
        try:
            # Determine repository path
            if repo_path:
                target_path = str(Path(repo_path).resolve())
            else:
                target_path = os.getcwd()

            # Multi-repo mode
            if multi_repo:
                repos = self._find_repos_in_directory(target_path)

                if not repos:
                    return ToolResult(
                        success=False,
                        error=f"No se encontraron repositorios git en: {target_path}"
                    )

                results = []
                for repo in repos:
                    repo_name = Path(repo).name

                    if operation == "pull":
                        result = self._pull_repo(repo, branch)
                    elif operation == "push":
                        result = self._push_repo(repo, branch)
                    elif operation == "fetch":
                        result = self._fetch_repo(repo)
                    elif operation == "sync":
                        result = self._sync_repo(repo, branch)
                    else:
                        result = {"success": False, "error": f"Operación desconocida: {operation}"}

                    result["repo_name"] = repo_name
                    result["repo_path"] = repo
                    results.append(result)

                return ToolResult(
                    success=True,
                    data={
                        "multi_repo": True,
                        "total_repos": len(repos),
                        "operation": operation,
                        "results": results
                    }
                )

            # Single repo mode
            else:
                if not self._is_git_repo(target_path):
                    return ToolResult(
                        success=False,
                        error=f"No es un repositorio git: {target_path}"
                    )

                if operation == "pull":
                    result = self._pull_repo(target_path, branch)
                elif operation == "push":
                    result = self._push_repo(target_path, branch)
                elif operation == "fetch":
                    result = self._fetch_repo(target_path)
                elif operation == "sync":
                    result = self._sync_repo(target_path, branch)
                else:
                    return ToolResult(
                        success=False,
                        error=f"Operación desconocida: {operation}"
                    )

                result["repo_path"] = target_path
                result["repo_name"] = Path(target_path).name

                # INTERACTIVE: If local changes detected BEFORE pull, ask user what to do
                if result.get("requires_user_choice"):
                    changes_summary = []
                    if result.get("modified_files"):
                        changes_summary.append(f"{len(result['modified_files'])} modificado(s)")
                    if result.get("deleted_files"):
                        changes_summary.append(f"{len(result['deleted_files'])} eliminado(s)")
                    if result.get("untracked_files"):
                        changes_summary.append(f"{len(result['untracked_files'])} sin seguimiento")

                    changes_text = ", ".join(changes_summary) if changes_summary else f"{result.get('local_changes_count', 0)} archivo(s)"

                    return ToolResult(
                        success=False,
                        data={
                            **result,
                            "needs_user_choice": True,
                            "interactive_type": "git_update_local_changes",
                            "question": f"Tienes cambios locales ({changes_text}). ¿Qué quieres hacer?",
                            "options": [
                                {
                                    "value": "commit_and_pull",
                                    "label": f"Commit en '{result['branch']}' y pull",
                                    "description": f"Hacer commit en rama actual ({result['branch']}) y luego actualizar"
                                },
                                {
                                    "value": "new_branch_commit_pull",
                                    "label": "Nueva rama, commit y pull",
                                    "description": "Crear rama nueva, hacer commit allí, volver a main y pull"
                                },
                                {
                                    "value": "stash_and_pull",
                                    "label": "Stash y pull",
                                    "description": "Guardar cambios temporalmente (git stash), pull, y recuperar después"
                                },
                                {
                                    "value": "discard_and_pull",
                                    "label": "⚠️ Descartar cambios y pull",
                                    "description": "PELIGROSO: Eliminar todos los cambios locales y actualizar"
                                },
                                {
                                    "value": "cancel",
                                    "label": "Cancelar",
                                    "description": "No hacer nada, revisar cambios manualmente"
                                }
                            ]
                        },
                        metadata={
                            "requires_confirmation": True,
                            "tool": "git_update",
                            "phase": "local_changes_resolution"
                        }
                    )

                # INTERACTIVE: If merge conflict (legacy check), ask user what to do
                if result.get("has_merge_conflict"):
                    return ToolResult(
                        success=False,  # Not technically successful yet
                        data={
                            **result,
                            "needs_user_choice": True,
                            "interactive_type": "git_update_conflict",
                            "question": f"Tienes {result.get('local_changes_count', 0)} archivo(s) modificado(s). ¿Qué quieres hacer?",
                            "options": [
                                {
                                    "value": "commit_and_pull",
                                    "label": "Commit a rama actual y pull",
                                    "description": f"Hacer commit en '{result['branch']}' y luego actualizar"
                                },
                                {
                                    "value": "new_branch_commit_pull",
                                    "label": "Crear nueva rama, commit y pull",
                                    "description": "Crear rama nueva, hacer commit, y pull en la rama nueva"
                                },
                                {
                                    "value": "stash_pull",
                                    "label": "Stash temporal y pull",
                                    "description": "Guardar cambios temporalmente, pull, y recuperar después"
                                }
                            ]
                        },
                        metadata={
                            "requires_confirmation": True,
                            "tool": "git_update",
                            "phase": "conflict_resolution"
                        }
                    )

                return ToolResult(
                    success=result["success"],
                    data=result,
                    error=result.get("error")
                )

        except Exception as e:
            logger.error(f"Error in git update tool: {e}")
            return ToolResult(
                success=False,
                error=f"Error actualizando repositorio: {str(e)}"
            )

    def confirm_and_retry(
        self,
        choice: str,
        repo_path: str,
        branch: str | None = None,
        new_branch_name: str | None = None,
        operation: str = "pull"
    ) -> ToolResult:
        """Execute user's chosen action and retry the git operation.

        Args:
            choice: User choice ('commit_and_pull', 'new_branch_commit_pull', 'stash_and_pull', 'discard_and_pull', 'cancel')
            repo_path: Repository path
            branch: Branch name
            new_branch_name: New branch name (if creating)
            operation: Git operation to retry after resolving conflict

        Returns:
            ToolResult with final results
        """
        try:
            if choice == "commit_and_pull":
                # OPTION 1: Commit to current branch + pull
                logger.info("Committing to current branch and pulling...")

                # Get status
                success, status_out, _ = self._run_git_command(['status', '--porcelain'], cwd=repo_path)
                if not success or not status_out.strip():
                    return ToolResult(
                        success=False,
                        error="No hay cambios para hacer commit"
                    )

                # Add all changes
                success, _, add_err = self._run_git_command(['add', '-A'], cwd=repo_path)
                if not success:
                    return ToolResult(success=False, error=f"Error añadiendo archivos: {add_err}")

                # Generate commit message
                current_branch = branch or self._get_current_branch(repo_path)
                repo_name = Path(repo_path).name
                message = f"chore: auto-commit before git pull in {repo_name}"

                # Commit
                success, commit_out, commit_err = self._run_git_command(
                    ['commit', '-m', message],
                    cwd=repo_path
                )
                if not success:
                    return ToolResult(success=False, error=f"Error haciendo commit: {commit_err}")

                logger.info(f"✓ Commit realizado: {message}")

                # Now retry pull
                pull_result = self._pull_repo(repo_path, branch)

                return ToolResult(
                    success=pull_result["success"],
                    data={
                        **pull_result,
                        "pre_action": "commit",
                        "commit_message": message,
                        "commit_output": commit_out
                    }
                )

            elif choice == "new_branch_commit_pull":
                # OPTION 2: Create new branch, commit, pull
                if not new_branch_name:
                    # Auto-generate branch name
                    import datetime
                    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    new_branch_name = f"auto_update_{timestamp}"

                logger.info(f"Creating new branch '{new_branch_name}' and committing...")

                # Create and checkout new branch
                success, _, branch_err = self._run_git_command(
                    ['checkout', '-b', new_branch_name],
                    cwd=repo_path
                )
                if not success:
                    return ToolResult(success=False, error=f"Error creando rama: {branch_err}")

                # Add all changes
                success, _, add_err = self._run_git_command(['add', '-A'], cwd=repo_path)
                if not success:
                    return ToolResult(success=False, error=f"Error añadiendo archivos: {add_err}")

                # Commit
                repo_name = Path(repo_path).name
                message = f"chore: auto-commit in new branch {new_branch_name} ({repo_name})"
                success, commit_out, commit_err = self._run_git_command(
                    ['commit', '-m', message],
                    cwd=repo_path
                )
                if not success:
                    return ToolResult(success=False, error=f"Error haciendo commit: {commit_err}")

                logger.info(f"✓ Commit realizado en rama '{new_branch_name}'")

                # Pull in new branch
                pull_result = self._pull_repo(repo_path, new_branch_name)

                return ToolResult(
                    success=pull_result["success"],
                    data={
                        **pull_result,
                        "pre_action": "new_branch_commit",
                        "new_branch": new_branch_name,
                        "commit_message": message,
                        "commit_output": commit_out
                    }
                )

            elif choice in ("stash_pull", "stash_and_pull"):
                # OPTION 3: Stash changes, pull, pop stash
                logger.info("Stashing changes and pulling...")

                # Stash
                success, stash_out, stash_err = self._run_git_command(
                    ['stash', 'push', '-m', 'Auto-stash before git pull'],
                    cwd=repo_path
                )
                if not success:
                    return ToolResult(success=False, error=f"Error guardando cambios: {stash_err}")

                logger.info("✓ Cambios guardados temporalmente")

                # Pull
                pull_result = self._pull_repo(repo_path, branch)

                if not pull_result["success"]:
                    # If pull failed, restore stash
                    self._run_git_command(['stash', 'pop'], cwd=repo_path)
                    return ToolResult(
                        success=False,
                        data=pull_result,
                        error="Pull falló, stash restaurado"
                    )

                # Pop stash
                success, pop_out, pop_err = self._run_git_command(['stash', 'pop'], cwd=repo_path)

                # Check for stash conflicts
                has_stash_conflict = "CONFLICT" in pop_out or "conflict" in pop_err.lower()

                result_data = {
                    **pull_result,
                    "pre_action": "stash",
                    "stash_restored": success,
                    "stash_conflicts": has_stash_conflict
                }

                if has_stash_conflict:
                    result_data["warning"] = "Hay conflictos al restaurar el stash. Resuélvelos manualmente."

                return ToolResult(
                    success=pull_result["success"],
                    data=result_data
                )

            elif choice == "discard_and_pull":
                # OPTION 4: Discard all local changes and pull (DANGEROUS)
                logger.warning("⚠️ DISCARDING ALL LOCAL CHANGES - This action cannot be undone!")

                # Reset hard to HEAD (discard all changes)
                success, reset_out, reset_err = self._run_git_command(
                    ['reset', '--hard', 'HEAD'],
                    cwd=repo_path
                )
                if not success:
                    return ToolResult(success=False, error=f"Error descartando cambios: {reset_err}")

                # Clean untracked files
                success, clean_out, clean_err = self._run_git_command(
                    ['clean', '-fd'],
                    cwd=repo_path
                )
                if not success:
                    logger.warning(f"Warning cleaning untracked files: {clean_err}")

                logger.info("✓ Cambios locales descartados")

                # Now pull
                pull_result = self._pull_repo(repo_path, branch)

                return ToolResult(
                    success=pull_result["success"],
                    data={
                        **pull_result,
                        "pre_action": "discard",
                        "warning": "⚠️ Todos los cambios locales fueron eliminados permanentemente"
                    }
                )

            elif choice == "cancel":
                # OPTION 5: Do nothing, user wants to review manually
                logger.info("Operación cancelada por el usuario")

                return ToolResult(
                    success=True,
                    data={
                        "operation": "cancelled",
                        "message": "Operación cancelada. Revisa tus cambios locales manualmente con 'git status'."
                    }
                )

            else:
                return ToolResult(
                    success=False,
                    error=f"Opción desconocida: {choice}"
                )

        except Exception as e:
            logger.error(f"Error in confirm_and_retry: {e}")
            return ToolResult(
                success=False,
                error=f"Error ejecutando acción: {str(e)}"
            )
