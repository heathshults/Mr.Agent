import pytest

from app.sandbox import DockerSandbox, docker_available, validate_files


@pytest.mark.parametrize(
    "files",
    [
        {},
        {"../evil.py": "x"},
        {"/etc/passwd": "x"},
        {"a\\b.py": "x"},
        {"big.py": "x" * 300_000},
    ],
)
def test_validate_files_rejects_unsafe_input(files):
    with pytest.raises(ValueError):
        validate_files(files)


def test_validate_files_accepts_nested_relative_paths():
    validate_files({"pkg/mod.py": "x = 1", "tests/test_mod.py": "pass"})


def test_invalid_files_return_a_failed_result_without_docker():
    result = DockerSandbox().run({"../x.py": "x"}, "true")
    assert not result.passed
    assert "Unsafe file path" in result.output


docker = pytest.mark.skipif(not docker_available(), reason="Docker daemon not available")


@docker
def test_docker_runs_passing_tests():
    files = {
        "m.py": "def add(a, b):\n    return a + b\n",
        "test_m.py": (
            "import unittest\nfrom m import add\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_add(self):\n        self.assertEqual(add(1, 2), 3)\n"
        ),
    }
    result = DockerSandbox().run(files, "python -m unittest discover -v")
    assert result.passed, result.output
    assert "OK" in result.output


@docker
def test_docker_reports_failing_tests():
    files = {
        "test_bad.py": "import unittest\nclass T(unittest.TestCase):\n"
        "    def test_x(self):\n        self.assertEqual(1, 2)\n"
    }
    result = DockerSandbox().run(files, "python -m unittest discover")
    assert not result.passed
    assert "AssertionError" in result.output


@docker
def test_docker_has_no_network():
    code = (
        "import socket\ntry:\n    socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
        "    print('NETWORK')\nexcept OSError:\n    print('ISOLATED')\n"
    )
    result = DockerSandbox().run({"net.py": code}, "python net.py")
    assert "ISOLATED" in result.output


@docker
def test_docker_enforces_timeout():
    result = DockerSandbox(timeout_seconds=3).run(
        {"s.py": "import time\ntime.sleep(30)\n"}, "python s.py"
    )
    assert not result.passed
    assert "Timed out" in result.output
