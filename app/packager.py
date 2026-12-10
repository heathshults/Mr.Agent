"""Package generated project files into a downloadable zip archive."""

import io
import json
import re
import zipfile
from pathlib import PurePosixPath

from app.sandbox import validate_files

# Fixed timestamp keeps archives reproducible.
_ZIP_EPOCH = (2020, 1, 1, 0, 0, 0)

_GITIGNORE = {
    "python": "__pycache__/\n*.pyc\n.venv/\n.pytest_cache/\n.env\n",
    "node": "node_modules/\ndist/\n.env\n",
    "generic": ".env\n.DS_Store\n",
}


def slugify(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower()
    return slug[:50] or "project"


def _detect_stack(files: dict[str, str]) -> str:
    paths = list(files)
    if any(p.endswith(".py") for p in paths):
        return "python"
    if "package.json" in files or any(p.endswith((".js", ".ts", ".tsx", ".jsx")) for p in paths):
        return "node"
    return "generic"


def scaffold_files(
    files: dict[str, str], project_name: str, summary: str = "", command: str = ""
) -> dict[str, str]:
    """Return supporting files (README, .gitignore, manifests) the project does not already have."""
    stack = _detect_stack(files)
    extra: dict[str, str] = {}

    readme = [f"# {project_name}", ""]
    if summary:
        readme += [summary, ""]
    readme += ["## Files", ""] + [f"- `{path}`" for path in sorted(files)] + [""]
    if command:
        readme += ["## Run the tests", "", f"```sh\n{command}\n```", ""]
    extra["README.md"] = "\n".join(readme)
    extra[".gitignore"] = _GITIGNORE[stack]

    if stack == "python":
        extra["requirements.txt"] = "# Add third-party dependencies here\n"
    elif stack == "node":
        manifest = {"name": slugify(project_name), "version": "0.1.0", "private": True}
        if command:
            manifest["scripts"] = {"test": command}
        extra["package.json"] = json.dumps(manifest, indent=2) + "\n"

    return {path: body for path, body in extra.items() if path not in files}


def package_files(
    files: dict[str, str],
    project_name: str = "project",
    *,
    scaffold: bool = True,
    summary: str = "",
    command: str = "",
) -> bytes:
    """Build an in-memory zip with every file under a single `<project-slug>/` root folder."""
    validate_files(files)
    if len({str(PurePosixPath(p)) for p in files}) != len(files):
        raise ValueError("Duplicate file paths.")
    contents = dict(files)
    if scaffold:
        contents.update(scaffold_files(files, project_name, summary, command))
    return create_archive(contents, project_name)


def create_archive(contents: dict[str, str], project_name: str) -> bytes:
    root = slugify(project_name)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(contents):
            info = zipfile.ZipInfo(f"{root}/{PurePosixPath(path)}", date_time=_ZIP_EPOCH)
            info.external_attr = 0o644 << 16
            archive.writestr(info, contents[path])
    return buffer.getvalue()
