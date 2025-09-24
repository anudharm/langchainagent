"""Command line interface for running the repository documentation agent."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv

from .config import RepositoryAgentConfig
from .workflow import RepositoryDocumentationAgent

load_dotenv()

app = typer.Typer(help="Generate business and technical documentation for a repository using LangChain.")


@app.command("run")
def run_workflow(
    repo_url: str = typer.Option(..., help="HTTPS or SSH clone URL for the Bitbucket repository."),
    checkout_path: Path = typer.Option(..., help="Directory where the repository should be cloned."),
    checkout_branch: str = typer.Option("main", help="Branch to check out before analysing the repository."),
    docs_directory: str = typer.Option("docs", help="Directory (inside the repo) where documentation will be written."),
    business_document_name: str = typer.Option(
        "business_documentation.md",
        help="Filename for the generated business-facing documentation.",
    ),
    technical_document_name: str = typer.Option(
        "technical_documentation.md",
        help="Filename for the generated technical documentation.",
    ),
    pr_branch: str = typer.Option(
        "automation/generated-documentation",
        help="Name of the branch that will be pushed with generated documentation.",
    ),
    base_branch: str = typer.Option("main", help="Branch that will be used as the pull request target."),
    llm_model: str = typer.Option("gpt-5", help="OpenAI chat model to use for documentation creation."),
    max_files: int = typer.Option(200, help="Maximum number of files to sample for the analysis."),
    max_characters_per_file: int = typer.Option(
        4000,
        help="Maximum number of characters to read from each file while summarising the repository.",
    ),
    include_file_extensions: Optional[str] = typer.Option(
        None,
        help="Comma separated list of file extensions to include (e.g. .py,.md). Leave blank to include all.",
    ),
) -> None:
    """Execute the full workflow and print a summary of generated artefacts."""

    extensions = None
    if include_file_extensions:
        extensions = [ext.strip() for ext in include_file_extensions.split(",") if ext.strip()]

    config = RepositoryAgentConfig(
        bitbucket_repo=repo_url,
        checkout_path=checkout_path,
        checkout_branch=checkout_branch,
        docs_directory=docs_directory,
        business_document_name=business_document_name,
        technical_document_name=technical_document_name,
        pr_branch=pr_branch,
        base_branch=base_branch,
        llm_model=llm_model,
        max_files=max_files,
        max_characters_per_file=max_characters_per_file,
        include_file_extensions=extensions,
    )

    agent = RepositoryDocumentationAgent(config)
    result = agent.run()

    typer.echo("Documentation generated successfully!\n")
    typer.echo(f"Repository directory: {result.repository_path}")
    typer.echo(f"Business documentation: {result.business_document_path}")
    typer.echo(f"Technical documentation: {result.technical_document_path}")
    typer.echo("\nPull request preview (from git request-pull):")
    typer.echo(result.pull_request_preview or "No pull request generated (no changes detected).")


def main() -> None:
    """Entry point for ``repo-doc-agent`` console script."""

    app()


if __name__ == "__main__":
    main()
