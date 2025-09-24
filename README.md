# Repository Documentation Agent

This project provides a LangChain-powered agent that automates the end-to-end workflow of checking out a Bitbucket repository, analysing the source code with an OpenAI GPT-5 model, and generating high-quality business and technical documentation. The agent also stages the generated markdown files, commits them on a feature branch, and prepares a pull request using native git commands. Langfuse tracing is integrated throughout the workflow so every LLM interaction and operational step can be observed.

## Key Features

- **Automated checkout** – the first workflow step runs a `git clone`/`git fetch` to ensure the local workspace reflects the target Bitbucket repository.
- **LLM-backed analysis** – the second step uses LangChain with the `gpt-5` model to inspect the code base, summarise findings, and produce:
  - `docs/business_documentation.md`
  - `docs/technical_documentation.md`
- **Git-driven pull request** – the final step stages the generated documentation, commits the changes, pushes a feature branch, and produces a `git request-pull` summary suitable for creating a pull request.
- **Langfuse observability** – Langfuse tracing and callback handlers capture detailed telemetry for the workflow and each LLM call.
- **Idempotent documentation** – rerunning the workflow updates (rather than duplicates) the documentation files, even if they already exist.

## Project Structure

```
├── docs/
│   ├── .gitkeep
│   └── README.md
├── pyproject.toml
├── src/
│   └── repo_doc_agent/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── doc_generation.py
│       └── workflow.py
└── README.md
```

## Installation

1. Create and activate a Python 3.10+ virtual environment.
2. Install the project in editable mode along with the CLI entry point:

   ```bash
   pip install -e .
   ```

3. Set the required environment variables:

   ```bash
   export OPENAI_API_KEY="sk-..."
   export LANGFUSE_PUBLIC_KEY="your-public-key"
   export LANGFUSE_SECRET_KEY="your-secret-key"
   # Optional: LANGFUSE_HOST if using a self-hosted installation
   ```

## Usage

Run the agent via the Typer-based CLI:

```bash
repo-doc-agent run \
  --repo-url "git@bitbucket.org:your-team/your-repo.git" \
  --checkout-path /tmp/workspaces/your-repo \
  --checkout-branch main \
  --docs-directory docs \
  --business-document-name business_documentation.md \
  --technical-document-name technical_documentation.md \
  --pr-branch automation/generated-documentation \
  --base-branch main
```

### What happens during execution

1. **Checkout** – `git clone` or `git fetch` brings the repository to the specified branch.
2. **Documentation generation** – the agent samples the code base (respecting include/exclude settings), creates a repository summary, and instructs GPT-5 to produce business and technical markdown files inside the `docs` folder.
3. **Pull request preparation** – the new files are staged, committed, pushed to `--pr-branch`, and a `git request-pull` message is generated for review on Bitbucket or GitHub.

If no changes are detected (for example, when the generated documentation has not changed), the workflow prints a helpful message instead of creating an empty commit.

## Configuration Highlights

- `--include-file-extensions` allows restricting the analysed files (e.g. `.py,.md`).
- The docs folder and filenames are fully configurable and reused when they already exist.
- Prompts for the business and technical documents are defined in `doc_generation.py` and can be customised to suit organisational standards.

## Langfuse Tracing

The workflow attempts to create a Langfuse trace named `repository-documentation-agent`. If Langfuse credentials are not configured, the agent continues gracefully but tracing will be disabled. Each LLM call is instrumented through the Langfuse callback handler for richer observability.

## Development

Run static analysis tools from the optional `dev` extras group:

```bash
pip install -e .[dev]
ruff check .
black .
```

Feel free to extend the project with additional LangChain tools (for example, issue triage or changelog generation) while keeping the three-step workflow intact.
