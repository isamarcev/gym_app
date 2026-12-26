"""Tests for the project initializer script.

The script lives at the monorepo root (``scripts/init.py``), outside the
backend package, so it is loaded via importlib instead of a package import.
"""

import argparse
import importlib.util
from pathlib import Path

_INIT_PATH = Path(__file__).resolve().parents[4] / "scripts" / "init.py"
_spec = importlib.util.spec_from_file_location("skeleton_init", _INIT_PATH)
assert _spec is not None and _spec.loader is not None
_init = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_init)

INIT_MARKER_SECTION = _init.INIT_MARKER_SECTION
MARKER_FILE = _init.MARKER_FILE
find_files = _init.find_files
get_inputs_from_cli = _init.get_inputs_from_cli
read_toml_value = _init.read_toml_value
rename_directories = _init.rename_directories
replace_in_file = _init.replace_in_file
update_toml_file = _init.update_toml_file

# Tokens are built via concatenation so that scripts/init.py does not
# replace them inside this test file when a real project is initialized.
TOKEN_NAME = "cookie_" + "project_name"
TOKEN_DESCRIPTION = "cookie_" + "project_description"
TOKEN_SLUG = "cookie_" + "project_slug"
TOKEN_VERSION = "cookie_" + "project_version"
TOKEN_FULL_NAME = "cookie_" + "full_name"
TOKEN_EMAIL = "cookie_" + "email@example.com"
TOKEN_REPO = "cookie_" + "repository_ssh_url"

REPLACEMENTS = {
    TOKEN_NAME: "MyProject",
    TOKEN_DESCRIPTION: "A test project",
    TOKEN_SLUG: "my_project",
    TOKEN_VERSION: "0.1.0",
    TOKEN_FULL_NAME: "Test User",
    TOKEN_EMAIL: "test@example.com",
    TOKEN_REPO: "",
}


def test_replace_in_file_replaces_tokens(tmp_path: Path):
    file = tmp_path / "example.py"
    file.write_text(f'NAME = "{TOKEN_SLUG}"\nDESC = "{TOKEN_DESCRIPTION}"\n')

    assert replace_in_file(str(file), REPLACEMENTS, verbose=False) is True

    content = file.read_text()
    assert "cookie_" not in content
    assert 'NAME = "my_project"' in content
    assert 'DESC = "A test project"' in content


def test_replace_in_file_no_tokens_returns_false(tmp_path: Path):
    file = tmp_path / "plain.txt"
    file.write_text("nothing to replace here\n")

    assert replace_in_file(str(file), REPLACEMENTS, verbose=False) is False


def test_find_files_skips_git_and_venv(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("x = 1\n")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("git\n")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "lib.py").write_text("venv\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "mod.js").write_text("js\n")

    found = [Path(p).name for p in find_files(tmp_path)]

    assert "app.py" in found
    assert "config" not in found
    assert "lib.py" not in found
    assert "mod.js" not in found


def test_rename_directories_renames_token_dirs(tmp_path: Path):
    package_dir = tmp_path / "src" / TOKEN_SLUG
    package_dir.mkdir(parents=True)
    (package_dir / "module.py").write_text("x = 1\n")

    renamed = rename_directories(tmp_path, REPLACEMENTS, verbose=False)

    assert renamed == 1
    assert (tmp_path / "src" / "my_project" / "module.py").exists()
    assert not (tmp_path / "src" / TOKEN_SLUG).exists()


def test_update_and_read_toml_marker(tmp_path: Path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "my_project"\n')

    assert update_toml_file(
        pyproject,
        f"{INIT_MARKER_SECTION}.completed",
        True,
        verbose=False,
    )

    value = read_toml_value(pyproject, f"{INIT_MARKER_SECTION}.completed")
    assert value == "true"

    # The project section stays intact
    assert read_toml_value(pyproject, "project.name") == "my_project"


def test_update_toml_marker_is_idempotent(tmp_path: Path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "my_project"\n')

    update_toml_file(pyproject, f"{INIT_MARKER_SECTION}.completed", True, verbose=False)
    update_toml_file(pyproject, f"{INIT_MARKER_SECTION}.completed", True, verbose=False)

    content = pyproject.read_text()
    assert content.count("completed = true") == 1


def test_marker_lives_in_backend_pyproject(tmp_path: Path):
    """The monorepo marker path resolves to backend/pyproject.toml."""
    (tmp_path / "backend").mkdir()
    marker_path = tmp_path / MARKER_FILE
    marker_path.write_text('[project]\nname = "my_project"\n')

    update_toml_file(
        marker_path,
        f"{INIT_MARKER_SECTION}.completed",
        True,
        verbose=False,
    )

    assert marker_path == tmp_path / "backend" / "pyproject.toml"
    assert read_toml_value(marker_path, f"{INIT_MARKER_SECTION}.completed") == "true"


def test_get_inputs_from_cli_builds_args():
    cli_args = argparse.Namespace(
        slug="demo_api",
        version="1.2.3",
        description="Demo",
        name="Dev",
        email="dev@example.com",
        repo="",
        quiet=True,
    )

    args = get_inputs_from_cli(cli_args)

    assert args.project_slug == "demo_api"
    assert args.version == "1.2.3"
    assert args.description == "Demo"
    assert args.name == "Dev"
    assert args.email == "dev@example.com"
    assert args.quiet is True
