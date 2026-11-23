import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.packager import package_files, slugify
from app.sandbox import SandboxResult
from app.schemas import CodeBundle, RouteDecision
from tests.test_api import *  # noqa: F401,F403  (fixtures)
from tests.test_api import client_for
from tests.conftest import FakeSandbox, ScriptedLLM, bundle, route


def names(data: bytes) -> set[str]:
    return set(zipfile.ZipFile(io.BytesIO(data)).namelist())


def test_zip_round_trip_with_scaffold():
    data = package_files({"app/main.py": "print(1)"}, "My App!", command="pytest")
    archive = zipfile.ZipFile(io.BytesIO(data))
    assert archive.read("my-app/app/main.py") == b"print(1)"
    assert {"my-app/README.md", "my-app/.gitignore", "my-app/requirements.txt"} <= set(
        archive.namelist()
    )
    assert "pytest" in archive.read("my-app/README.md").decode()


def test_scaffold_off_and_no_overwrite():
    assert names(package_files({"a.py": "x"}, "p", scaffold=False)) == {"p/a.py"}
    data = package_files({"README.md": "mine", "a.py": "x"}, "p")
    assert zipfile.ZipFile(io.BytesIO(data)).read("p/README.md") == b"mine"


def test_node_scaffold_adds_package_json():
    assert "p/package.json" in names(package_files({"index.js": "x"}, "p", command="npm test"))


@pytest.mark.parametrize("bad", ["../x.py", "/etc/passwd", "a b.py"])
def test_rejects_unsafe_paths(bad):
    with pytest.raises(ValueError):
        package_files({bad: "x"})


def test_rejects_empty_and_duplicates():
    with pytest.raises(ValueError):
        package_files({})
    with pytest.raises(ValueError):
        package_files({"a.py": "x", "./a.py": "y"})


def test_slugify():
    assert slugify("  Hello, World  ") == "hello-world"
    assert slugify("!!!") == "project"


def test_package_endpoint(make_graph, settings):
    llm = ScriptedLLM(structured={RouteDecision: [route("code")], CodeBundle: [bundle()]})
    graph = make_graph(llm, FakeSandbox([SandboxResult(True, "OK", 0)]))
    with client_for(graph, settings) as client:
        tid = client.post("/api/chat", json={"message": "build", "verify": True}).json()["thread_id"]
        res = client.get(f"/api/threads/{tid}/package")
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/zip"
        assert any(n.endswith("/main.py") for n in names(res.content))
        assert client.get("/api/threads/nope/package").status_code == 404
        assert client.get("/api/threads/bad id/package").status_code == 422
