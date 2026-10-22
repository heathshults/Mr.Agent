"""Isolated execution of agent-generated code.

Generated files are written to a temp directory and run in a locked-down Docker
container: no network, no capabilities, capped CPU/memory/PIDs, and a hard timeout.
"""

import logging
import re
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

logger = logging.getLogger(__name__)

MAX_OUTPUT_CHARS = 8000
MAX_FILES = 50
MAX_FILE_BYTES = 200_000


@dataclass(frozen=True)
class SandboxResult:
    passed: bool
    output: str
    exit_code: int


class Sandbox(Protocol):
    def run(self, files: dict[str, str], command: str) -> SandboxResult: ...


_SAFE_NAME = re.compile(r"^[A-Za-z0-9_./-]+$")


def is_safe_path(name: str) -> bool:
    path = PurePosixPath(name)
    return bool(
        name
        and _SAFE_NAME.match(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and path.parts
    )


def validate_files(files: dict[str, str]) -> None:
    """Reject paths that could escape the sandbox directory and oversized payloads."""
    if not files:
        raise ValueError("No files were provided to run.")
    if len(files) > MAX_FILES:
        raise ValueError(f"Too many files (max {MAX_FILES}).")
    for name, content in files.items():
        if not is_safe_path(name):
            raise ValueError(f"Unsafe file path: {name!r}")
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError(f"File too large: {name!r}")


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    return text[:MAX_OUTPUT_CHARS] + "\n...[output truncated]"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (subprocess.SubprocessError, OSError):
        return False
    return result.returncode == 0


class DockerSandbox:
    def __init__(self, image: str = "python:3.13-slim", timeout_seconds: int = 60) -> None:
        self._image = image
        self._timeout = timeout_seconds

    def run(self, files: dict[str, str], command: str) -> SandboxResult:
        try:
            validate_files(files)
        except ValueError as exc:
            return SandboxResult(False, f"Invalid files: {exc}", 2)

        container = f"mr-agent-{uuid.uuid4().hex[:12]}"
        with tempfile.TemporaryDirectory(prefix="mr-agent-") as workdir:
            root = Path(workdir)
            for name, content in files.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            root.chmod(0o777)  # container user is unprivileged and must write caches/output
            for path in root.rglob("*"):
                path.chmod(0o777 if path.is_dir() else 0o666)

            args = [
                "docker", "run", "--rm", "--name", container,
                "--network", "none",
                "--cap-drop", "ALL",
                "--security-opt", "no-new-privileges",
                "--memory", "512m", "--cpus", "1", "--pids-limit", "256",
                "--user", "65534:65534",
                "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1",
                "-v", f"{workdir}:/work", "-w", "/work",
                self._image, "sh", "-c", command,
            ]  # fmt: skip
            try:
                proc = subprocess.run(
                    args, capture_output=True, text=True, timeout=self._timeout, check=False
                )
            except subprocess.TimeoutExpired:
                subprocess.run(["docker", "rm", "-f", container], capture_output=True, check=False)
                return SandboxResult(False, f"Timed out after {self._timeout}s.", 124)
            except OSError as exc:
                logger.exception("Docker invocation failed")
                return SandboxResult(False, f"Could not start Docker: {exc}", 125)

        output = _truncate((proc.stdout or "") + (proc.stderr or ""))
        return SandboxResult(proc.returncode == 0, output, proc.returncode)
