"""Project Initializer: replace template variables and mark the project as initialized.

Interactive usage (default):
    python3 -m scripts.init

Non-interactive usage (for scaffolding tools):
    python3 scripts/init.py --slug my_project --description "My API" --version 0.1.0
"""

import argparse
import os
import re
import shutil
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

# TOML namespace where the idempotency marker is stored
INIT_MARKER_SECTION = "tool.skeleton.init"
# The monorepo root has no pyproject.toml — the marker lives in the backend's
MARKER_FILE = Path("backend") / "pyproject.toml"


def replace_in_file(
    file_path: str,
    replacements: dict[str, str],
    verbose: bool = True,
) -> bool:
    """Replace template variables in a single file."""
    content: str = ""
    replaced = False

    try:
        with open(file_path, encoding="utf-8") as f:
            content = f.read()

        # Perform all replacements
        for old, new in replacements.items():
            if old in content:
                content = content.replace(old, new)
                replaced = True

        # Write back the modified content only if changes were made
        if replaced:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            if verbose:
                print(f"✓ Updated: {file_path}")
            return True

    except UnicodeDecodeError:
        # Skip binary files
        if verbose:
            print(f"⚠ Skipped binary file: {file_path}")
    except Exception as e:
        if verbose:
            print(f"✗ Error processing {file_path}: {e}")

    return False


def find_files(directory: str | Path) -> Iterator[str]:
    """Recursively find all files in directory."""
    for root, _, files in os.walk(directory, topdown=False):
        for file in files:
            file_path = os.path.join(root, file)

            # Skip .git directory and other VCS directories
            if ".git" in root:
                continue
            # Skip virtual environment if it exists
            if "venv" in root or "env" in root:
                continue
            # Skip node_modules and Next.js build output if they exist
            if "node_modules" in root or ".next" in root:
                continue
            # Skip scripts/init.py itself
            if file_path.endswith("scripts/init.py") or file_path.endswith(
                "scripts\\init.py",
            ):
                continue

            yield file_path


def rename_directories(
    directory: str | Path,
    replacements: dict[str, str],
    verbose: bool = True,
) -> int:
    """Rename directories containing template variables."""
    renamed_count = 0

    if verbose:
        print("\nRenaming directories...")

    for root, dirs, _ in os.walk(directory, topdown=False):
        for dir_name in dirs:
            old_path = os.path.join(root, dir_name)

            # Skip .git and virtual environment directories
            if ".git" in old_path or "venv" in old_path or "env" in old_path:
                continue

            new_name = dir_name
            for old, new in replacements.items():
                if old in dir_name:
                    new_name = new_name.replace(old, new)

            if new_name != dir_name:
                new_path = os.path.join(root, new_name)
                try:
                    shutil.move(old_path, new_path)
                    renamed_count += 1
                    if verbose:
                        print(f"✓ Renamed: {old_path} → {new_path}")
                except Exception as e:
                    if verbose:
                        print(f"✗ Error renaming {old_path}: {e}")

    return renamed_count


def get_default_project_name() -> str:
    """Generate a default project name based on the current directory."""
    current_dir = os.path.basename(os.getcwd())
    # Remove template/skeleton prefixes from the name if present
    for prefix in ["skeleton_", "skeleton-", "template_", "template-", "_"]:
        if current_dir.startswith(prefix):
            current_dir = current_dir[len(prefix) :]
    # Convert to snake_case if it's not already
    if "-" in current_dir:
        current_dir = current_dir.replace("-", "_")
    return current_dir.lower()


def get_user_info() -> tuple[str, str]:
    """Try to get user info from git config."""
    import subprocess

    try:
        name = (
            subprocess.check_output(
                ["git", "config", "user.name"],
                stderr=subprocess.DEVNULL,
            )
            .decode("utf-8")
            .strip()
        )
        email = (
            subprocess.check_output(
                ["git", "config", "user.email"],
                stderr=subprocess.DEVNULL,
            )
            .decode("utf-8")
            .strip()
        )
        return name, email
    except (subprocess.SubprocessError, FileNotFoundError):
        return "", ""


# Simple object holding the resolved initialization inputs
class Args:
    project_slug: str
    version: str
    description: str
    name: str
    email: str
    repository_ssh_url: str
    quiet: bool


def parse_cli_args() -> argparse.Namespace:
    """Parse command line arguments for non-interactive mode."""
    parser = argparse.ArgumentParser(
        prog="scripts.init",
        description="Project Initializer: replace template variables in the project.",
    )
    parser.add_argument("--slug", help="Project slug (package name, snake_case)")
    parser.add_argument("--version", default="0.1.0", help="Initial project version")
    parser.add_argument(
        "--description",
        default="A full-stack service",
        help="Short project description",
    )
    parser.add_argument("--name", default="", help="Author full name")
    parser.add_argument("--email", default="", help="Author email")
    parser.add_argument("--repo", default="", help="Repository SSH URL (optional)")
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-file output",
    )
    return parser.parse_args()


def get_inputs_from_cli(cli_args: argparse.Namespace) -> Args:
    """Build initialization inputs from CLI arguments (non-interactive)."""
    default_name, default_email = get_user_info()

    args = Args()
    args.project_slug = cli_args.slug
    args.version = cli_args.version
    args.description = cli_args.description
    args.name = cli_args.name or default_name or "Developer"
    args.email = cli_args.email or default_email or "dev@example.com"
    args.repository_ssh_url = cli_args.repo
    args.quiet = cli_args.quiet
    return args


def get_user_inputs() -> Args:
    """Get user inputs interactively."""
    default_name, default_email = get_user_info()
    default_project = get_default_project_name()

    # Use git info automatically if available, otherwise prompt the user
    if default_name and default_email:
        print("\nUsing git configuration for user information:")
        print(f"Name: {default_name}")
        print(f"Email: {default_email}")
        name = default_name
        email = default_email
    else:
        print("\nGit configuration not found. Please provide user information:")
        name = input("Your full name: ")
        email = input("Your email address: ")

    print(
        "\nPlease provide the following project information (press Enter to use default values):",
    )
    project_slug = (
        input(f"Project slug (used for package name) [{default_project}]: ")
        or default_project
    )
    version = input("Initial project version [0.1.0]: ") or "0.1.0"
    description = (
        input("Short project description [A full-stack service]: ")
        or "A full-stack service"
    )
    repository_ssh_url = input("Repository SSH URL (optional) []: ") or ""

    args = Args()
    args.project_slug = project_slug
    args.version = version
    args.description = description
    args.name = name
    args.email = email
    args.repository_ssh_url = repository_ssh_url
    args.quiet = False  # Always verbose when using interactive input

    return args


def read_toml_value(file_path: Path, section_path: str) -> str | None:
    """Read a value from a TOML file using a dot-separated path.

    Args:
        file_path: Path to the TOML file
        section_path: Dot-separated path to the value (e.g., "tool.skeleton.init.completed")

    Returns:
        The value if found, None otherwise
    """
    if not file_path.exists():
        return None

    try:
        # Split the section path into parts
        parts = section_path.split(".")
        section_parts = parts[
            :-1
        ]  # All parts except the last one form the section path
        key = parts[-1]  # The last part is the key

        # Create the full section path
        full_section = ".".join(section_parts)

        # Read the file and search for the value
        with open(file_path, encoding="utf-8") as f:
            content = f.read()

        # Process the file line by line
        lines = content.split("\n")
        in_section = False

        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue

            # Check if this line is a section header
            section_match = re.match(r"^\[(.*)\]", line)
            if section_match:
                # If we find the exact section, mark that we're in the right section
                section_name = section_match.group(1)
                in_section = section_name == full_section
                continue

            # If we're in the right section, look for the key
            if in_section:
                key_match = re.match(rf"^{key}\s*=\s*(.+)$", line)
                if key_match:
                    value = key_match.group(1).strip()
                    # Remove quotes if present
                    if (value.startswith('"') and value.endswith('"')) or (
                        value.startswith("'") and value.endswith("'")
                    ):
                        value = value[1:-1]
                    return value

        return None
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
        return None


def update_toml_file(
    file_path: Path, section_path: str, value: Any, verbose: bool = True
) -> bool:
    """Update a value in a TOML file.

    Args:
        file_path: Path to the TOML file
        section_path: Dot-separated path to the value (e.g., "tool.skeleton.init.completed")
        value: The value to set
        verbose: Whether to print status messages

    Returns:
        True if successful, False otherwise
    """
    try:
        # Split the section path into parts
        parts = section_path.split(".")

        # Format the value based on its type
        if isinstance(value, bool):
            formatted_value = "true" if value else "false"
        elif isinstance(value, (int, float)):
            formatted_value = str(value)
        elif isinstance(value, str):
            formatted_value = f'"{value}"'
        else:
            formatted_value = f'"{str(value)}"'

        if file_path.exists():
            # Read the existing file
            with open(file_path, encoding="utf-8") as f:
                lines = f.readlines()

            # Check if the sections and key already exist
            key_exists = False
            section_indices = {}
            current_section = ""

            for i, line in enumerate(lines):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                # Check for section headers
                section_match = re.match(r"^\[(.+)\]", line)
                if section_match:
                    current_section = section_match.group(1)
                    section_indices[current_section] = i

                # Check for the key in the last section
                if current_section == ".".join(parts[:-1]):
                    key_match = re.match(rf"^{parts[-1]}\s*=\s*(.+)$", line)
                    if key_match:
                        key_exists = True
                        lines[i] = f"{parts[-1]} = {formatted_value}\n"

            # If the key exists, write the updated file
            if key_exists:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.writelines(lines)
                if verbose:
                    print(f"✓ Updated {section_path} in {file_path}")
                return True

            # If the key doesn't exist but the section does, add the key
            section_path = ".".join(parts[:-1])
            if section_path in section_indices:
                section_index = section_indices[section_path]
                # Find the end of the section
                end_index = len(lines)
                for i in range(section_index + 1, len(lines)):
                    if re.match(r"^\[.+\]", lines[i].strip()):
                        end_index = i
                        break

                # Insert the key at the end of the section
                lines.insert(end_index, f"{parts[-1]} = {formatted_value}\n")
                with open(file_path, "w", encoding="utf-8") as f:
                    f.writelines(lines)
                if verbose:
                    print(
                        f"✓ Added {parts[-1]} to section {section_path} in {file_path}"
                    )
                return True

            # If the section doesn't exist, create the section and the key
            new_lines = []

            # Create the full section path
            section_path = ".".join(parts[:-1])
            new_lines.append(f"[{section_path}]\n")

            # Add the key
            new_lines.append(f"{parts[-1]} = {formatted_value}\n")

            # Append the new sections and key to the file
            with open(file_path, "a", encoding="utf-8") as f:
                f.write("\n")  # Add a blank line for separation
                f.writelines(new_lines)

            if verbose:
                print(
                    f"✓ Created section {section_path} and added {parts[-1]} in {file_path}"
                )
            return True
        else:
            # Create a new file with the section and key
            new_lines = []

            # Create the full section path
            section_path = ".".join(parts[:-1])
            new_lines.append(f"[{section_path}]\n")

            # Add the key
            new_lines.append(f"{parts[-1]} = {formatted_value}\n")

            # Write the new file
            with open(file_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)

            if verbose:
                print(f"✓ Created {file_path} with {section_path} = {value}")
            return True

    except Exception as e:
        if verbose:
            print(f"✗ Error updating {file_path}: {e}")
        return False


def main() -> None:
    """Main function to initialize the project."""
    # Get the project root directory (assuming script is in scripts/)
    project_root = Path(__file__).parent.parent

    # Check if initialization has already been done by looking at the marker
    pyproject_path = project_root / MARKER_FILE
    if pyproject_path.exists():
        try:
            completed = read_toml_value(
                pyproject_path,
                f"{INIT_MARKER_SECTION}.completed",
            )
            if completed and completed.lower() == "true":
                print("Project has already been initialized. Skipping initialization.")
                return
        except Exception as e:
            print(f"Error reading pyproject.toml: {e}")
            # Continue with initialization if there's an error reading the file

    # Get inputs: non-interactively when --slug is provided, interactively otherwise
    cli_args = parse_cli_args()
    if cli_args.slug:
        args = get_inputs_from_cli(cli_args)
    else:
        args = get_user_inputs()
    verbose = not args.quiet

    # Print welcome message
    if verbose:
        print("\n Project Initializer ")
        print("=" * 50)
        print(f"Project directory: {project_root}")
        print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 50 + "\n")

    # Create replacements' dictionary from arguments
    # Convert project_slug to a more readable project name (e.g., my_project -> MyProject)
    project_name = args.project_slug.replace("_", " ").title().replace(" ", "")

    replacements = {
        "cookie_project_name": project_name,
        "cookie_project_description": args.description,
        "cookie_project_slug": args.project_slug,
        # uv.lock stores the package name normalized with dashes
        "cookie-project-slug": args.project_slug.replace("_", "-"),
        "cookie_project_version": args.version,
        "cookie_full_name": args.name,
        "cookie_email@example.com": args.email,
        "cookie_repository_ssh_url": args.repository_ssh_url,
    }

    if verbose:
        print("Project Configuration:")
        for key, value in replacements.items():
            print(f"{key.replace('cookie_', '')}: {value}")
        print("=" * 50 + "\n")
        print("Replacing variables in files...")

    # First, replace content in files
    files_processed = 0
    files_updated = 0

    for file_path in find_files(project_root):
        files_processed += 1
        if replace_in_file(file_path, replacements, verbose):
            files_updated += 1

    # Then, rename directories
    dirs_renamed = rename_directories(project_root, replacements, verbose)

    # Update the marker file to indicate initialization is complete
    pyproject_path = project_root / MARKER_FILE

    # Update the completed flag
    update_success = update_toml_file(
        pyproject_path, f"{INIT_MARKER_SECTION}.completed", True, verbose
    )

    # Update the timestamp
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    update_toml_file(
        pyproject_path, f"{INIT_MARKER_SECTION}.timestamp", timestamp, verbose
    )

    if not update_success and verbose:
        print("✗ Failed to update pyproject.toml with initialization status")

    # Print summary
    if verbose:
        print("\n" + "=" * 50)
        print("✓ Project initialization complete!")
        print(f"Files processed: {files_processed}")
        print(f"Files updated: {files_updated}")
        print(f"Directories renamed: {dirs_renamed}")
        print("=" * 50)
        print(f"\nYour project '{args.project_slug}' is ready to use!")
        print("Run 'make setup' to install dependencies for both services.")
    else:
        print(f"Project '{args.project_slug}' initialized successfully.")


if __name__ == "__main__":
    main()
