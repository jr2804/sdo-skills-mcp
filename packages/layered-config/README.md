# layered-config-toml

Discover, merge and overlay a hierarchy of TOML configuration files — the pattern
mise, Cargo and many developer tools use: project files first, then a project
`config.toml` with `conf.d` drop-ins, then the same under the home directory.

~~~python
from pathlib import Path

from layered_config import Hierarchy, load

hierarchy = Hierarchy(
    project_dir=Path(".config") / "myapp",
    home_dir=Path(".config") / "myapp",
    project_files=("myapp.local.toml",),
)

paths = hierarchy.discover(cwd=Path.cwd(), home=Path.home())  # closest first
merged = load(paths)

groups, duplicates = merged.tables("groups")      # first definition kept
skillset, overridden = merged.single("skillset")  # closest definition wins
~~~

- `Hierarchy.discover()` returns the files that exist, in precedence order.
- `Hierarchy.expand()` expands explicit files or directories (`config.toml`,
  sibling `*.toml`, then `conf.d/*.toml`).
- `MergedConfig.tables()` merges named tables and reports duplicates with both
  origins instead of silently overriding them.
- `MergedConfig.single()` returns the highest-precedence table plus every
  overridden definition.

Errors (unreadable file, invalid TOML, wrong shape, missing path) raise
`HierarchyError` with the path in the message. Policy — which sections exist,
what their keys mean, whether duplicates are fatal — stays in the caller.

Requires Python 3.14 (uses `tomllib`).
