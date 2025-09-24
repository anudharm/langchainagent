"""Generate repository documentation using a LangChain powered LLM."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

from .config import RepositoryAgentConfig

LANGUAGE_EXTENSIONS: Dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (React)",
    ".jsx": "JavaScript (React)",
    ".java": "Java",
    ".cs": "C#",
    ".rb": "Ruby",
    ".go": "Go",
    ".rs": "Rust",
    ".php": "PHP",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++ Header",
    ".md": "Markdown",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".json": "JSON",
    ".toml": "TOML",
    ".lock": "Lockfile",
}


@dataclass
class FileDigest:
    """A lightweight representation of a repository file."""

    relative_path: str
    language: str
    line_preview: int
    snippet: str
    is_dependency_file: bool = False
    is_readme: bool = False


BUSINESS_PROMPT = ChatPromptTemplate.from_template(
    """You are a business analyst reviewing a software project.
Use the repository insights below to produce a polished Markdown document that can be shared with
non-technical stakeholders.

Repository insights:
{repository_summary}

Structure your answer with the following sections:
# Executive Summary
# Product/Feature Overview
# Stakeholders & End Users
# Business Value
# Risks & Considerations
# Opportunities & Next Steps

Keep the tone accessible while still reflecting the technical realities discovered in the code base."""
)


TECHNICAL_PROMPT = ChatPromptTemplate.from_template(
    """You are a senior software architect auditing a repository.
Leverage the provided repository insights to craft a detailed technical Markdown document.

Repository insights:
{repository_summary}

The document must include the following sections:
# Overview
# Languages, Frameworks & Libraries
# Architecture & Key Components
# APIs & Integrations
# Data & Persistence
# Dependencies
# Operational Considerations
# Future Technical Enhancements

Highlight architectural layers, deployment considerations, testing strategy, and any patterns you observe."""
)


def detect_language(path: Path) -> str:
    """Best effort detection of the language from the file suffix."""

    return LANGUAGE_EXTENSIONS.get(path.suffix.lower(), "Unknown")


def should_include_file(path: Path, config: RepositoryAgentConfig) -> bool:
    """Decide whether a file should be part of the analysis dataset."""

    if not path.is_file():
        return False

    if any(part in config.exclude_directories for part in path.parts):
        return False

    if config.include_file_extensions is not None and path.suffix not in config.include_file_extensions:
        return False

    try:
        path.stat()
    except OSError:
        return False

    return True


def read_snippet(path: Path, max_chars: int) -> Optional[str]:
    """Read a UTF-8 snippet of the given file."""

    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None

    if not text:
        return None

    return text[:max_chars]


def gather_file_digests(config: RepositoryAgentConfig) -> List[FileDigest]:
    """Collect file digests limited by configuration constraints."""

    repo_path = config.repository_path
    digests: List[FileDigest] = []

    for path in repo_path.rglob("*"):
        if len(digests) >= config.max_files:
            break

        if not should_include_file(path, config):
            continue

        snippet = read_snippet(path, config.max_characters_per_file)
        if snippet is None:
            continue

        relative_path = str(path.relative_to(repo_path))
        language = detect_language(path)
        line_preview = snippet.count("\n") + 1
        is_dependency = path.name in {
            "requirements.txt",
            "package.json",
            "pyproject.toml",
            "poetry.lock",
            "package-lock.json",
            "yarn.lock",
            "Pipfile",
            "Pipfile.lock",
            "Gemfile",
            "Cargo.toml",
            "build.gradle",
            "go.mod",
        }
        is_readme = path.name.lower().startswith("readme")

        digests.append(
            FileDigest(
                relative_path=relative_path,
                language=language,
                line_preview=line_preview,
                snippet=snippet,
                is_dependency_file=is_dependency,
                is_readme=is_readme,
            )
        )

    return digests


def build_repository_summary(digests: Iterable[FileDigest], config: RepositoryAgentConfig) -> str:
    """Create a textual summary of the repository content for prompting."""

    file_inventory_lines: List[str] = []
    snippet_sections: List[str] = []
    dependency_sections: List[str] = []

    for digest in digests:
        file_inventory_lines.append(
            f"- {digest.relative_path} (language={digest.language}, preview_lines={digest.line_preview})"
        )
        snippet_sections.append(
            "\n".join(
                [
                    f"### {digest.relative_path} [{digest.language}]",
                    "```",
                    digest.snippet,
                    "```",
                ]
            )
        )
        if digest.is_dependency_file:
            dependency_sections.append(
                "\n".join(
                    [
                        f"## Dependency File: {digest.relative_path}",
                        digest.snippet,
                    ]
                )
            )

    inventory_text = "\n".join(file_inventory_lines) if file_inventory_lines else "- No files captured"
    snippets_text = "\n\n".join(snippet_sections) if snippet_sections else "No snippets available."
    dependency_text = "\n\n".join(dependency_sections) if dependency_sections else "No explicit dependency manifests captured."

    summary = (
        f"Repository URL: {config.bitbucket_repo}\n"
        f"Analyzed Branch: {config.checkout_branch}\n"
        f"Documentation Target Directory: {config.docs_directory}\n\n"
        f"## File Inventory\n{inventory_text}\n\n"
        f"## Representative Code and Content Snippets\n{snippets_text}\n\n"
        f"## Dependency and Configuration Insights\n{dependency_text}"
    )

    return summary


def generate_documentation(config: RepositoryAgentConfig, llm: ChatOpenAI) -> Dict[str, Path]:
    """Generate business and technical documentation for the repository."""

    digests = gather_file_digests(config)
    repository_summary = build_repository_summary(digests, config)

    docs_path = config.docs_path
    docs_path.mkdir(parents=True, exist_ok=True)

    business_chain = BUSINESS_PROMPT | llm | StrOutputParser()
    technical_chain = TECHNICAL_PROMPT | llm | StrOutputParser()

    business_document = business_chain.invoke({"repository_summary": repository_summary})
    technical_document = technical_chain.invoke({"repository_summary": repository_summary})

    config.business_document_path.write_text(business_document, encoding="utf-8")
    config.technical_document_path.write_text(technical_document, encoding="utf-8")

    return {
        "business": config.business_document_path,
        "technical": config.technical_document_path,
    }
