#!/usr/bin/env python3
"""Bump the project version in all files that carry it.

Called by semantic-release via the @semantic-release/exec plugin (prepare
step, see .releaserc.json). Updates ``backend/pyproject.toml``,
``backend/src/<package>/__init__.py`` and the root-package entry in
``backend/uv.lock`` — the lock records the project's own version, and a
stale entry makes every local ``uv sync`` after a release dirty the lock.
"""

from __future__ import annotations

import os
import re
import sys

PACKAGE = "gymlog"
# uv.lock stores the package name normalized with dashes
LOCK_NAME = PACKAGE.replace("_", "-")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PYPROJECT_PATH = os.path.join(ROOT, "backend", "pyproject.toml")
UV_LOCK_PATH = os.path.join(ROOT, "backend", "uv.lock")
INIT_PATH = os.path.join(ROOT, "backend", "src", PACKAGE, "__init__.py")


def update_pyproject(version: str) -> bool:
    """Set the version in the [project] section of backend/pyproject.toml."""
    with open(PYPROJECT_PATH, encoding="utf-8") as f:
        content = f.read()

    project_match = re.search(r"\[project\].*?(\n\[|\Z)", content, flags=re.DOTALL)
    if not project_match:
        print("Error: [project] section not found in backend/pyproject.toml")
        return False

    section = project_match.group(0)
    updated_section = re.sub(
        r'(version\s*=\s*")[^"]+(")', rf"\g<1>{version}\g<2>", section
    )
    if updated_section == section:
        print("Error: version field not found in [project] section")
        return False

    with open(PYPROJECT_PATH, "w", encoding="utf-8") as f:
        f.write(content.replace(section, updated_section))
    return True


def update_uv_lock(version: str) -> bool:
    """Set the root package's version in backend/uv.lock."""
    with open(UV_LOCK_PATH, encoding="utf-8") as f:
        content = f.read()

    updated = re.sub(
        rf'(name = "{re.escape(LOCK_NAME)}"\nversion = ")[^"]+(")',
        rf"\g<1>{version}\g<2>",
        content,
        count=1,
    )
    if updated == content:
        print(f"Error: {LOCK_NAME} package entry not found in backend/uv.lock")
        return False

    with open(UV_LOCK_PATH, "w", encoding="utf-8") as f:
        f.write(updated)
    return True


def update_init(version: str) -> bool:
    """Set ``__version__`` in the package's __init__.py."""
    with open(INIT_PATH, encoding="utf-8") as f:
        content = f.read()

    if "__version__" in content:
        updated = re.sub(
            r'__version__\s*=\s*"[^"]+"', f'__version__ = "{version}"', content
        )
    else:
        updated = content.rstrip() + f'\n\n__version__ = "{version}"\n'

    with open(INIT_PATH, "w", encoding="utf-8") as f:
        f.write(updated)
    return True


def main(version: str) -> int:
    ok = all(
        [
            update_pyproject(version),
            update_uv_lock(version),
            update_init(version),
        ]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: update_version.py <new-version>")
        sys.exit(1)
    sys.exit(main(sys.argv[1]))
