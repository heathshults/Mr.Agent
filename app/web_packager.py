"""Build downloadable web projects from file-labelled Markdown code blocks."""

import json
import posixpath
import re
from pathlib import PurePosixPath
from typing import Literal

import tinycss2
import tree_sitter_javascript
import tree_sitter_typescript
from markdown_it import MarkdownIt
from tree_sitter import Language, Node, Parser

from app.packager import create_archive
from app.sandbox import MAX_FILE_BYTES, MAX_FILES

WebFramework = Literal["html", "react", "next"]
_SAFE_PATH = re.compile(r"^[A-Za-z0-9_./@+()\[\]-]+$")
_FILE_NAME = re.compile(r"^(?:[A-Za-z0-9_./@+()\[\]-]+\.[A-Za-z0-9]+|\.[A-Za-z0-9_-]+)$")
_EXTENSIONLESS_FILES = {"Dockerfile", "Makefile", "LICENSE", "README", "Procfile"}
_LANGUAGE_SUFFIXES = {
    "js": ".js", "javascript": ".js", "jsx": ".jsx", "ts": ".ts", "typescript": ".ts",
    "tsx": ".tsx", "css": ".css", "html": ".html", "json": ".json", "md": ".md",
    "markdown": ".md", "yaml": ".yaml", "yml": ".yaml", "mjs": ".mjs", "cjs": ".cjs",
}
_JS_EXTENSIONS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
_BUILTINS = {
    "assert", "async_hooks", "buffer", "child_process", "cluster", "console", "constants",
    "crypto", "dgram", "diagnostics_channel", "dns", "domain", "events", "fs", "http",
    "http2", "https", "module", "net", "os", "path", "perf_hooks", "process", "punycode",
    "querystring", "readline", "repl", "stream", "string_decoder", "sys", "test", "timers",
    "tls", "trace_events", "tty", "url", "util", "v8", "vm", "wasi", "worker_threads", "zlib",
}


def _validate_web_files(files: dict[str, str]) -> None:
    if not files:
        raise ValueError("No named files were found in the generated response.")
    if len(files) > MAX_FILES:
        raise ValueError(f"Too many files (max {MAX_FILES}).")
    normalized = set()
    for name, content in files.items():
        path = PurePosixPath(name)
        if (
            not _SAFE_PATH.fullmatch(name)
            or path.is_absolute()
            or ".." in path.parts
            or not path.parts
        ):
            raise ValueError(f"Unsafe file path: {name!r}")
        if str(path) in normalized:
            raise ValueError(f"Duplicate file path: {name!r}")
        normalized.add(str(path))
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError(f"File too large: {name!r}")


def _is_file_name(name: str) -> bool:
    return bool(_FILE_NAME.fullmatch(name)) or PurePosixPath(name).name in _EXTENSIONLESS_FILES


def _clean_candidate(text: str) -> str:
    text = re.sub(r"^(?:file|filename):\s*", "", text.strip(), flags=re.IGNORECASE)
    return text.strip("*`'\"<>,;: ").removeprefix("./")


def _block_name(tokens: list, i: int) -> str:
    """Find a fence's filename: the label above it, a fence attribute, or a first-line comment."""
    token = tokens[i]
    candidates: list[str] = []
    if i >= 3 and tokens[i - 1].type in ("paragraph_close", "heading_close"):
        label = tokens[i - 2]
        if label.type == "inline":
            text = label.content.strip()
            candidates.append(_clean_candidate(text))
            if len(text) <= 80:
                spans = re.findall(r"`([^`]+)`", text) + re.findall(r"\*\*([^*]+)\*\*", text)
                candidates += [_clean_candidate(span) for span in spans]
                words = re.sub(r"^(?:\d+[.)]|[-*+])\s+", "", text).split()
                candidates += [_clean_candidate(word) for word in words]
    attribute = re.search(r"""(?:title|file|filename)=["']?([^"'\s]+)""", token.info)
    if attribute:
        candidates.append(_clean_candidate(attribute.group(1)))
    comment = re.match(
        r"\s*(?://|#|/\*|<!--)\s*(?:file(?:name)?:\s*)?(\S+?)\s*(?:\*/|-->)?\s*(?:\n|$)",
        token.content,
    )
    if comment:
        candidates.append(_clean_candidate(comment.group(1)))
    return next((name for name in candidates if name and _is_file_name(name)), "")


def extract_files(markdown: str) -> dict[str, str]:
    """Extract fenced blocks immediately following a standalone filename."""
    tokens = MarkdownIt().parse(markdown)
    lines = markdown.splitlines()
    files: dict[str, str] = {}
    unnamed = []
    for i, token in enumerate(tokens):
        if token.type != "fence":
            continue
        closing = lines[token.map[1] - 1].strip() if token.map else ""
        if not re.fullmatch(re.escape(token.markup[0]) + "{" + str(len(token.markup)) + ",}", closing):
            raise ValueError("A code block is not closed; the generated response may be incomplete.")
        name = _block_name(tokens, i)
        if not name:
            if token.info.strip().lower().split(" ", 1)[0] in {
                "sh", "shell", "bash", "console", "text", "plaintext"
            }:
                continue
            unnamed.append(token)
            continue
        if name in files:
            raise ValueError(f"Duplicate file path: {name!r}")
        files[name] = token.content
    # Unnamed blocks get untitled_0, untitled_1, ... once every explicit name is known.
    counter = 0
    for token in unnamed:
        language = token.info.strip().lower().split(" ", 1)[0]
        suffix = _LANGUAGE_SUFFIXES.get(language, ".txt")
        while f"untitled_{counter}{suffix}" in files:
            counter += 1
        files[f"untitled_{counter}{suffix}"] = token.content
        counter += 1
    _validate_web_files(files)
    return files


def _walk(node: Node):
    pending = [node]
    while pending:
        current = pending.pop()
        yield current
        pending.extend(reversed(current.children))


def _imports(path: str, content: str) -> tuple[set[str], bool]:
    ext = PurePosixPath(path).suffix
    if ext == ".css":
        imports = set()
        for rule in tinycss2.parse_stylesheet(content, skip_comments=True, skip_whitespace=True):
            if rule.type != "at-rule" or rule.lower_at_keyword != "import":
                continue
            tokens = [token for token in rule.prelude if token.type not in ("whitespace", "comment")]
            if not tokens:
                continue
            token = tokens[0]
            if token.type in ("string", "url"):
                imports.add(token.value)
            elif token.type == "function" and token.lower_name == "url":
                arguments = [arg for arg in token.arguments if arg.type not in ("whitespace", "comment")]
                if len(arguments) == 1 and arguments[0].type == "string":
                    imports.add(arguments[0].value)
        return imports, False
    if ext not in _JS_EXTENSIONS:
        return set(), False
    language = (
        tree_sitter_typescript.language_tsx()
        if ext == ".tsx"
        else tree_sitter_typescript.language_typescript()
        if ext == ".ts"
        else tree_sitter_javascript.language()
    )
    source = content.encode("utf-8")
    tree = Parser(Language(language)).parse(source)
    if tree.root_node.has_error:
        raise ValueError(f"Cannot parse JavaScript or TypeScript in {path}.")
    imports: set[str] = set()
    unresolved = False
    for node in _walk(tree.root_node):
        literal = None
        if node.type in ("import_statement", "export_statement"):
            literal = node.child_by_field_name("source")
        elif node.type == "call_expression":
            function = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            if function and args and source[function.start_byte:function.end_byte] in (
                b"require", b"import"
            ):
                literal = args.named_children[0] if args.named_children else None
                if literal is None or literal.type != "string":
                    unresolved = True
        if literal and literal.type == "string":
            raw = source[literal.start_byte + 1:literal.end_byte - 1].decode("utf-8")
            if "\\" in raw:
                unresolved = True
            else:
                imports.add(raw)
    return imports, unresolved


def _package_name(specifier: str) -> str | None:
    if specifier.startswith((".", "/", "#", "~", "@/")):
        return None
    if specifier.startswith(("node:", "http:", "https:", "data:")):
        return None
    parts = specifier.split("/")
    if parts[0] in _BUILTINS:
        return None
    if specifier.startswith("@"):
        if len(parts) < 2 or not parts[1]:
            raise ValueError(f"Cannot identify dependency from import {specifier!r}.")
        name = "/".join(parts[:2])
    else:
        name = parts[0]
    if not re.fullmatch(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+", name):
        raise ValueError(f"Cannot identify dependency from import {specifier!r}.")
    return name


def _check_local_imports(files: dict[str, str]) -> None:
    extensions = ("", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".json", ".css")
    for path, content in files.items():
        imports, _ = _imports(path, content)
        for item in imports:
            if item.startswith("."):
                base = posixpath.normpath(posixpath.join(posixpath.dirname(path), item))
            elif item.startswith("@/"):
                root = "src" if any(p.startswith("src/") for p in files) else "."
                base = posixpath.normpath(posixpath.join(root, item[2:]))
            else:
                continue
            candidates = [base + ext for ext in extensions]
            candidates += [base + "/index" + ext for ext in extensions[1:]]
            if not any(candidate in files for candidate in candidates):
                raise ValueError(f"Missing local import {item!r} in {path}.")


def _manifest(files: dict[str, str]) -> dict:
    if "package.json" not in files:
        return {}
    try:
        manifest = json.loads(files["package.json"])
    except json.JSONDecodeError as exc:
        raise ValueError("Generated package.json is not valid JSON.") from exc
    if not isinstance(manifest, dict):
        raise ValueError("Generated package.json must contain a JSON object.")  # noqa: TRY004
    return manifest


def _promote_single_page(files: dict[str, str]) -> str:
    """Rename the only .html file to index.html; return its old name, or "" if not applicable."""
    pages = [path for path in files if path.endswith(".html")]
    if len(pages) != 1:
        return ""
    old = pages[0]
    if any(old in content or PurePosixPath(old).name in content
           for path, content in files.items() if path != old):
        return ""
    files["index.html"] = files.pop(old)
    return old


def package_web_project(markdown: str, framework: WebFramework) -> bytes:
    files = extract_files(markdown)
    promoted = ""
    imports: set[str] = set()
    unresolved = []
    for path, content in files.items():
        found, dynamic = _imports(path, content)
        imports.update(found)
        if dynamic:
            unresolved.append(path)

    dependencies = {name for item in imports if (name := _package_name(item))}
    if framework == "html":
        if dependencies:
            raise ValueError(
                "Standard HTML cannot use bare npm imports without a build tool: "
                + ", ".join(sorted(dependencies))
            )
        if "index.html" not in files:
            renamed = _promote_single_page(files)
            if renamed:
                promoted = renamed
            else:
                pages = sorted(path for path in files if path.endswith(".html"))
                raise ValueError(
                    "Standard HTML projects need a generated index.html file."
                    + (f" Found several pages instead: {', '.join(pages)}." if pages else "")
                )
    else:
        _scaffold_framework(files, framework, dependencies, markdown, imports)
    _check_local_imports(files)

    notes = [
        "# Packaging notes", "",
        "Review generated code, assets, environment variables and configuration before running it.",
        "This project has not been installed or build-verified by Mr.Agent.", "",
    ]
    if framework == "html":
        notes += ["Open `index.html`, or serve the project with a static web server.", ""]
        if promoted:
            notes += [f"`{promoted}` was renamed to `index.html` because it was the only page.", ""]
    else:
        notes += [
            "Run `npm install` followed by `npm run dev`.",
            "Unspecified dependency versions use `latest`, except legacy Tailwind 3 scaffolds.",
            "Review dependency versions and packages before installation; compatibility is not verified.",
            "",
        ]
    if unresolved:
        notes += [
            "Review non-literal imports or require calls in: " + ", ".join(sorted(unresolved)),
            "Their dependencies could not be determined automatically.", "",
        ]
    unsupported_aliases = sorted(item for item in imports if item.startswith(("~", "#")))
    if unsupported_aliases:
        notes += [
            "Review these imports and configure their aliases or dependencies: "
            + ", ".join(unsupported_aliases), "",
        ]
    if "PACKAGING-NOTES.md" in files:
        raise ValueError("Generated files already contain PACKAGING-NOTES.md.")
    files["PACKAGING-NOTES.md"] = "\n".join(notes)
    _validate_web_files(files)
    return create_archive(files, "generated-project")


def _scaffold_framework(
    files: dict[str, str],
    framework: Literal["react", "next"],
    dependencies: set[str],
    markdown: str,
    imports: set[str],
) -> None:
    manifest = _manifest(files)
    manifest.setdefault("name", "generated-project")
    manifest.setdefault("version", "0.1.0")
    manifest.setdefault("private", True)
    sections = {}
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        value = manifest.setdefault(section, {})
        if not isinstance(value, dict):
            raise ValueError(f"package.json {section} must be an object.")  # noqa: TRY004
        sections[section] = value
    declared = set().union(*(set(values) for values in sections.values()))
    runtime = sections["dependencies"]
    dev = sections["devDependencies"]
    uses_tailwind = bool(
        re.search(r"\btailwind(?:css)?\b", markdown, re.IGNORECASE)
        or "tailwindcss" in declared
    )
    legacy_tailwind = bool(re.search(r"@tailwind\b", markdown))
    required = {"react", "react-dom"}
    if "@mui/icons-material" in dependencies:
        required.add("@mui/material")
    if "@mui/material" in dependencies or "@mui/material" in required:
        required.update({"@emotion/react", "@emotion/styled"})
    if framework == "next":
        required.add("next")
    for package in sorted((dependencies - {"tailwindcss"} if uses_tailwind else dependencies) | required):
        if package not in declared:
            counterpart = "react-dom" if package == "react" else "react" if package == "react-dom" else ""
            other_version = next(
                (values[counterpart] for values in sections.values() if counterpart in values), None
            )
            runtime[package] = (
                other_version
                if isinstance(other_version, str)
                and re.fullmatch(r"[\^~]?\d+(?:\.\d+){0,2}", other_version)
                else "latest"
            )
            declared.add(package)

    scripts = manifest.setdefault("scripts", {})
    if not isinstance(scripts, dict):
        raise ValueError("package.json scripts must be an object.")  # noqa: TRY004
    for name, value in (
        {"dev": "next dev", "build": "next build", "start": "next start"}
        if framework == "next"
        else {"dev": "vite", "build": "vite build", "preview": "vite preview"}
    ).items():
        scripts.setdefault(name, value)
    if framework == "react" and "vite" not in declared:
        dev.setdefault("vite", "latest")
    is_typescript = any(PurePosixPath(p).suffix in {".ts", ".tsx"} for p in files)
    if is_typescript:
        for package in ("typescript", "@types/react", "@types/react-dom", "@types/node"):
            if package not in declared:
                dev.setdefault(package, "latest")
    if uses_tailwind:
        tailwind_version = next(
            (values["tailwindcss"] for values in sections.values() if "tailwindcss" in values),
            None,
        )
        if isinstance(tailwind_version, str) and re.match(r"[\^~]?3(?:\.|$)", tailwind_version):
            legacy_tailwind = True
        if (
            legacy_tailwind
            and isinstance(tailwind_version, str)
            and re.match(r"(?:latest|[\^~]?4(?:\.|$))", tailwind_version)
        ):
            raise ValueError("Tailwind 3 directives conflict with the generated Tailwind 4 version.")
        tailwind_packages = (
            ("tailwindcss", "postcss", "autoprefixer")
            if legacy_tailwind else ("tailwindcss", "@tailwindcss/postcss", "postcss")
        )
        for package in tailwind_packages:
            if package not in declared:
                dev.setdefault(
                    package, "^3.4.0" if package == "tailwindcss" and legacy_tailwind else "latest"
                )
        if legacy_tailwind and not any(p.startswith("tailwind.config.") for p in files):
            files["tailwind.config.cjs"] = (
                'module.exports = { content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}", '
                '"./app/**/*.{js,jsx,ts,tsx}", "./pages/**/*.{js,jsx,ts,tsx}", '
                '"./components/**/*.{js,jsx,ts,tsx}"], theme: { extend: {} }, plugins: [] };\n'
            )
        if not any(p.startswith("postcss.config.") for p in files):
            plugins = (
                "tailwindcss: {}, autoprefixer: {}"
                if legacy_tailwind else '"@tailwindcss/postcss": {}'
            )
            files["postcss.config.cjs"] = f"module.exports = {{ plugins: {{ {plugins} }} }};\n"
    files["package.json"] = json.dumps(manifest, indent=2) + "\n"
    files.setdefault(".gitignore", "node_modules/\ndist/\n.next/\n.env*\n")

    tailwind_css = (
        "@tailwind base;\n@tailwind components;\n@tailwind utilities;\n"
        if legacy_tailwind else '@import "tailwindcss";\n'
    )
    has_alias = any(item.startswith("@/") for item in imports)
    if has_alias:
        _scaffold_alias(files, is_typescript)
    if framework == "next":
        _scaffold_next(files, uses_tailwind, tailwind_css)
    else:
        _scaffold_react(files, uses_tailwind, tailwind_css)
        _scaffold_vite_config(files, has_alias)


def _scaffold_alias(files: dict[str, str], is_typescript: bool) -> None:
    root = "./src" if any(p.startswith("src/") for p in files) else "."
    if not any(p in files for p in ("jsconfig.json", "tsconfig.json")):
        files["tsconfig.json" if is_typescript else "jsconfig.json"] = json.dumps(
            {"compilerOptions": {"baseUrl": ".", "paths": {"@/*": [f"{root}/*"]}}}, indent=2
        ) + "\n"


def _scaffold_vite_config(files: dict[str, str], has_alias: bool) -> None:
    if any(p.startswith("vite.config.") for p in files):
        return
    root = "./src" if any(p.startswith("src/") for p in files) else "."
    alias_import = 'import { fileURLToPath, URL } from "node:url";\n' if has_alias else ""
    alias = (
        f'  resolve: {{ alias: {{ "@": fileURLToPath(new URL("{root}", import.meta.url)) }} }},\n'
        if has_alias else ""
    )
    files["vite.config.mjs"] = (
        'import * as vite from "vite";\n'
        + alias_import
        + "export default vite.defineConfig({\n"
        + '  ...(vite.transformWithOxc ? { oxc: { jsx: { runtime: "automatic" } } } '
        + ': { esbuild: { jsx: "automatic" } }),\n'
        + alias
        + '  plugins: [{ name: "generated-jsx", enforce: "pre",\n'
        + "    async transform(code, id) {\n"
        + '      if (!id.includes("/node_modules/") && id.split("?")[0].endsWith(".js"))\n'
        + '        return vite.transformWithOxc\n'
        + '          ? vite.transformWithOxc(code, id, { lang: "jsx", jsx: { runtime: "automatic" } })\n'
        + '          : vite.transformWithEsbuild(code, id, { loader: "jsx", jsx: "automatic" });\n'
        + "    }\n  }],\n});\n"
    )


def _scaffold_next(files: dict[str, str], uses_tailwind: bool, tailwind_css: str) -> None:
    app_prefix = next(
        (prefix for prefix in ("app", "src/app") if any(p.startswith(prefix + "/") for p in files)),
        None,
    )
    has_pages = any(p.startswith(("pages/", "src/pages/")) for p in files)
    if not app_prefix and not has_pages:
        raise ValueError("Next.js projects need generated files in app/ or pages/.")
    if uses_tailwind and app_prefix:
        css_path = f"{app_prefix}/globals.css"
        files.setdefault(css_path, tailwind_css)
    if app_prefix and not any(
        f"{app_prefix}/layout{ext}" in files for ext in (".js", ".jsx", ".ts", ".tsx")
    ):
        css = f'{app_prefix}/globals.css' in files
        files[f"{app_prefix}/layout.jsx"] = (
            ('import "./globals.css";\n\n' if css else "")
            + "export default function RootLayout({ children }) {\n"
            + "  return <html lang=\"en\"><body>{children}</body></html>;\n}\n"
        )
    elif app_prefix and uses_tailwind:
        layout = next(
            f"{app_prefix}/layout{ext}"
            for ext in (".js", ".jsx", ".ts", ".tsx")
            if f"{app_prefix}/layout{ext}" in files
        )
        if not any(item.endswith(".css") for item in _imports(layout, files[layout])[0]):
            files[layout] += '\nimport "./globals.css";\n'
    if uses_tailwind and has_pages:
        pages = "src/pages" if any(p.startswith("src/pages/") for p in files) else "pages"
        css_path = "src/styles/globals.css" if pages.startswith("src/") else "styles/globals.css"
        files.setdefault(css_path, tailwind_css)
        app = next(
            (f"{pages}/_app{ext}" for ext in (".js", ".jsx", ".ts", ".tsx")
             if f"{pages}/_app{ext}" in files),
            None,
        )
        if app:
            if not any(item.endswith(".css") for item in _imports(app, files[app])[0]):
                files[app] += '\nimport "../styles/globals.css";\n'
        else:
            files[f"{pages}/_app.jsx"] = (
                'import "../styles/globals.css";\n\n'
                "export default function App({ Component, pageProps }) {\n"
                "  return <Component {...pageProps} />;\n}\n"
            )


def _scaffold_react(files: dict[str, str], uses_tailwind: bool, tailwind_css: str) -> None:
    entry = next(
        (p for p in ("src/main.jsx", "src/main.tsx", "src/main.js", "src/main.ts")
         if p in files),
        None,
    )
    if entry is None:
        app = next(
            (p for p in ("src/App.jsx", "src/App.tsx", "src/App.js", "src/App.ts",
                         "App.jsx", "App.tsx", "App.js", "App.ts") if p in files),
            None,
        )
        if app is None:
            raise ValueError("React projects need a generated App component or src/main entry.")
        entry = "src/main.jsx"
        app_import = "./" + app[4:] if app.startswith("src/") else "../" + app
        files[entry] = (
            'import React from "react";\nimport { createRoot } from "react-dom/client";\n'
            f'import App from "{app_import}";\n\n'
            'createRoot(document.getElementById("root")).render(<App />);\n'
        )
    if uses_tailwind:
        stylesheet = next(
            (path for path, content in files.items()
             if path.endswith(".css") and ("@tailwind" in content or "tailwindcss" in content)),
            None,
        )
        if stylesheet is None:
            stylesheet = "src/packaging-tailwind.css"
            files.setdefault(stylesheet, tailwind_css)
        referenced = any(
            item.startswith(".")
            and posixpath.normpath(posixpath.join(posixpath.dirname(path), item)) == stylesheet
            for path, content in files.items()
            for item in _imports(path, content)[0]
        )
        if not referenced:
            relative = posixpath.relpath(stylesheet, posixpath.dirname(entry))
            if not relative.startswith("."):
                relative = "./" + relative
            files[entry] += f'\nimport "{relative}";\n'
    files.setdefault(
        "index.html",
        '<!doctype html>\n<html lang="en"><head><meta charset="UTF-8" />'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0" />'
        '<title>Generated app</title></head><body><div id="root"></div>'
        f'<script type="module" src="/{entry}"></script></body></html>\n',
    )
