"""Choosing which functions are worth an interview question.

Only Python's own `ast` module is used here. No AI, no heuristics about English,
and no execution or import of the repository's code: it is parsed as text.
"""

from __future__ import annotations

import ast
import builtins
import posixpath
import re
from dataclasses import dataclass, field, asdict
from typing import Iterable

from .languages import (
    Language, find_functions, is_python, is_supported_source, language_for,
    mask_source, measure,
)

MAX_FUNCTION_LINES = 120
MIN_FUNCTION_LINES = 4
QUESTION_COUNT = 10
MIN_FUNCTIONS_FOR_INTERVIEW = 3

SKIP_DIR_NAMES = {
    "test", "tests", "testing", "__tests__",
    "migrations", "migration", "alembic",
    "venv", ".venv", "env", ".env", "virtualenv", "site-packages", ".tox", ".nox",
    "docs", "doc", "documentation",
    "example", "examples", "sample", "samples", "demo", "demos",
    "build", "dist", ".git", "node_modules", "__pycache__", ".mypy_cache",
    ".pytest_cache", "vendor", "third_party", "fixtures",
}

SKIP_FILE_NAMES = {
    "setup.py", "conftest.py", "manage.py", "__init__.py",
}

# Names so common that counting them as callers tells us nothing.
COMMON_METHOD_NAMES = {
    "get", "set", "append", "extend", "items", "keys", "values", "add", "pop",
    "update", "remove", "insert", "clear", "copy", "join", "split", "strip",
    "lstrip", "rstrip", "replace", "format", "encode", "decode", "read", "write",
    "close", "open", "send", "recv", "start", "stop", "run", "main", "setup",
    "teardown", "save", "load", "dump", "dumps", "loads", "count", "index",
    "sort", "reverse", "lower", "upper", "title", "startswith", "endswith",
    "json", "text", "name", "value", "now", "today", "utcnow", "append_left",
    "popleft", "setdefault", "group", "match", "search", "sub", "findall",
    "to_dict", "from_dict", "str", "repr", "init", "call", "enter", "exit",
}

IGNORED_CALL_NAMES = set(dir(builtins)) | COMMON_METHOD_NAMES

ROUTE_DECORATOR_NAMES = {
    "get", "post", "put", "patch", "delete", "head", "options", "route",
    "api_route", "websocket", "endpoint", "app", "api", "view", "task",
    "middleware", "exception_handler", "websocket_route",
}
ROUTE_DECORATOR_ATTRS = {
    "get", "post", "put", "patch", "delete", "head", "options", "route",
    "api_route", "websocket", "middleware", "exception_handler",
}

SQL_RE = re.compile(
    r"\b(select\s+.+\s+from|insert\s+into|update\s+\w+\s+set|delete\s+from|"
    r"create\s+table|alter\s+table|drop\s+table|left\s+join|inner\s+join|"
    r"group\s+by|order\s+by)\b",
    re.IGNORECASE | re.DOTALL,
)
SQL_CALL_NAMES = {"execute", "executemany", "executescript", "raw", "fetchall",
                  "fetchone", "fetchmany", "cursor"}

TRAIT_ORDER = ["route", "async", "loop", "except", "raise", "dict", "sql", "recursion"]


@dataclass
class FunctionInfo:
    id: str
    path: str
    name: str
    line_start: int
    line_end: int
    source: str
    complexity: int
    callers: int
    language: str = "Python"
    traits: list[str] = field(default_factory=list)
    is_route: bool = False
    shortened: bool = False
    score: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    def public_dict(self) -> dict:
        """What the browser is allowed to see. Identical here: nothing secret."""
        return self.to_dict()


# --------------------------------------------------------------------------
# File selection
# --------------------------------------------------------------------------

def should_skip_path(path: str) -> bool:
    normalised = path.replace("\\", "/")
    parts = normalised.split("/")
    filename = parts[-1]
    if any(part.lower() in SKIP_DIR_NAMES for part in parts[:-1]):
        return True
    for part in parts[:-1]:
        if part.lower() in SKIP_DIR_NAMES:
            return True
    lowered = filename.lower()
    if lowered in SKIP_FILE_NAMES:
        return True
    for suffix in (
        "_test.py", ".test.js", ".test.ts", ".test.jsx", ".test.tsx",
        ".spec.js", ".spec.ts", ".spec.jsx", ".spec.tsx",
        "_test.go", "_spec.rb", "test.java", "tests.java",
    ):
        if lowered.endswith(suffix):
            return True
    if lowered.startswith("test_") or lowered.startswith("test."):
        return True
    if lowered in {"setup.py", "conftest.py", "manage.py", "__init__.py"}:
        return True
    return False


# --------------------------------------------------------------------------
# Measuring one function
# --------------------------------------------------------------------------

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef


def _first_line(node: FunctionNode) -> int:
    """The first line of the function including its decorators, 1-based."""
    lines = [node.lineno]
    for decorator in node.decorator_list:
        # The '@' sits on the line the decorator expression starts on.
        lines.append(decorator.lineno)
    return min(lines)


def _last_line(node: FunctionNode) -> int:
    end = node.end_lineno or node.lineno
    for child in ast.walk(node):
        child_end = getattr(child, "end_lineno", None)
        if child_end:
            end = max(end, child_end)
    return end


def cyclomatic_complexity(node: FunctionNode) -> int:
    """One, plus one for every branch the code can take."""
    score = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While,
                              ast.ExceptHandler, ast.With, ast.AsyncWith,
                              ast.Assert, ast.IfExp)):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
        elif isinstance(child, ast.Match):
            score += len(child.cases)
        elif isinstance(child, (ast.comprehension,)):
            score += 1 + len(child.ifs)
    return score


def _is_route_decorated(node: FunctionNode) -> bool:
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Attribute) and target.attr.lower() in ROUTE_DECORATOR_ATTRS:
            return True
        if isinstance(target, ast.Name) and target.id.lower() in {"route", "get", "post"}:
            return True
    return False


def _call_name(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _is_self_call(call: ast.Call, name: str) -> bool:
    """`self.name()` counts as recursion; `super().name()` and other objects don't."""
    func = call.func
    if not isinstance(func, ast.Attribute) or func.attr != name:
        return False
    return isinstance(func.value, ast.Name) and func.value.id in {"self", "cls"}


def _detect_traits(node: FunctionNode, bare_name: str, is_method: bool,
                   limit_line: int) -> list[str]:
    """Traits found at or before `limit_line`, so a shortened function only
    reports what the student can actually see."""
    traits: set[str] = set()
    if _is_route_decorated(node):
        traits.add("route")
    if isinstance(node, ast.AsyncFunctionDef):
        traits.add("async")

    for child in ast.walk(node):
        if child is node:
            continue
        line = getattr(child, "lineno", None)
        if line is not None and line > limit_line:
            continue
        if isinstance(child, (ast.For, ast.AsyncFor, ast.While)):
            traits.add("loop")
        elif isinstance(child, ast.ExceptHandler):
            traits.add("except")
        elif isinstance(child, ast.Raise):
            traits.add("raise")
        elif isinstance(child, (ast.Dict, ast.DictComp)):
            traits.add("dict")
        elif isinstance(child, ast.Constant) and isinstance(child.value, str):
            if SQL_RE.search(child.value):
                traits.add("sql")
        elif isinstance(child, ast.JoinedStr):
            flat = "".join(
                part.value for part in child.values
                if isinstance(part, ast.Constant) and isinstance(part.value, str)
            )
            if SQL_RE.search(flat):
                traits.add("sql")
        elif isinstance(child, ast.Call):
            name = _call_name(child)
            if name and name.lower() in SQL_CALL_NAMES:
                traits.add("sql")
            if name == bare_name and not is_method and isinstance(child.func, ast.Name):
                traits.add("recursion")
            if is_method and _is_self_call(child, bare_name):
                traits.add("recursion")

    return [trait for trait in TRAIT_ORDER if trait in traits]


def _function_nodes(tree: ast.AST) -> Iterable[tuple[FunctionNode, str | None]]:
    """Every function and method, with the name of the class it sits in."""
    stack: list[tuple[ast.AST, str | None]] = [(tree, None)]
    while stack:
        node, class_name = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                stack.append((child, child.name))
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield child, class_name
                # Nested functions belong to the same class scope.
                stack.append((child, class_name))
            else:
                stack.append((child, class_name))


# --------------------------------------------------------------------------
# Whole-repo analysis
# --------------------------------------------------------------------------

def _count_call_names(trees: dict[str, ast.AST]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for tree in trees.values():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = _call_name(node)
                if name and name not in IGNORED_CALL_NAMES:
                    counts[name] = counts.get(name, 0) + 1
    return counts


def score_function(info: FunctionInfo) -> int:
    return (
        2 * min(info.complexity, 15)
        + 3 * min(info.callers, 8)
        + 2 * len(info.traits)
        + (6 if info.is_route else 0)
    )


def _python_functions(path: str, tree: ast.AST, lines: list[str],
                      call_counts: dict[str, int]) -> list[FunctionInfo]:
    out: list[FunctionInfo] = []
    for node, class_name in _function_nodes(tree):
        bare_name = node.name
        if bare_name.startswith("__") and bare_name.endswith("__"):
            continue
        full_name = f"{class_name}.{bare_name}" if class_name else bare_name
        start = _first_line(node)
        end = _last_line(node)
        if end - start + 1 < MIN_FUNCTION_LINES:
            continue

        shortened = end - start + 1 > MAX_FUNCTION_LINES
        kept_end = start + MAX_FUNCTION_LINES - 1 if shortened else end

        self_calls = sum(
            1 for child in ast.walk(node)
            if isinstance(child, ast.Call) and _call_name(child) == bare_name
        )
        raw_callers = (call_counts.get(bare_name, 0)
                       if bare_name not in IGNORED_CALL_NAMES else 0)

        info = FunctionInfo(
            id=f"{path}:{start}",
            path=path,
            name=full_name,
            line_start=start,
            line_end=kept_end,
            source="\n".join(lines[start - 1: kept_end]),
            complexity=cyclomatic_complexity(node),
            callers=max(raw_callers - self_calls, 0),
            traits=_detect_traits(node, bare_name, class_name is not None, kept_end),
            is_route=_is_route_decorated(node),
            shortened=shortened,
            language="Python",
        )
        out.append(info)
    return out


def _scanned_functions(path: str, text: str, language: Language,
                       call_counts: dict[str, int]) -> list[FunctionInfo]:
    """Languages other than Python, read by the structural scanner."""
    lines = text.split("\n")
    masked = mask_source(text, language)
    out: list[FunctionInfo] = []

    for raw in find_functions(text, language):
        total_lines = raw.line_end - raw.line_start + 1
        if total_lines < MIN_FUNCTION_LINES:
            continue
        shortened = total_lines > MAX_FUNCTION_LINES
        kept_end = (raw.line_start + MAX_FUNCTION_LINES - 1
                    if shortened else raw.line_end)
        # Traits and complexity come from the part the student can see.
        visible = RawShown(raw, kept_end)
        measure(visible, masked, lines)

        # Every mention of the name inside the function itself: its own
        # signature, and any recursive call. Neither is a caller.
        own_calls = len(re.findall(
            rf"(?<![\w.]){re.escape(raw.name)}\s*\(",
            "\n".join(masked[raw.line_start - 1: kept_end]),
        ))
        raw_callers = (call_counts.get(raw.name, 0)
                       if raw.name not in IGNORED_CALL_NAMES else 0)

        out.append(FunctionInfo(
            id=f"{path}:{raw.line_start}",
            path=path,
            name=raw.name,
            line_start=raw.line_start,
            line_end=kept_end,
            source="\n".join(lines[raw.line_start - 1: kept_end]),
            complexity=visible.complexity,
            callers=max(raw_callers - own_calls, 0),
            traits=visible.traits,
            is_route="route" in visible.traits,
            shortened=shortened,
            language=language.name,
        ))
    return out


def RawShown(raw, kept_end):
    """The same function, cut to the lines actually shown."""
    from .languages import RawFunction
    return RawFunction(
        name=raw.name,
        line_start=raw.line_start,
        line_end=kept_end,
        language=raw.language,
        decl_line=raw.decl_line,
    )


CALL_RE = re.compile(r"(?<![\w.$])([A-Za-z_$][\w$]*)\s*\(")


def _scanned_call_counts(path_texts: dict[str, tuple[str, Language]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for text, language in path_texts.values():
        for line in mask_source(text, language):
            for name in CALL_RE.findall(line):
                if name not in IGNORED_CALL_NAMES:
                    counts[name] = counts.get(name, 0) + 1
    return counts


def analyze_files(files: Iterable) -> list[FunctionInfo]:
    """`files` is any iterable of objects with `.path` and `.text`.

    Python goes through the real ast module. Every other supported language
    goes through the structural scanner in languages.py.
    """
    trees: dict[str, ast.AST] = {}
    python_sources: dict[str, list[str]] = {}
    scanned: dict[str, tuple[str, Language]] = {}

    for file in files:
        path = file.path.replace("\\", "/")
        if not is_supported_source(path) or should_skip_path(path):
            continue
        if is_python(path):
            try:
                tree = ast.parse(file.text)
            except (SyntaxError, ValueError, RecursionError):
                continue          # one bad file never fails the repository
            trees[path] = tree
            python_sources[path] = file.text.split("\n")
        else:
            language = language_for(path)
            if language is not None:
                scanned[path] = (file.text, language)

    functions: list[FunctionInfo] = []

    if trees:
        call_counts = _count_call_names(trees)
        for path, tree in trees.items():
            functions.extend(
                _python_functions(path, tree, python_sources[path], call_counts)
            )

    if scanned:
        call_counts = _scanned_call_counts(scanned)
        for path, (text, language) in scanned.items():
            try:
                functions.extend(
                    _scanned_functions(path, text, language, call_counts)
                )
            except (re.error, RecursionError, ValueError):
                continue          # a pathological file is skipped, not fatal

    for info in functions:
        info.score = score_function(info)

    functions.sort(key=lambda f: (-f.score, f.path, f.line_start))
    return functions


def pick_functions(functions: list[FunctionInfo],
                   count: int = QUESTION_COUNT) -> list[FunctionInfo]:
    """Spread the questions across files: at most 2 per file, then 4, then any."""
    chosen: list[FunctionInfo] = []
    chosen_ids: set[str] = set()
    for cap in (2, 4, None):
        per_file: dict[str, int] = {}
        for info in chosen:
            per_file[info.path] = per_file.get(info.path, 0) + 1
        for info in functions:
            if len(chosen) >= count:
                break
            if info.id in chosen_ids:
                continue
            if cap is not None and per_file.get(info.path, 0) >= cap:
                continue
            chosen.append(info)
            chosen_ids.add(info.id)
            per_file[info.path] = per_file.get(info.path, 0) + 1
        if len(chosen) >= count:
            break
    return chosen[:count]


def repo_stats(functions: list[FunctionInfo], file_count: int) -> dict:
    languages: dict[str, int] = {}
    for info in functions:
        languages[info.language] = languages.get(info.language, 0) + 1
    return {
        "source_files": file_count,
        "languages": sorted(languages, key=lambda key: -languages[key]),
        "functions_found": len(functions),
        "routes_found": sum(1 for f in functions if f.is_route),
        "max_complexity": max((f.complexity for f in functions), default=0),
    }
