# AGENTS.md — ONBOARDING

Read this when starting a new session. After first read, only revisit when
project structure or tooling changes significantly.

## Project

Serve the SDO writing skills (ETSI, 3GPP, ITU-T) over the Model Context Protocol.
One MCP server per writer profile (`etsi`, `3gpp`, `itut`); the host reads the skills
as resources or through two compat tools. Skill bodies live in `jr2804/sdo-skills` —
this repo owns the server, the profile composition, and the CLI. Full docs at
`README.md` or `docs/`.

## Quick start

```bash
mise dev        # install dependencies (uv sync -U --dev --all-extras --all-groups)
mise test       # run pytest with coverage (100 % gate)
mise lint       # ruff check --fix --unsafe-fixes
mise typecheck  # ty check — in neither `mise all` nor CI; run it explicitly
mise spell      # codespell
mise format     # pyreorder + ruff format + ruff import sort
mise all        # test → lint → spell → format → format-md → docs

uv run sdo-skills-mcp profiles                   # list the profiles
uv run sdo-skills-mcp catalog --profile etsi     # list the skills of a profile
uv run sdo-skills-mcp check --root <skills>      # validate a real skills checkout
```

## Entry points (read these first)

| File / Section | Why |
| -------------- | --- |
| `AGENTS.md` | Root rail — rules + `.agents/` index |
| `.agents/POLICIES.md` | Boundaries, priorities, verification |
| `.agents/FILES.md` | Source-of-truth locations for this package |
| `.agents/HISTORY.md` | Past decisions and rationale |
| `src/sdo_skills_mcp/catalog.toml` | Skill layers — what the catalog knows |
| `src/sdo_skills_mcp/profiles/*.toml` | Profile composition — what a host serves |
| `pyproject.toml` | Dependencies, pytest config, build backend |
| `.copier-answers.yml` | Template answers (regenerated on `copier update`) |

## Layout

- **`src/sdo_skills_mcp/`** — primary package source (src layout)
- **`src/sdo_skills_mcp/cli/`** — Cyclopts CLI (`app.py`, `args.py`, `commands.py`)
- **`src/sdo_skills_mcp/catalog.toml`**, **`profiles/`** — layer and profile data
  (packaged as wheel artifacts)
- **`tests/`** — pytest suite (100% coverage gate)
- **`docs/`** — Zensical / MkDocs Material documentation
- **`.config/mise/`** — task runner config (`config.toml` + `conf.d/` fragments)

## CLI

| Command | Purpose |
| ------- | ------- |
| `serve` | Run the MCP server for one profile (`--profile`, `--root`, `--transport`, `--host`, `--port`) |
| `profiles` | List the available profiles |
| `catalog` | List the skills a profile serves |
| `check` | Validate every skill under the roots, report drift |

Roots come from `--root` (repeatable, first root wins) or from `SDO_SKILLS_ROOTS`
(`os.pathsep`-separated).

## Issue tracker (beads)

Issues live in an embedded Dolt database under `.beads/` (prefix `sdo`); drive it
with `bd`. `bd` and `dolt` are mise tools (`.config/mise/config.toml`); never run
the raw `dolt` CLI against the database — it corrupts bd's journal. Sync rides
this repo's own origin as the Dolt remote: the data lives on the dedicated ref
`refs/dolt/data` (plus the helper ref `refs/heads/__dolt_remote_info__`) beside
the code branches; `bd dolt pull` / `bd dolt push`. This repo is PUBLIC, so
created issues are publicly fetchable through that ref — an explicit owner
decision (2026-11-19); never put secrets in issues. `.beads/issues.jsonl` is a
viewer export, not sync. Run `bd prime` at session start for workflow context.
Details: `.beads/README.md`.

## Where to dig deeper

- `docs/` — user-facing documentation
- `.agents/HISTORY.md` — past decisions and rationale
- Source-tree AGENTS.md files — local contracts for each area

## Available tools

MCP dev-features are enabled with `feature_groups: tracking` only — the CSVs
in `.config/mise/data/` carry all rows, with `enabled=1` on the tracking tools
(beads, dolt, beads-mcp). Nothing extra is installed until you run the
installers:

- `mise run add-skills` — installs the agent skills named in the CSVs
- `mise run add-mcp-servers <agent>` — pins enabled tools into
  `mise.local.toml` (gitignored) and registers MCP servers for `<agent>`
  (e.g. `opencode`)

⚠️ Both tasks reconcile: rows with `enabled=0` are actively removed, including
manual installs that match a CSV row.
