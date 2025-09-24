"""Workflow orchestration for the documentation agent."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, TypedDict

from langchain_openai import ChatOpenAI
from langfuse import Langfuse
from langfuse.callback import CallbackHandler
from langgraph.graph import END, START, StateGraph

from .config import RepositoryAgentConfig
from .doc_generation import generate_documentation
from .git_tools import checkout_repository, push_documentation_branch


class WorkflowState(TypedDict, total=False):
    """State propagated through the workflow graph."""

    repo_path: str
    documents: Dict[str, str]
    pull_request_preview: str


@dataclass
class RepositoryAgentResult:
    """Summary of outputs produced by the documentation workflow."""

    repository_path: Path
    business_document_path: Path
    technical_document_path: Path
    pull_request_preview: str


class RepositoryDocumentationAgent:
    """Agent that executes the three-step repository documentation workflow."""

    def __init__(self, config: RepositoryAgentConfig) -> None:
        self.config = config
        self.langfuse_client = self._init_langfuse()
        self.callback_handler = self._init_callback_handler()
        self.llm = self._init_llm()
        self.graph = self._build_graph()
        self._trace = None

    def _init_langfuse(self) -> Optional[Langfuse]:
        try:
            return Langfuse()
        except Exception:
            return None

    def _init_callback_handler(self) -> Optional[CallbackHandler]:
        if self.langfuse_client is None:
            return None
        try:
            return CallbackHandler()
        except Exception:
            return None

    def _init_llm(self) -> ChatOpenAI:
        callbacks = [self.callback_handler] if self.callback_handler is not None else None
        return ChatOpenAI(
            model=self.config.llm_model,
            temperature=0.2,
            callbacks=callbacks,
        )

    def _build_graph(self) -> StateGraph:
        graph: StateGraph = StateGraph(WorkflowState)
        graph.add_node("checkout", self._checkout_node)
        graph.add_node("documentation", self._documentation_node)
        graph.add_node("pull_request", self._pull_request_node)

        graph.add_edge(START, "checkout")
        graph.add_edge("checkout", "documentation")
        graph.add_edge("documentation", "pull_request")
        graph.add_edge("pull_request", END)
        return graph

    @contextmanager
    def _trace_span(self, name: str, metadata: Optional[Dict[str, str]] = None):
        if self._trace is None:
            yield None
            return

        span = None
        try:
            span = self._trace.span(name=name, metadata=metadata or {})
        except Exception:
            span = None

        try:
            yield span
        finally:
            if span is not None:
                try:
                    span.end()
                except Exception:
                    pass

    def _checkout_node(self, state: WorkflowState) -> WorkflowState:
        with self._trace_span("git-checkout", {"repo": self.config.bitbucket_repo}):
            repo_path = checkout_repository(self.config)
        return {"repo_path": str(repo_path)}

    def _documentation_node(self, state: WorkflowState) -> WorkflowState:
        with self._trace_span("generate-documentation"):
            paths = generate_documentation(self.config, self.llm)
        return {
            "documents": {key: str(value) for key, value in paths.items()}
        }

    def _pull_request_node(self, state: WorkflowState) -> WorkflowState:
        with self._trace_span("git-pull-request"):
            preview = push_documentation_branch(self.config)
        return {"pull_request_preview": preview}

    def _start_trace(self) -> None:
        if self.langfuse_client is None:
            self._trace = None
            return
        try:
            self._trace = self.langfuse_client.trace(
                name=self.config.langfuse_trace_name,
                metadata={
                    "repository": self.config.bitbucket_repo,
                    "docs_directory": self.config.docs_directory,
                    "model": self.config.llm_model,
                },
            )
        except Exception:
            self._trace = None

    def _end_trace(self) -> None:
        if self._trace is None:
            return
        try:
            self._trace.end()
        except Exception:
            pass
        finally:
            self._trace = None

    def run(self) -> RepositoryAgentResult:
        """Execute the workflow end-to-end and return the resulting artefacts."""

        self._start_trace()
        try:
            app = self.graph.compile()
            final_state = app.invoke({})
        finally:
            self._end_trace()

        repo_path = self.config.repository_path
        documents = final_state.get("documents", {})

        business_path = Path(documents.get("business", self.config.business_document_path))
        technical_path = Path(documents.get("technical", self.config.technical_document_path))
        pr_preview = final_state.get("pull_request_preview", "")

        return RepositoryAgentResult(
            repository_path=repo_path,
            business_document_path=business_path,
            technical_document_path=technical_path,
            pull_request_preview=pr_preview,
        )


__all__ = [
    "RepositoryDocumentationAgent",
    "RepositoryAgentResult",
]
