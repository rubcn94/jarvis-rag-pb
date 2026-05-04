"""GitHub tool with OAuth 2.0 for repository operations."""

import logging
import os
import pickle
from datetime import datetime
from pathlib import Path

import requests

from ...security.security_manager import Permission
from ..base_tool import BaseTool
from ..tool_registry import ParameterType, ToolParameter, ToolResult

logger = logging.getLogger(__name__)

# GitHub OAuth configuration
GITHUB_CLIENT_ID = os.getenv('GITHUB_CLIENT_ID', '')
GITHUB_CLIENT_SECRET = os.getenv('GITHUB_CLIENT_SECRET', '')
GITHUB_REDIRECT_URI = 'http://localhost:8765/callback'

# Token storage
TOKEN_DIR = Path.home() / '.jarvis' / 'tokens'
TOKEN_FILE = TOKEN_DIR / 'github_token.pickle'


class GitHubOAuthTool(BaseTool):
    """Tool for GitHub operations using OAuth 2.0 or Personal Access Token."""

    def __init__(self):
        super().__init__()
        self._token = None
        TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return "github_oauth"

    @property
    def description(self) -> str:
        return "GitHub operations: repos, commits, PRs, issues (OAuth 2.0 or PAT)"

    @property
    def category(self) -> str:
        return "development"

    @property
    def required_permission(self) -> Permission:
        return Permission.EXECUTE  # GitHub writes require execution permission

    def parameters(self) -> list[ToolParameter]:
        """Define tool parameters."""
        return [
            ToolParameter(
                name="operation",
                type=ParameterType.STRING,
                description="Operation: 'list_repos', 'create_repo', 'create_pr', 'list_prs', 'create_issue', 'list_commits'",
                required=True
            ),
            ToolParameter(
                name="repo",
                type=ParameterType.STRING,
                description="Repository name (format: 'owner/repo')",
                required=False
            ),
            ToolParameter(
                name="title",
                type=ParameterType.STRING,
                description="Title for PR or issue",
                required=False
            ),
            ToolParameter(
                name="body",
                type=ParameterType.STRING,
                description="Body/description for PR or issue",
                required=False
            ),
            ToolParameter(
                name="head",
                type=ParameterType.STRING,
                description="Head branch for PR (e.g., 'feature-branch')",
                required=False
            ),
            ToolParameter(
                name="base",
                type=ParameterType.STRING,
                description="Base branch for PR (e.g., 'main')",
                required=False,
                default="main"
            ),
            ToolParameter(
                name="max_results",
                type=ParameterType.INTEGER,
                description="Maximum number of results to return",
                required=False,
                default=30
            ),
            ToolParameter(
                name="token",
                type=ParameterType.STRING,
                description="GitHub Personal Access Token (alternative to OAuth)",
                required=False
            )
        ]

    def _get_token(self, provided_token: str | None = None) -> str | None:
        """
        Get GitHub access token.

        Priority:
        1. Token provided in parameters
        2. Saved token from OAuth flow
        3. Environment variable GITHUB_TOKEN
        """
        # 1. Provided token
        if provided_token:
            return provided_token

        # 2. Saved OAuth token
        if TOKEN_FILE.exists():
            try:
                with open(TOKEN_FILE, 'rb') as f:
                    token_data = pickle.load(f)
                    return token_data.get('access_token')
            except Exception as e:
                logger.warning(f"Failed to load saved token: {e}")

        # 3. Environment variable
        env_token = os.getenv('GITHUB_TOKEN')
        if env_token:
            return env_token

        # No token available
        logger.error("No GitHub token available. Please provide a Personal Access Token.")
        logger.info("Create one at: https://github.com/settings/tokens/new")
        logger.info("Required scopes: repo, workflow, write:packages")
        return None

    def execute(
        self,
        operation: str,
        repo: str | None = None,
        title: str | None = None,
        body: str | None = None,
        head: str | None = None,
        base: str = "main",
        max_results: int = 30,
        token: str | None = None
    ) -> ToolResult:
        """Execute GitHub operation."""
        try:
            access_token = self._get_token(token)
            if not access_token:
                return ToolResult(
                    success=False,
                    error="No GitHub token available",
                    metadata={
                        "hint": "Provide a Personal Access Token via 'token' parameter or set GITHUB_TOKEN env var",
                        "create_token": "https://github.com/settings/tokens/new"
                    }
                )

            if operation == "list_repos":
                return self._list_repos(access_token, max_results)
            elif operation == "create_repo":
                return self._create_repo(access_token, repo, body)
            elif operation == "create_pr":
                return self._create_pr(access_token, repo, title, body, head, base)
            elif operation == "list_prs":
                return self._list_prs(access_token, repo, max_results)
            elif operation == "create_issue":
                return self._create_issue(access_token, repo, title, body)
            elif operation == "list_commits":
                return self._list_commits(access_token, repo, max_results)
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )

        except Exception as e:
            logger.error(f"GitHub operation failed: {e}", exc_info=True)
            return ToolResult(
                success=False,
                error=f"GitHub operation failed: {str(e)}"
            )

    def _make_request(
        self,
        method: str,
        endpoint: str,
        token: str,
        json_data: dict | None = None,
        params: dict | None = None
    ) -> dict:
        """Make authenticated GitHub API request."""
        headers = {
            'Authorization': f'Bearer {token}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28'
        }

        url = f'https://api.github.com{endpoint}'

        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            json=json_data,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        return response.json() if response.content else {}

    def _list_repos(self, token: str, max_results: int) -> ToolResult:
        """List user repositories."""
        try:
            data = self._make_request(
                'GET',
                '/user/repos',
                token,
                params={'per_page': max_results, 'sort': 'updated'}
            )

            repos = [
                {
                    "name": repo['full_name'],
                    "description": repo.get('description', ''),
                    "url": repo['html_url'],
                    "private": repo['private'],
                    "language": repo.get('language', 'N/A'),
                    "stars": repo['stargazers_count'],
                    "updated": repo['updated_at']
                }
                for repo in data
            ]

            return ToolResult(
                success=True,
                data={
                    "message": f"Retrieved {len(repos)} repository(ies)",
                    "count": len(repos),
                    "repos": repos
                }
            )

        except Exception as e:
            logger.error(f"Failed to list repos: {e}")
            return ToolResult(success=False, error=str(e))

    def _create_repo(
        self,
        token: str,
        name: str | None,
        description: str | None
    ) -> ToolResult:
        """Create a new repository."""
        if not name:
            return ToolResult(
                success=False,
                error="Missing required parameter: repo (repository name)"
            )

        try:
            data = self._make_request(
                'POST',
                '/user/repos',
                token,
                json_data={
                    'name': name,
                    'description': description or '',
                    'private': False,
                    'auto_init': True
                }
            )

            return ToolResult(
                success=True,
                data={
                    "message": f"Repository '{data['full_name']}' created successfully",
                    "name": data['full_name'],
                    "url": data['html_url'],
                    "clone_url": data['clone_url']
                }
            )

        except Exception as e:
            logger.error(f"Failed to create repo: {e}")
            return ToolResult(success=False, error=str(e))

    def _create_pr(
        self,
        token: str,
        repo: str | None,
        title: str | None,
        body: str | None,
        head: str | None,
        base: str
    ) -> ToolResult:
        """Create a pull request."""
        if not all([repo, title, head]):
            return ToolResult(
                success=False,
                error="Missing required parameters: repo, title, head"
            )

        try:
            data = self._make_request(
                'POST',
                f'/repos/{repo}/pulls',
                token,
                json_data={
                    'title': title,
                    'body': body or '',
                    'head': head,
                    'base': base
                }
            )

            return ToolResult(
                success=True,
                data={
                    "message": f"Pull request #{data['number']} created successfully",
                    "pr_number": data['number'],
                    "url": data['html_url'],
                    "state": data['state'],
                    "title": data['title']
                }
            )

        except Exception as e:
            logger.error(f"Failed to create PR: {e}")
            return ToolResult(success=False, error=str(e))

    def _list_prs(
        self,
        token: str,
        repo: str | None,
        max_results: int
    ) -> ToolResult:
        """List pull requests."""
        if not repo:
            return ToolResult(
                success=False,
                error="Missing required parameter: repo"
            )

        try:
            data = self._make_request(
                'GET',
                f'/repos/{repo}/pulls',
                token,
                params={'state': 'all', 'per_page': max_results}
            )

            prs = [
                {
                    "number": pr['number'],
                    "title": pr['title'],
                    "state": pr['state'],
                    "author": pr['user']['login'],
                    "url": pr['html_url'],
                    "created": pr['created_at'],
                    "updated": pr['updated_at']
                }
                for pr in data
            ]

            return ToolResult(
                success=True,
                data={
                    "message": f"Retrieved {len(prs)} pull request(s)",
                    "count": len(prs),
                    "prs": prs
                }
            )

        except Exception as e:
            logger.error(f"Failed to list PRs: {e}")
            return ToolResult(success=False, error=str(e))

    def _create_issue(
        self,
        token: str,
        repo: str | None,
        title: str | None,
        body: str | None
    ) -> ToolResult:
        """Create an issue."""
        if not all([repo, title]):
            return ToolResult(
                success=False,
                error="Missing required parameters: repo, title"
            )

        try:
            data = self._make_request(
                'POST',
                f'/repos/{repo}/issues',
                token,
                json_data={
                    'title': title,
                    'body': body or ''
                }
            )

            return ToolResult(
                success=True,
                data={
                    "message": f"Issue #{data['number']} created successfully",
                    "issue_number": data['number'],
                    "url": data['html_url'],
                    "state": data['state'],
                    "title": data['title']
                }
            )

        except Exception as e:
            logger.error(f"Failed to create issue: {e}")
            return ToolResult(success=False, error=str(e))

    def _list_commits(
        self,
        token: str,
        repo: str | None,
        max_results: int
    ) -> ToolResult:
        """List recent commits."""
        if not repo:
            return ToolResult(
                success=False,
                error="Missing required parameter: repo"
            )

        try:
            data = self._make_request(
                'GET',
                f'/repos/{repo}/commits',
                token,
                params={'per_page': max_results}
            )

            commits = [
                {
                    "sha": commit['sha'][:7],
                    "message": commit['commit']['message'].split('\n')[0],
                    "author": commit['commit']['author']['name'],
                    "date": commit['commit']['author']['date'],
                    "url": commit['html_url']
                }
                for commit in data
            ]

            return ToolResult(
                success=True,
                data={
                    "message": f"Retrieved {len(commits)} commit(s)",
                    "count": len(commits),
                    "commits": commits
                }
            )

        except Exception as e:
            logger.error(f"Failed to list commits: {e}")
            return ToolResult(success=False, error=str(e))
