# SDO Skills MCP

> Serve the SDO writing skills (ETSI, 3GPP, ITU-T) over the Model Context Protocol.

<!-- markdownlint-disable MD033 -->
<p align="center">
  <a href="#"><img alt="Python 3.14+" src="https://img.shields.io/badge/python-3.14%2B-3776ab?logo=python"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-green.svg"></a>
  <a href="https://github.com/jr2804/sdo-skills-mcp/actions"><img alt="CI" src="https://github.com/jr2804/sdo-skills-mcp/actions/workflows/ci.yml/badge.svg"></a>
</p>
<!-- markdownlint-enable MD033 -->

---

## Quick Start

```bash
# Clone and set up
git clone https://github.com/jr2804/sdo-skills-mcp.git
cd sdo-skills-mcp
mise dev
```

## Usage

### Running Tests

```bash
mise test
# or
uv run pytest
```

### Code Quality

```bash
mise lint       # ruff + ty + codespell
mise format     # ruff format + isort
mise all        # test + lint + format in one pass
```

### CLI Commands

```bash
uv run sdo-skills-mcp                  # default command
uv run sdo-skills-mcp greet Alice      # greet someone
uv run sdo-skills-mcp add 5 3          # add numbers
uv run sdo-skills-mcp greet Alice -o out.txt --no-cache
uv run sdo-skills-mcp --version        # show version
```

| Environment Variable | Description |
|----------------------|-------------|
| `SDO_SKILLS_MCP_CACHE` | Enable/disable caching (true/false) |
| `SDO_SKILLS_MCP_OUTPUT_FILE` | Default output file path |

Install shell completion (after the command is available on your `PATH`):

```bash
sdo-skills-mcp --install-completion
```

## Development

### Pre-commit Hooks

```bash
pre-commit install
pre-commit run --all-files
```

### Documentation

```bash
mise docs-serve          # live preview at http://localhost:8000
mise docs-build          # build static site to site/
```

## CI/CD

GitHub Actions runs on every push and PR:

| Workflow | Triggers | Jobs |
|----------|----------|------|
| **CI** (`ci.yml`) | push, PR to main | test matrix (3.13, 3.14) + lint + type-check |
| **Release** (`release.yml`) | tag `v*` | build + publish to PyPI |

## AI Dev-Features

This project includes optional AI-agent tooling. After `mise dev`, install with:

```bash
mise run add-mcp-servers <agent>   # register MCP servers (claude, codex, gemini, ...)
mise run add-skills                # install agent skills
```

Enabled dev-features are listed in `.config/mise/conf.d/mcp.toml` and
`.config/mise/conf.d/skills.toml`.

<!--
Documentation upgrade prompt for coding agents:

When this project is stable / contains a sufficient amount of code, upgrade the
documentation as follows:

1. Improve this README.md (the project's start page) by applying the skills
   good-readme and beautify-github-readme, and (if applicable) visual-explainer,
   effective-html, and mermaid-diagrams.
2. Organize extended documentation under docs/ — apply the project-docs skill
   first to structure the docs tree.
3. Enrich technically complex code with useful figures by applying the skills
   mermaid-diagrams, visual-explainer, effective-html, and scientific-figures.
-->

## Project Structure

```text
sdo-skills-mcp/
├── .config/mise/               # mise task definitions
├── .github/workflows/          # CI + release workflows
├── docs/                       # MkDocs documentation
├── src/sdo_skills_mcp/     # Source package
│   ├── __init__.py
│   ├── __about__.py
│   └── cli/
│       ├── __init__.py
│       ├── app.py
│       ├── args.py
│       └── commands.py
├── tests/                      # Test suite
├── .copier-answers.yml         # Template version tracking
├── pyproject.toml              # uv + hatch + pytest config
├── ruff.toml                   # Linter + formatter config
├── ty.toml                     # Type checker config
└── README.md
```

## Tech Stack

| Layer | Tool | Purpose |
|-------|------|---------|
| Package manager | [uv](https://docs.astral.sh/uv/) | Fast installs, deterministic lockfile |
| Task runner | [mise](https://mise.jdx.dev/) | DAG-based tasks, tool version management |
| Linter + formatter | [ruff](https://docs.astral.sh/ruff/) | Single-binary code quality |
| Type checker | [ty](https://github.com/google/ty) | Strict type checking |
| Testing | [pytest](https://pytest.org/) | Test framework with 100% coverage gate |
| CLI | [Cyclopts](https://cyclopts.readthedocs.io/) | Type-driven CLI parsing and shell completion |
| Spell check | [codespell](https://github.com/codespell-project/codespell) | Code and doc spell checking |
| Documentation | [Zensical](https://github.com/zensical/zensical) | MkDocs Material with executable examples |
| Versioning | [uv-dynamic-versioning](https://github.com/ninoseki/uv-dynamic-versioning) | Git tag-based versioning |
| Hooks | [pre-commit](https://pre-commit.com/) | Automated quality gate |
| CI/CD | GitHub Actions | Test matrix + PyPI release |

## License

MIT — see [LICENSE](LICENSE) for details.

---

Generated from [copier-uv-plus](https://codeberg.org/jr2804/copier-uv-plus).
