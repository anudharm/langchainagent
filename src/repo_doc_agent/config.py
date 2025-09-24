"""Configuration models for the repository documentation agent."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field


class RepositoryAgentConfig(BaseModel):
    """Configuration for running the repository documentation workflow."""

    bitbucket_repo: str = Field(
        ..., description="HTTPS or SSH URL pointing to the Bitbucket repository to analyse."
    )
    checkout_path: Path = Field(
        ..., description="Directory where the repository should be cloned or updated."
    )
    checkout_branch: str = Field(
        default="main",
        description="Repository branch to check out before running the workflow.",
    )
    docs_directory: str = Field(
        default="docs",
        description="Name of the folder (within the repository) that will contain generated documentation.",
    )
    business_document_name: str = Field(
        default="business_documentation.md",
        description="Filename for the business-oriented documentation output.",
    )
    technical_document_name: str = Field(
        default="technical_documentation.md",
        description="Filename for the technical documentation output.",
    )
    llm_model: str = Field(
        default="gpt-5",
        description="OpenAI model identifier used for documentation generation.",
    )
    max_files: int = Field(
        default=200,
        description="Maximum number of files to sample from the repository when building context for the LLM.",
    )
    max_characters_per_file: int = Field(
        default=4000,
        description="Maximum number of characters to read from each file while constructing the repository summary.",
    )
    include_file_extensions: Optional[List[str]] = Field(
        default=None,
        description="If provided, restricts analysis to files with these extensions (e.g. ['.py', '.md']).",
    )
    exclude_directories: List[str] = Field(
        default_factory=lambda: [".git", "__pycache__", ".venv", "node_modules"],
        description="Directory names that should be ignored during repository analysis.",
    )
    pr_branch: str = Field(
        default="automation/generated-documentation",
        description="Name of the branch that will be used for the documentation update commit.",
    )
    base_branch: str = Field(
        default="main",
        description="Target branch against which the pull request will be created.",
    )
    commit_message: str = Field(
        default="docs: update automated documentation",
        description="Commit message used when saving generated documentation.",
    )
    pr_title: str = Field(
        default="Automated documentation update",
        description="Title used for the generated pull request summary.",
    )
    pr_body_template: str = Field(
        default=(
            "This automated change updates repository documentation using the LangChain agent.\n\n"
            "- Business summary: {business_document}\n"
            "- Technical summary: {technical_document}\n\n"
            "Please review the generated content and merge if it looks good."
        ),
        description="Template used for the pull request body."
    )
    langfuse_trace_name: str = Field(
        default="repository-documentation-agent",
        description="Name to use when emitting traces to Langfuse.",
    )

    class Config:
        arbitrary_types_allowed = True

    @property
    def repository_path(self) -> Path:
        """Return the target repository directory."""

        return self.checkout_path

    @property
    def docs_path(self) -> Path:
        """Path to the documentation directory inside the repository."""

        return self.repository_path / self.docs_directory

    @property
    def business_document_path(self) -> Path:
        """Return the full path of the business documentation markdown file."""

        return self.docs_path / self.business_document_name

    @property
    def technical_document_path(self) -> Path:
        """Return the full path of the technical documentation markdown file."""

        return self.docs_path / self.technical_document_name

    def pull_request_body(self) -> str:
        """Format the pull request body using configured template."""

        return self.pr_body_template.format(
            business_document=self.business_document_name,
            technical_document=self.technical_document_name,
        )
