"""Reading source code in languages other than Python.

Python goes through the real `ast` module in analyzer.py. Everything else is
read here by a structural scanner: strings and comments are masked out, then
function declarations are matched on the remaining code and their bodies are
found by matching brackets (or `end` keywords in Ruby).

That is less exact than a real parser, but it is honest about what it does and
every part of it is tested. Nothing here imports or runs the code it reads.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Pattern

# --------------------------------------------------------------------------
# Language definitions
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Language:
    key: str
    name: str
    extensions: tuple[str, ...]
    line_comments: tuple[str, ...] = ("//",)
    block_comments: tuple[tuple[str, str], ...] = (("/*", "*/"),)
    quotes: tuple[str, ...] = ('"', "'", "`")
    block: str = "brace"                       # "brace" or "end"
    functions: tuple[Pattern[str], ...] = ()
    decorators: tuple[Pattern[str], ...] = ()
    loop: tuple[str, ...] = ("for", "while", "foreach")
    branch: tuple[str, ...] = ("if", "else if", "elif", "case", "when")
    catch: tuple[str, ...] = ("catch", "rescue", "except")
    throw: tuple[str, ...] = ("throw", "raise", "panic")
    mapping: tuple[str, ...] = ("map", "dict", "hashmap", "object")
    routes: tuple[Pattern[str], ...] = ()
    route_handler: Pattern[str] | None = None
    docs: str = ""


def _re(*patterns: str) -> tuple[Pattern[str], ...]:
    return tuple(re.compile(p) for p in patterns)


# Named group "name" is the function's name in every pattern.
JS_FUNCS = _re(
    r"(?:^|\s)(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(?P<name>[A-Za-z_$][\w$]*)\s*\(",
    r"(?:^|\s)(?:export\s+)?(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\b|\([^;{]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)",
    r"^\s*(?:public|private|protected|static|readonly|override|async|get|set|\*|\s)*\b(?P<name>[A-Za-z_$][\w$]*)\s*\([^;)]*\)\s*(?::\s*[^{;]+)?\{",
)

TS_FUNCS = JS_FUNCS + _re(
    r"(?:^|\s)(?:export\s+)?(?:abstract\s+)?(?:async\s+)?(?P<name>[A-Za-z_$][\w$]*)\s*<[^>]*>\s*\(",
)

JAVA_FUNCS = _re(
    r"^\s*(?:@\w+(?:\([^)]*\))?\s*)*(?:public|protected|private|static|final|abstract|synchronized|native|default|\s)+"
    r"(?:<[^>]+>\s*)?[\w$<>\[\],.?\s]+\s+(?P<name>[A-Za-z_$][\w$]*)\s*\([^;]*\)\s*(?:throws\s[\w.,\s]+)?\{?\s*$",
)

GO_FUNCS = _re(
    r"^\s*func\s+(?:\([^)]*\)\s*)?(?P<name>[A-Za-z_][\w]*)\s*(?:\[[^\]]*\]\s*)?\(",
)

RUST_FUNCS = _re(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+\"[^\"]*\"\s+)?fn\s+(?P<name>[A-Za-z_][\w]*)",
)

C_FUNCS = _re(
    r"^\s*(?:(?:static|inline|extern|const|unsigned|signed|virtual|explicit|friend)\s+)*"
    r"[A-Za-z_][\w:<>,*&\s]*?[\s*&]+(?P<name>[A-Za-z_~][\w]*)\s*\([^;]*\)\s*(?:const\s*)?(?:noexcept\s*)?\{?\s*$",
)

CSHARP_FUNCS = _re(
    r"^\s*(?:\[[^\]]+\]\s*)*(?:public|private|protected|internal|static|async|virtual|override|sealed|partial|extern|unsafe|\s)+"
    r"[\w<>\[\],.?\s]+\s+(?P<name>[A-Za-z_][\w]*)\s*\([^;]*\)\s*\{?\s*$",
)

RUBY_FUNCS = _re(r"^\s*def\s+(?:self\.)?(?P<name>[A-Za-z_][\w?!=]*)")

PHP_FUNCS = _re(
    r"^\s*(?:(?:public|private|protected|static|final|abstract)\s+)*function\s+&?\s*(?P<name>[A-Za-z_][\w]*)\s*\(",
)

KOTLIN_FUNCS = _re(
    r"^\s*(?:(?:public|private|protected|internal|open|override|suspend|inline|operator|tailrec|external|final|abstract)\s+)*"
    r"fun\s+(?:<[^>]+>\s*)?(?:[\w.<>]+\.)?(?P<name>[A-Za-z_][\w]*)\s*\(",
)

SWIFT_FUNCS = _re(
    r"^\s*(?:(?:public|private|internal|fileprivate|open|static|class|final|override|mutating|convenience|required)\s+)*"
    r"func\s+(?P<name>[A-Za-z_][\w]*)",
)

SCALA_FUNCS = _re(r"^\s*(?:(?:private|protected|final|override|implicit|lazy)\s+)*def\s+(?P<name>[A-Za-z_][\w]*)")

# app.post("/bookings", async (req, res) => { ... }) has no name of its own,
# so it is named after the route it serves. In an Express or Fastify app these
# are the functions worth being asked about.
JS_ROUTE_HANDLER = re.compile(
    r"\b(?:app|router|server|api|route|fastify)\s*\.\s*"
    r"(?P<method>get|post|put|patch|delete|all|head|options)\s*\(\s*"
    r"[\"'`](?P<path>[^\"'`]+)[\"'`]\s*,"
)

JS_ROUTES = _re(
    r"\b(?:app|router|server|api|route)\s*\.\s*(?:get|post|put|patch|delete|all|use|options|head)\s*\(",
    r"@(?:Get|Post|Put|Patch|Delete|All|Controller|RequestMapping)\s*\(",
)
JAVA_ROUTES = _re(
    r"@(?:GetMapping|PostMapping|PutMapping|PatchMapping|DeleteMapping|RequestMapping|Path|GET|POST|PUT|DELETE)\b",
)
GO_ROUTES = _re(
    r"\b(?:mux|router|r|e|app|engine)\s*\.\s*(?:GET|POST|PUT|PATCH|DELETE|HandleFunc|Handle)\s*\(",
    r"\bhttp\.HandleFunc\s*\(",
)
CSHARP_ROUTES = _re(r"\[(?:HttpGet|HttpPost|HttpPut|HttpPatch|HttpDelete|Route)\b")
RUBY_ROUTES = _re(r"^\s*(?:get|post|put|patch|delete)\s+['\"]/")
PHP_ROUTES = _re(r"\bRoute\s*::\s*(?:get|post|put|patch|delete|any)\s*\(")


LANGUAGES: tuple[Language, ...] = (
    Language(
        key="javascript", name="JavaScript", extensions=(".js", ".jsx", ".mjs", ".cjs"),
        functions=JS_FUNCS, routes=JS_ROUTES, route_handler=JS_ROUTE_HANDLER,
        decorators=_re(r"^\s*@[\w.]+"),
        docs="https://developer.mozilla.org/en-US/docs/Web/JavaScript",
    ),
    Language(
        key="typescript", name="TypeScript", extensions=(".ts", ".tsx", ".mts", ".cts"),
        functions=TS_FUNCS, routes=JS_ROUTES, route_handler=JS_ROUTE_HANDLER,
        decorators=_re(r"^\s*@[\w.]+"),
        docs="https://www.typescriptlang.org/docs/",
    ),
    Language(
        key="java", name="Java", extensions=(".java",),
        functions=JAVA_FUNCS, routes=JAVA_ROUTES,
        decorators=_re(r"^\s*@[\w.]+"),
        quotes=('"', "'"),
        docs="https://docs.oracle.com/en/java/javase/21/docs/api/index.html",
    ),
    Language(
        key="go", name="Go", extensions=(".go",),
        functions=GO_FUNCS, routes=GO_ROUTES, quotes=('"', "`", "'"),
        catch=("recover",), throw=("panic",),
        docs="https://go.dev/doc/effective_go",
    ),
    Language(
        key="rust", name="Rust", extensions=(".rs",),
        functions=RUST_FUNCS, quotes=('"',),
        decorators=_re(r"^\s*#\["),
        catch=("match",), throw=("panic!", "unwrap", "expect"),
        docs="https://doc.rust-lang.org/book/",
    ),
    Language(
        key="c", name="C", extensions=(".c", ".h"),
        functions=C_FUNCS, quotes=('"', "'"), line_comments=("//",),
        catch=(), throw=(),
        docs="https://en.cppreference.com/w/c",
    ),
    Language(
        key="cpp", name="C++", extensions=(".cpp", ".cc", ".cxx", ".hpp", ".hh"),
        functions=C_FUNCS, quotes=('"', "'"),
        docs="https://en.cppreference.com/w/cpp",
    ),
    Language(
        key="csharp", name="C#", extensions=(".cs",),
        functions=CSHARP_FUNCS, routes=CSHARP_ROUTES, quotes=('"', "'"),
        decorators=_re(r"^\s*\[[A-Za-z]"),
        docs="https://learn.microsoft.com/en-us/dotnet/csharp/",
    ),
    Language(
        key="ruby", name="Ruby", extensions=(".rb",),
        functions=RUBY_FUNCS, routes=RUBY_ROUTES, block="end",
        line_comments=("#",), block_comments=(), quotes=('"', "'"),
        catch=("rescue",), throw=("raise",),
        docs="https://www.ruby-lang.org/en/documentation/",
    ),
    Language(
        key="php", name="PHP", extensions=(".php",),
        functions=PHP_FUNCS, routes=PHP_ROUTES,
        line_comments=("//", "#"),
        catch=("catch",), throw=("throw",),
        docs="https://www.php.net/manual/en/",
    ),
    Language(
        key="kotlin", name="Kotlin", extensions=(".kt", ".kts"),
        functions=KOTLIN_FUNCS, routes=JAVA_ROUTES,
        decorators=_re(r"^\s*@[\w.]+"), quotes=('"',),
        docs="https://kotlinlang.org/docs/home.html",
    ),
    Language(
        key="swift", name="Swift", extensions=(".swift",),
        functions=SWIFT_FUNCS, quotes=('"',),
        decorators=_re(r"^\s*@[\w.]+"),
        catch=("catch",), throw=("throw",),
        docs="https://docs.swift.org/swift-book/",
    ),
    Language(
        key="scala", name="Scala", extensions=(".scala",),
        functions=SCALA_FUNCS, quotes=('"',),
        docs="https://docs.scala-lang.org/",
    ),
)

BY_EXTENSION: dict[str, Language] = {
    extension: language
    for language in LANGUAGES
    for extension in language.extensions
}

# Python is handled by analyzer.py with the real ast module.
PYTHON_EXTENSIONS = (".py", ".pyi")
SUPPORTED_EXTENSIONS: tuple[str, ...] = PYTHON_EXTENSIONS + tuple(BY_EXTENSION)


def language_for(path: str) -> Language | None:
    lowered = path.lower()
    for extension, language in BY_EXTENSION.items():
        if lowered.endswith(extension):
            return language
    return None


def is_supported_source(path: str) -> bool:
    lowered = path.lower()
    return any(lowered.endswith(extension) for extension in SUPPORTED_EXTENSIONS)


def is_python(path: str) -> bool:
    lowered = path.lower()
    return any(lowered.endswith(extension) for extension in PYTHON_EXTENSIONS)


# --------------------------------------------------------------------------
# Masking strings and comments
# --------------------------------------------------------------------------

def mask_source(text: str, language: Language) -> list[str]:
    """Return the file's lines with string and comment contents blanked out.

    Lengths and newlines are preserved exactly, so a position in the masked
    text is the same position in the real text. This is what stops a brace
    inside a string from being mistaken for a block.
    """
    lines = text.split("\n")
    masked: list[str] = []

    in_block: tuple[str, str] | None = None
    in_string: str | None = None

    for line in lines:
        out: list[str] = []
        index = 0
        length = len(line)
        while index < length:
            char = line[index]

            if in_block is not None:
                closer = in_block[1]
                if line.startswith(closer, index):
                    out.append(" " * len(closer))
                    index += len(closer)
                    in_block = None
                else:
                    out.append(" ")
                    index += 1
                continue

            if in_string is not None:
                if char == "\\" and index + 1 < length:
                    out.append("  ")
                    index += 2
                    continue
                if line.startswith(in_string, index):
                    out.append(" " * len(in_string))
                    index += len(in_string)
                    in_string = None
                else:
                    out.append(" ")
                    index += 1
                continue

            started = False
            for opener in language.line_comments:
                if line.startswith(opener, index):
                    out.append(" " * (length - index))
                    index = length
                    started = True
                    break
            if started:
                continue

            for pair in language.block_comments:
                if line.startswith(pair[0], index):
                    out.append(" " * len(pair[0]))
                    index += len(pair[0])
                    in_block = pair
                    started = True
                    break
            if started:
                continue

            for quote in language.quotes:
                if line.startswith(quote, index):
                    out.append(" " * len(quote))
                    index += len(quote)
                    in_string = quote
                    started = True
                    break
            if started:
                continue

            out.append(char)
            index += 1

        masked.append("".join(out))
        # A quote left open at the end of a line is almost always a template
        # literal or a Python-style multi-line string; keep it open.
        if in_string is not None and in_string not in ("`",):
            in_string = None

    return masked


# --------------------------------------------------------------------------
# Finding the end of a function
# --------------------------------------------------------------------------

RUBY_OPENERS = re.compile(
    r"(?:^|\s|;)(?:def|do|if|unless|while|until|case|begin|class|module|for)\b"
)
RUBY_END = re.compile(r"(?:^|\s|;)end\b")
RUBY_MODIFIER = re.compile(r"\S\s+(?:if|unless|while|until)\b")


def _brace_end(masked: list[str], start_index: int) -> int | None:
    """Index of the line holding the `}` that closes this function.

    Returns None when there is no body at all: a prototype, an interface
    method or an abstract declaration, which end in `;` before any `{`.
    """
    depth = 0
    opened = False
    for index in range(start_index, len(masked)):
        for char in masked[index]:
            if char == "{":
                depth += 1
                opened = True
            elif char == "}":
                depth -= 1
                if opened and depth <= 0:
                    return index
            elif char == ";" and not opened:
                return None
    return None


def _ruby_end(masked: list[str], start_index: int) -> int | None:
    depth = 0
    for index in range(start_index, len(masked)):
        line = masked[index]
        openers = len(RUBY_OPENERS.findall(line))
        # `return x if y` opens nothing.
        openers -= len(RUBY_MODIFIER.findall(line))
        depth += max(openers, 0)
        depth -= len(RUBY_END.findall(line))
        if index > start_index and depth <= 0:
            return index
        if index == start_index and depth <= 0:
            return index
    return None


@dataclass
class RawFunction:
    name: str
    line_start: int        # 1-based, including decorators
    line_end: int          # 1-based
    language: Language
    decl_line: int = 0     # 1-based line holding the signature itself
    traits: list[str] = field(default_factory=list)
    complexity: int = 1


def _decorator_start(masked: list[str], index: int, language: Language) -> int:
    """Walk upwards over decorator or annotation lines."""
    if not language.decorators:
        return index
    first = index
    cursor = index - 1
    while cursor >= 0:
        line = masked[cursor].strip()
        if not line:
            cursor -= 1
            continue
        if any(pattern.match(masked[cursor]) for pattern in language.decorators):
            first = cursor
            cursor -= 1
            continue
        break
    return first


def find_functions(text: str, language: Language) -> list[RawFunction]:
    """Every function or method the scanner can find, with its real lines."""
    masked = mask_source(text, language)
    raw_lines = text.split("\n")
    found: list[RawFunction] = []
    claimed: set[int] = set()

    for index, line in enumerate(masked):
        if not line.strip():
            continue

        if language.route_handler is not None:
            route = language.route_handler.search(raw_lines[index])
            if route is not None and index not in claimed:
                end = _brace_end(masked, index)
                if end is not None and end >= index:
                    found.append(RawFunction(
                        name=f"{route.group('method').upper()} {route.group('path')}",
                        line_start=index + 1,
                        line_end=end + 1,
                        language=language,
                        decl_line=index + 1,
                    ))
                    claimed.add(index)
                    continue

        for pattern in language.functions:
            match = pattern.search(line)
            if match is None:
                continue
            name = match.groupdict().get("name")
            if not name or name in RESERVED.get(language.key, frozenset()):
                continue
            if index in claimed:
                continue

            if language.block == "end":
                end = _ruby_end(masked, index)
            else:
                end = _brace_end(masked, index)
            if end is None or end < index:
                continue

            start = _decorator_start(masked, index, language)
            found.append(RawFunction(
                name=name,
                line_start=start + 1,
                line_end=end + 1,
                language=language,
                decl_line=index + 1,
            ))
            # Lines inside this function cannot start another top-level match
            # of the same kind; nested functions are still found because we
            # only claim the declaration line itself.
            claimed.add(index)
            break

    return found


# Words that look like a call but open a block instead.
RESERVED: dict[str, frozenset[str]] = {
    "javascript": frozenset({
        "if", "for", "while", "switch", "catch", "return", "function", "do",
        "else", "typeof", "await", "new", "constructor", "super", "import",
    }),
    "typescript": frozenset({
        "if", "for", "while", "switch", "catch", "return", "function", "do",
        "else", "typeof", "await", "new", "constructor", "super", "import",
    }),
    "java": frozenset({"if", "for", "while", "switch", "catch", "return", "new", "synchronized"}),
    "csharp": frozenset({"if", "for", "while", "switch", "catch", "return", "new", "using", "lock", "foreach"}),
    "c": frozenset({"if", "for", "while", "switch", "return", "sizeof", "else"}),
    "cpp": frozenset({"if", "for", "while", "switch", "return", "sizeof", "else", "catch"}),
    "go": frozenset({"if", "for", "switch", "return", "func"}),
    "rust": frozenset({"if", "for", "while", "match", "return", "loop"}),
    "php": frozenset({"if", "for", "while", "switch", "catch", "return", "foreach"}),
    "kotlin": frozenset({"if", "for", "while", "when", "return"}),
    "swift": frozenset({"if", "for", "while", "switch", "guard", "return"}),
    "ruby": frozenset({"if", "unless", "while", "case"}),
    "scala": frozenset({"if", "for", "while", "match", "return"}),
}


# --------------------------------------------------------------------------
# Traits and complexity, measured on the masked body
# --------------------------------------------------------------------------

SQL_RE = re.compile(
    r"\b(select\s+.+\s+from|insert\s+into|update\s+\w+\s+set|delete\s+from|"
    r"create\s+table|alter\s+table|drop\s+table|left\s+join|inner\s+join)\b",
    re.IGNORECASE | re.DOTALL,
)
SQL_CALL_RE = re.compile(
    r"\b(?:execute|exec|query|rawQuery|prepareStatement|createQuery|"
    r"executeQuery|executeUpdate|find|aggregate)\s*\(", re.IGNORECASE
)
ASYNC_RE = re.compile(r"\b(?:async|await|suspend|goroutine|go\s+func|Promise|Future|Task<)\b")
# Two shapes: a named map type, or an object/dict literal. They are separate
# because \b cannot precede a brace.
MAP_RE = re.compile(
    r"\b(?:HashMap|TreeMap|LinkedHashMap|Dictionary|ConcurrentHashMap|"
    r"dict\(|new Map\(|std::map|unordered_map)"
    r"|map\[[^\]]*\]"
    r"|\{\s*[\"'\w]+\s*:"
)


def _word_count(body: str, words: Iterable[str]) -> int:
    total = 0
    for word in words:
        if not word:
            continue
        total += len(re.findall(rf"(?<![\w.]){re.escape(word)}(?![\w])", body))
    return total


def measure(function: RawFunction, masked: list[str], raw_lines: list[str]) -> None:
    """Fill in complexity and traits from the function's own lines."""
    language = function.language
    body_masked = "\n".join(masked[function.line_start - 1: function.line_end])
    body_raw = "\n".join(raw_lines[function.line_start - 1: function.line_end])

    complexity = 1
    complexity += _word_count(body_masked, language.branch)
    complexity += _word_count(body_masked, language.loop)
    complexity += _word_count(body_masked, language.catch)
    complexity += body_masked.count("&&") + body_masked.count("||")
    complexity += body_masked.count("?.") * 0        # not a branch
    complexity += len(re.findall(r"\?[^?:]{1,80}:", body_masked))
    function.complexity = complexity

    traits: list[str] = []
    if any(pattern.search(body_raw) for pattern in language.routes):
        traits.append("route")
    if ASYNC_RE.search(body_masked):
        traits.append("async")
    if _word_count(body_masked, language.loop):
        traits.append("loop")
    if language.catch and _word_count(body_masked, language.catch):
        traits.append("except")
    if language.throw and _word_count(body_masked, language.throw):
        traits.append("raise")
    if MAP_RE.search(body_raw):
        traits.append("dict")
    if SQL_RE.search(body_raw) or SQL_CALL_RE.search(body_masked):
        traits.append("sql")
    # A call to its own name inside its own body. The signature line is
    # excluded, or every function would look recursive.
    if " " not in function.name:
        own = re.escape(function.name)
        body_only = [
            masked[index]
            for index in range(function.line_start - 1, function.line_end)
            if index + 1 != function.decl_line
        ]
        body_text = "\n".join(body_only)
        direct = len(re.findall(rf"(?<![\w.]){own}\s*\(", body_text))
        on_self = len(re.findall(rf"\b(?:this|self)\.{own}\s*\(", body_text))
        if direct + on_self >= 1:
            traits.append("recursion")

    order = ["route", "async", "loop", "except", "raise", "dict", "sql", "recursion"]
    function.traits = [trait for trait in order if trait in traits]
