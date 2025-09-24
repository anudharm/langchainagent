"""Utilities for executing git commands required by the workflow."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterable, Optional

from .config import RepositoryAgentConfig


class GitCommandError(RuntimeError):
    """Raised when a git subprocess exits with a failure status."""


def run_git_command(
    arguments: Iterable[str],
    cwd: Path,
    description: Optional[str] = None,
    check: bool = True,
) -> str:
    """Execute a git command and return the textual output.

    Args:
        arguments: Sequence of arguments that will be passed to ``git``.
        cwd: Working directory for the git command.
        description: Optional human-readable description used in error messages.
        check: When ``True`` (default), a :class:`GitCommandError` is raised if the
            command fails.

    Returns:
        The captured stdout of the command (with surrounding whitespace stripped).
    """

    process = subprocess.run(
        ["git", *arguments],
        cwd=str(cwd),
        check=False,
        text=True,
        capture_output=True,
    )

    stdout = process.stdout.strip()
    stderr = process.stderr.strip()

    if check and process.returncode != 0:
        description_text = f" ({description})" if description else ""
        raise GitCommandError(
            f"git command failed{description_text}: git {' '.join(arguments)}\n"
            f"exit code: {process.returncode}\nstdout: {stdout}\nstderr: {stderr}"
        )

    return stdout


def checkout_repository(config: RepositoryAgentConfig) -> Path:
    """Clone the target repository or fetch updates if it already exists."""

    repo_path = config.repository_path
    repo_path.parent.mkdir(parents=True, exist_ok=True)

    if (repo_path / ".git").exists():
        run_git_command(["status"], cwd=repo_path, description="check repository state")
        run_git_command(["fetch", "--all"], cwd=repo_path, description="fetch remote updates")
    else:
        clone_args = [
            "clone",
            "--branch",
            config.checkout_branch,
            config.bitbucket_repo,
            str(repo_path),
        ]
        run_git_command(clone_args, cwd=repo_path.parent, description="clone repository")

    run_git_command(["checkout", config.checkout_branch], cwd=repo_path, description="checkout branch")
    run_git_command(["pull", "origin", config.checkout_branch], cwd=repo_path, description="update branch")

    return repo_path


def stage_generated_files(config: RepositoryAgentConfig) -> None:
    """Stage the generated documentation folder for commit."""

    run_git_command(["add", config.docs_directory], cwd=config.repository_path, description="stage docs")


def repository_has_changes(repo_path: Path) -> bool:
    """Return ``True`` when the repository has staged or unstaged changes."""

    status_output = run_git_command(["status", "--porcelain"], cwd=repo_path, description="check diff", check=False)
    return bool(status_output.strip())


def commit_changes(config: RepositoryAgentConfig) -> Optional[str]:
    """Create a commit containing the generated documentation if needed."""

    repo_path = config.repository_path

    if not repository_has_changes(repo_path):
        return None

    run_git_command(["commit", "-m", config.commit_message], cwd=repo_path, description="commit docs")
    return config.commit_message


def push_documentation_branch(config: RepositoryAgentConfig) -> str:
    """Push the branch containing generated documentation to the remote."""

    repo_path = config.repository_path

    run_git_command(["checkout", config.base_branch], cwd=repo_path, description="switch to base branch")
    run_git_command(["pull", "origin", config.base_branch], cwd=repo_path, description="update base branch")
    run_git_command(["checkout", "-B", config.pr_branch], cwd=repo_path, description="create/update docs branch")

    stage_generated_files(config)
    commit_message = commit_changes(config)

    if commit_message is None:
        return "No documentation changes detected; nothing to commit."

    run_git_command(["push", "-u", "origin", config.pr_branch], cwd=repo_path, description="push docs branch")

    pr_preview = run_git_command(
        ["request-pull", config.base_branch, config.bitbucket_repo, config.pr_branch],
        cwd=repo_path,
        description="generate pull request preview",
    )

    return pr_preview or "Pull request preview generated."
