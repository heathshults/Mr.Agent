import io
import json
import zipfile

import pytest

from app.web_packager import extract_files, package_web_project
from tests.test_api import settings  # noqa: F401


def archive(markdown, framework):
    return zipfile.ZipFile(io.BytesIO(package_web_project(markdown, framework)))


def test_next_project_packages_named_files_and_imported_dependencies():
    response = """### `app/page.js`
```jsx
import { motion } from "framer-motion";
import Button from "@mui/material/Button";
export default function Page() { return <motion.div><Button>Hi</Button></motion.div>; }
```

**app/page2/page.js**
```jsx
export default function Page() { return <div>Page two</div>; }
```

Use Tailwind and add the @tailwind directives to globals.css.
"""
    with archive(response, "next") as result:
        paths = result.namelist()
        assert "generated-project/app/page2/page.js" in paths
        assert "generated-project/app/layout.jsx" in paths
        assert "generated-project/app/globals.css" in paths
        assert "generated-project/postcss.config.cjs" in paths
        package = json.loads(result.read("generated-project/package.json"))
        assert package["dependencies"]["next"] == "latest"
        assert package["dependencies"]["framer-motion"] == "latest"
        assert package["dependencies"]["@mui/material"] == "latest"
        assert package["devDependencies"]["tailwindcss"] == "^3.4.0"
        assert package["scripts"]["dev"] == "next dev"


def test_react_preserves_manifest_versions_and_scaffolds_entry():
    response = """**package.json**
```json
{"name":"mine","dependencies":{"react":"^18.0.0"},"scripts":{"dev":"custom"}}
```
### src/App.tsx
```tsx
import React from "react";
import {thing} from "@scope/pkg/sub";
import "./style.css";
export default function App() { return <div>{thing}</div>; }
```
### src/style.css
```css
body { margin: 0 }
```
"""
    with archive(response, "react") as result:
        package = json.loads(result.read("generated-project/package.json"))
        assert package["name"] == "mine"
        assert package["dependencies"]["react"] == "^18.0.0"
        assert package["dependencies"]["react-dom"] == "^18.0.0"
        assert package["dependencies"]["@scope/pkg"] == "latest"
        assert "./style.css" not in package["dependencies"]
        assert package["scripts"]["dev"] == "custom"
        assert package["devDependencies"]["typescript"] == "latest"
        assert b'src/main.jsx' in result.read("generated-project/index.html")
        assert b'./App.tsx' in result.read("generated-project/src/main.jsx")


def test_html_and_nonliteral_imports():
    response = """**index.html**
```html
<h1>Hello</h1>
```
"""
    with archive(response, "html") as result:
        assert b"<h1>Hello</h1>" in result.read("generated-project/index.html")
        assert "generated-project/package.json" not in result.namelist()
    with pytest.raises(ValueError, match="bare npm imports"):
        package_web_project(response + "\n**main.js**\n```js\nimport x from 'x';\n```\n", "html")


def test_reports_dynamic_imports_and_rejects_missing_local_files():
    response = """**src/App.jsx**
```jsx
export default function App() { return <div/>; }
const module = import(name);
```
"""
    with archive(response, "react") as result:
        assert b"non-literal imports" in result.read("generated-project/PACKAGING-NOTES.md")
    broken = response.replace('const module = import(name);', 'import "./missing.css";')
    with pytest.raises(ValueError, match="Missing local import"):
        package_web_project(broken, "react")


def test_css_imports_are_included_as_dependencies_and_local_imports_are_checked():
    response = """**src/App.jsx**
```jsx
import "./style.css";
export default function App() { return <div/>; }
```
**src/style.css**
```css
@import "bootstrap/dist/css/bootstrap.css";
@import url("./extra.css");
```
**src/extra.css**
```css
body { margin: 0 }
```
"""
    with archive(response, "react") as result:
        manifest = json.loads(result.read("generated-project/package.json"))
        assert manifest["dependencies"]["bootstrap"] == "latest"


def test_alias_route_paths_and_non_import_strings_do_not_become_dependencies():
    response = """**app/page.js**
```jsx
import Button from "@/components/Button";
// import imaginary from "commented-out";
const text = 'import x from "not-an-import"';
export default function Page() { return <Button/>; }
```
**components/Button.jsx**
```jsx
export default function Button() { return <button>Hi</button>; }
```
**app/posts/[id]/page.js**
```jsx
export default function Page() { return <div/>; }
```
"""
    with archive(response, "next") as result:
        manifest = json.loads(result.read("generated-project/package.json"))
        assert "commented-out" not in manifest["dependencies"]
        assert "not-an-import" not in manifest["dependencies"]
        assert "generated-project/app/posts/[id]/page.js" in result.namelist()
        assert "generated-project/jsconfig.json" in result.namelist()


def test_next_tailwind_preserves_client_directive_and_pages_router():
    response = """**pages/index.js**
```jsx
export default function Home() { return <div>Home</div>; }
```
**pages/_app.js**
```jsx
"use client";
export default function App({Component, pageProps}) { return <Component {...pageProps}/>; }
```
Use Tailwind.
"""
    with archive(response, "next") as result:
        app = result.read("generated-project/pages/_app.js").decode()
        assert app.startswith('"use client";')
        assert '../styles/globals.css' in app
        assert '@import "tailwindcss"' in result.read("generated-project/styles/globals.css").decode()
        package = json.loads(result.read("generated-project/package.json"))
        assert package["devDependencies"]["@tailwindcss/postcss"] == "latest"


def test_common_label_styles_are_accepted():
    response = """### 1. `src/App.jsx`
```jsx
export default function App() { return <div/>; }
```
**File: src/util.js**
```js
export const x = 1;
```
Create `src/style.css`:
```css
body { margin: 0 }
```
```js title="src/other.js"
export const y = 2;
```
```html
<!-- index.html -->
<h1>Hi</h1>
```
```sh
npm install
```
"""
    assert set(extract_files(response)) == {
        "src/App.jsx", "src/util.js", "src/style.css", "src/other.js", "index.html"
    }


def test_single_html_page_is_promoted_to_index():
    with archive("```html\n<h1>Hi</h1>\n```\n", "html") as result:
        assert b"<h1>Hi</h1>" in result.read("generated-project/index.html")
        assert b"untitled_0.html" in result.read("generated-project/PACKAGING-NOTES.md")
    with archive("**home.html**\n```html\n<h1>Hi</h1>\n```\n", "html") as result:
        assert "generated-project/home.html" not in result.namelist()
        assert b"`home.html` was renamed" in result.read("generated-project/PACKAGING-NOTES.md")


def test_html_without_a_clear_entry_page_is_rejected():
    two_pages = "**a.html**\n```html\nA\n```\n**b.html**\n```html\nB\n```\n"
    with pytest.raises(ValueError, match="a.html, b.html"):
        package_web_project(two_pages, "html")
    linked = "**home.html**\n```html\n<script src='app.js'></script>\n```\n**app.js**\n```js\nlocation = 'home.html'\n```\n"
    with pytest.raises(ValueError, match="index.html"):
        package_web_project(linked, "html")


def test_unnamed_blocks_get_numbered_default_names():
    response = """```js
console.log('a')
```
**untitled_1.css**
```css
body {}
```
```css
p {}
```
```jsx
export default () => null;
```
```
plain
```
"""
    assert set(extract_files(response)) == {
        "untitled_0.js", "untitled_1.css", "untitled_2.css", "untitled_3.jsx", "untitled_4.txt",
    }


@pytest.mark.parametrize(
    "response",
    [
        "**../escape.js**\n```js\nx\n```\n",
        "**src/a.js**\n```js\nx\n```\n**src/a.js**\n```js\ny\n```\n",
        "**src/a.js**\n```js\nconst x = 1;\n",
    ],
)
def test_rejects_unsafe_duplicate_or_missing_filenames(response):
    with pytest.raises(ValueError):
        extract_files(response)


def test_package_api_reports_invalid_code_and_returns_zip(make_graph, settings):  # noqa: F811
    from tests.conftest import ScriptedLLM
    from tests.test_api import client_for

    with client_for(make_graph(ScriptedLLM()), settings) as client:
        response = client.post(
            "/api/package/web",
            json={"reply": "**index.html**\n```html\n<h1>Hi</h1>\n```", "framework": "html"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        assert "generated-project/index.html" in zipfile.ZipFile(io.BytesIO(response.content)).namelist()
        invalid = client.post("/api/package/web", json={"reply": "no files", "framework": "react"})
        assert invalid.status_code == 422
        assert "No named files" in invalid.json()["detail"]
