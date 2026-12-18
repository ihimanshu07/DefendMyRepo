"""What to revise before the interview.

Topics are chosen from what the repository actually imports and what the
analyzer actually found in it, so they are about this project rather than a
generic interview list.

Every documentation link here is a real, stable, official page. The video links
are YouTube *searches*, never a specific video: a search cannot rot, and we do
not claim a video exists that we have not watched.
"""

from __future__ import annotations

import ast
import re
from dataclasses import asdict, dataclass
from typing import Iterable
from urllib.parse import quote_plus

from .analyzer import FunctionInfo, should_skip_path
from .languages import is_python, language_for


def _watch(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


@dataclass(frozen=True)
class Topic:
    name: str
    why: str          # what an interviewer is likely to push on
    docs_url: str
    docs_label: str
    watch_url: str
    watch_label: str

    def to_dict(self) -> dict:
        return asdict(self)


def _topic(name: str, why: str, docs_label: str, docs_url: str,
           watch: str) -> Topic:
    return Topic(
        name=name,
        why=why,
        docs_url=docs_url,
        docs_label=docs_label,
        watch_url=_watch(watch),
        watch_label=f"Search YouTube for “{watch}”",
    )


# -- topics tied to a library the repository imports -------------------------

LIBRARY_TOPICS: dict[str, Topic] = {
    "fastapi": _topic(
        "FastAPI: dependencies, validation and async endpoints",
        "Expect: why your endpoint is async, how Pydantic validates the request "
        "body, what Depends() actually does, and how you return the right status code.",
        "FastAPI documentation", "https://fastapi.tiangolo.com/tutorial/",
        "FastAPI dependency injection tutorial",
    ),
    "flask": _topic(
        "Flask: request context, blueprints and routing",
        "Expect: what the application and request contexts are, why blueprints "
        "exist, and what happens between a request arriving and your view running.",
        "Flask documentation", "https://flask.palletsprojects.com/en/stable/quickstart/",
        "Flask application context and blueprints explained",
    ),
    "django": _topic(
        "Django: the ORM, middleware and the request cycle",
        "Expect: how a request travels through middleware to your view, what a "
        "QuerySet evaluates lazily, and how migrations are generated.",
        "Django documentation", "https://docs.djangoproject.com/en/stable/",
        "Django request response cycle explained",
    ),
    "rest_framework": _topic(
        "Django REST Framework: serializers and viewsets",
        "Expect: the difference between a Serializer and a ModelSerializer, and "
        "where validation belongs.",
        "DRF documentation", "https://www.django-rest-framework.org/",
        "Django REST Framework serializers tutorial",
    ),
    "sqlalchemy": _topic(
        "SQLAlchemy: sessions, lazy loading and the N+1 problem",
        "Expect: when the session flushes, what lazy loading costs you in a loop, "
        "and how you would spot an N+1 query in your own code.",
        "SQLAlchemy ORM guide", "https://docs.sqlalchemy.org/en/20/orm/quickstart.html",
        "SQLAlchemy N+1 query problem explained",
    ),
    "pydantic": _topic(
        "Pydantic: models, validators and type coercion",
        "Expect: what Pydantic does with a wrong type, where you would put a "
        "custom validator, and the cost of validating on every request.",
        "Pydantic documentation", "https://docs.pydantic.dev/latest/concepts/models/",
        "Pydantic v2 validators tutorial",
    ),
    "pandas": _topic(
        "pandas: indexing, copies and vectorised operations",
        "Expect: the difference between .loc and .iloc, what SettingWithCopyWarning "
        "means, and why a loop over rows is slower than a vectorised call.",
        "pandas user guide", "https://pandas.pydata.org/docs/user_guide/indexing.html",
        "pandas SettingWithCopyWarning explained",
    ),
    "numpy": _topic(
        "NumPy: broadcasting, views and dtypes",
        "Expect: when an operation returns a view rather than a copy, and how "
        "broadcasting decides the result shape.",
        "NumPy basics", "https://numpy.org/doc/stable/user/basics.broadcasting.html",
        "NumPy broadcasting explained",
    ),
    "sklearn": _topic(
        "scikit-learn: train/test splits, leakage and pipelines",
        "Expect: how you avoided data leakage, why fit goes on training data only, "
        "and what your chosen metric actually measures.",
        "scikit-learn user guide", "https://scikit-learn.org/stable/user_guide.html",
        "data leakage machine learning explained",
    ),
    "torch": _topic(
        "PyTorch: autograd, the training loop and devices",
        "Expect: what loss.backward() does, why you call optimizer.zero_grad(), "
        "and what moves to the GPU.",
        "PyTorch tutorials", "https://pytorch.org/tutorials/beginner/basics/intro.html",
        "PyTorch training loop explained autograd",
    ),
    "celery": _topic(
        "Celery: background tasks, retries and idempotency",
        "Expect: what happens when a task fails halfway, and why a task should be "
        "safe to run twice.",
        "Celery documentation", "https://docs.celeryq.dev/en/stable/getting-started/introduction.html",
        "Celery task retries idempotency",
    ),
    "redis": _topic(
        "Redis: what you cache, and when it goes stale",
        "Expect: what you put in Redis and why, how long it lives, and what your "
        "code does on a cache miss.",
        "Redis documentation", "https://redis.io/docs/latest/develop/",
        "Redis caching strategies explained",
    ),
    "requests": _topic(
        "HTTP clients: timeouts, retries and failure",
        "Expect: what your code does when the other service is slow or down, and "
        "why every request needs a timeout.",
        "Requests documentation", "https://requests.readthedocs.io/en/latest/user/advanced/",
        "python requests timeouts and retries",
    ),
    "httpx": _topic(
        "httpx: async requests, timeouts and connection pools",
        "Expect: why you reuse a client rather than creating one per call, and "
        "what your timeout actually covers.",
        "httpx documentation", "https://www.python-httpx.org/async/",
        "httpx async client tutorial python",
    ),
    "pytest": _topic(
        "pytest: fixtures, mocking and what is worth testing",
        "Expect: what a fixture's scope changes, what you chose to mock and why, "
        "and which of your tests would catch a real bug.",
        "pytest documentation", "https://docs.pytest.org/en/stable/how-to/fixtures.html",
        "pytest fixtures and mocking tutorial",
    ),
    "streamlit": _topic(
        "Streamlit: the rerun model and caching",
        "Expect: why the whole script reruns on every interaction, and what "
        "st.cache_data saves you.",
        "Streamlit documentation", "https://docs.streamlit.io/develop/concepts/architecture",
        "Streamlit rerun and caching explained",
    ),
    "boto3": _topic(
        "AWS with boto3: credentials, retries and permissions",
        "Expect: where your credentials come from at runtime, and what the least "
        "privilege for this code would be.",
        "boto3 documentation", "https://boto3.amazonaws.com/v1/documentation/api/latest/guide/credentials.html",
        "boto3 credentials and IAM least privilege",
    ),
}


LIBRARY_TOPICS.update({
    "react": _topic(
        "React: state, effects and re-rendering",
        "Expect: why a component re-rendered, what belongs in useEffect, and "
        "what your dependency array actually controls.",
        "React documentation", "https://react.dev/learn",
        "react useEffect dependency array explained",
    ),
    "next": _topic(
        "Next.js: server and client components",
        "Expect: which of your components run on the server, and why that one "
        "needed 'use client'.",
        "Next.js documentation", "https://nextjs.org/docs",
        "nextjs server components vs client components",
    ),
    "express": _topic(
        "Express: middleware order and error handling",
        "Expect: what next() does, why middleware order matters, and where an "
        "unhandled error in an async handler ends up.",
        "Express guide", "https://expressjs.com/en/guide/using-middleware.html",
        "express middleware and error handling explained",
    ),
    "mongoose": _topic(
        "MongoDB and Mongoose: schemas, indexes and queries",
        "Expect: why you modelled the documents that way, and which query "
        "would be slow without an index.",
        "Mongoose documentation", "https://mongoosejs.com/docs/guide.html",
        "mongodb schema design and indexing explained",
    ),
    "prisma": _topic(
        "Prisma: migrations, relations and the N+1 problem",
        "Expect: how your relations are modelled, and when Prisma issues one "
        "query instead of many.",
        "Prisma documentation", "https://www.prisma.io/docs/orm",
        "prisma relations and n+1 queries",
    ),
    "spring": _topic(
        "Spring: beans, dependency injection and the request cycle",
        "Expect: what @Autowired does at startup, and the scope of your beans.",
        "Spring Framework documentation",
        "https://docs.spring.io/spring-framework/reference/core/beans.html",
        "spring dependency injection bean scopes explained",
    ),
    "gin": _topic(
        "Go web handlers: context, middleware and goroutines",
        "Expect: what the request context cancels, and whether any goroutine "
        "you start outlives the request.",
        "Go: net/http", "https://pkg.go.dev/net/http",
        "golang context cancellation explained",
    ),
})


LANGUAGE_TOPICS: dict[str, Topic] = {
    "Python": _topic(
        "Python: mutability, scope and the standard library",
        "Expect: what a mutable default argument does, and the difference "
        "between a list and a generator in your code.",
        "Python tutorial", "https://docs.python.org/3/tutorial/",
        "python mutable default arguments explained",
    ),
    "JavaScript": _topic(
        "JavaScript: the event loop, promises and closures",
        "Expect: what the event loop does with your await, and what a closure "
        "captures inside a loop.",
        "MDN: the event loop",
        "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Execution_model",
        "javascript event loop explained",
    ),
    "TypeScript": _topic(
        "TypeScript: types at compile time, nothing at runtime",
        "Expect: what your types do and do not guarantee once the code runs, "
        "and what any costs you.",
        "TypeScript handbook",
        "https://www.typescriptlang.org/docs/handbook/2/everyday-types.html",
        "typescript type narrowing explained",
    ),
    "Java": _topic(
        "Java: collections, equals/hashCode and the JVM",
        "Expect: why HashMap needs both equals and hashCode, and what the "
        "garbage collector is doing while your code runs.",
        "Java collections tutorial",
        "https://docs.oracle.com/javase/tutorial/collections/index.html",
        "java equals and hashcode contract explained",
    ),
    "Go": _topic(
        "Go: goroutines, channels and error values",
        "Expect: how you avoid a data race, and why Go returns errors rather "
        "than throwing them.",
        "Effective Go", "https://go.dev/doc/effective_go",
        "golang goroutines and channels explained",
    ),
    "Rust": _topic(
        "Rust: ownership, borrowing and lifetimes",
        "Expect: why the borrow checker accepted your code, and where you had "
        "to clone and why.",
        "The Rust Book",
        "https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html",
        "rust ownership and borrowing explained",
    ),
    "C++": _topic(
        "C++: memory, RAII and smart pointers",
        "Expect: who owns each allocation, and why you chose unique_ptr over "
        "a raw pointer.",
        "cppreference: memory", "https://en.cppreference.com/w/cpp/memory",
        "c++ smart pointers RAII explained",
    ),
    "C": _topic(
        "C: pointers, memory and undefined behaviour",
        "Expect: every malloc paired with a free, and what happens when it is not.",
        "cppreference: C memory", "https://en.cppreference.com/w/c/memory",
        "c pointers and memory management explained",
    ),
    "C#": _topic(
        "C#: async/await, LINQ and deferred execution",
        "Expect: what await returns to the caller, and when LINQ actually runs.",
        "C# async programming",
        "https://learn.microsoft.com/en-us/dotnet/csharp/asynchronous-programming/",
        "c# async await explained",
    ),
    "Ruby": _topic(
        "Ruby: blocks, mixins and method lookup",
        "Expect: how Ruby finds a method, and what a block gives you that an "
        "argument does not.",
        "Ruby documentation", "https://www.ruby-lang.org/en/documentation/",
        "ruby blocks procs lambdas explained",
    ),
    "PHP": _topic(
        "PHP: request lifecycle, arrays and type juggling",
        "Expect: what == does that === does not, and what persists between requests.",
        "PHP manual", "https://www.php.net/manual/en/language.types.php",
        "php type juggling and comparison explained",
    ),
    "Kotlin": _topic(
        "Kotlin: null safety and coroutines",
        "Expect: what the type system guarantees about null, and what a "
        "coroutine scope controls.",
        "Kotlin documentation", "https://kotlinlang.org/docs/null-safety.html",
        "kotlin coroutines explained",
    ),
    "Swift": _topic(
        "Swift: optionals, value types and ARC",
        "Expect: when a struct is copied, and how you avoid a retain cycle.",
        "The Swift Programming Language", "https://docs.swift.org/swift-book/",
        "swift ARC retain cycles explained",
    ),
    "Scala": _topic(
        "Scala: immutability, pattern matching and collections",
        "Expect: why you reached for a val, and what your pattern match misses.",
        "Scala documentation", "https://docs.scala-lang.org/",
        "scala pattern matching explained",
    ),
}


# Import names that map onto a library above under a different spelling.
IMPORT_ALIASES = {
    "sklearn": "sklearn", "scikit_learn": "sklearn",
    "react-dom": "react", "react-router-dom": "react", "@prisma/client": "prisma",
    "express-session": "express", "nextjs": "next", "springframework": "spring",
    "torch": "torch", "pytorch": "torch",
    "rest_framework": "rest_framework", "djangorestframework": "rest_framework",
    "np": "numpy", "pd": "pandas",
}


# -- topics tied to what the analyzer found ----------------------------------

TRAIT_TOPICS: dict[str, Topic] = {
    "sql": _topic(
        "Transactions, race conditions and indexes",
        "Your code reads and writes a database. Expect: what happens when two "
        "requests do it at once, and which column you would index first.",
        "PostgreSQL: transaction isolation",
        "https://www.postgresql.org/docs/current/transaction-iso.html",
        "database transactions and race conditions explained",
    ),
    "async": _topic(
        "asyncio: the event loop, await and blocking calls",
        "Your code is asynchronous. Expect: what await actually yields, and what "
        "one blocking call does to every other request.",
        "Python asyncio documentation", "https://docs.python.org/3/library/asyncio-task.html",
        "python asyncio event loop explained",
    ),
    "except": _topic(
        "Error handling: what to catch, and what to let through",
        "Your code catches exceptions. Expect: why you caught that specific one, "
        "and what a bare except would hide.",
        "Python: errors and exceptions",
        "https://docs.python.org/3/tutorial/errors.html",
        "python exception handling best practices",
    ),
    "recursion": _topic(
        "Recursion: base cases, depth and the iterative version",
        "Your code calls itself. Expect: what stops it, what input would blow the "
        "stack, and how you would rewrite it as a loop.",
        "Python: recursion limit",
        "https://docs.python.org/3/library/sys.html#sys.setrecursionlimit",
        "recursion vs iteration time complexity",
    ),
    "route": _topic(
        "HTTP and REST: status codes, methods and idempotency",
        "Your code exposes endpoints. Expect: why that method and that status "
        "code, and which of your endpoints are safe to retry.",
        "MDN: HTTP response status codes",
        "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status",
        "REST API design status codes idempotency",
    ),
    "dict": _topic(
        "Dictionaries, hashing and Big-O",
        "Your code builds dictionaries. Expect: why lookup is O(1), what makes a "
        "valid key, and when that assumption breaks.",
        "Python: mapping types",
        "https://docs.python.org/3/library/stdtypes.html#mapping-types-dict",
        "python dictionary internals hash table big o",
    ),
    "loop": _topic(
        "Time complexity of your own loops",
        "Expect: the Big-O of the loop you wrote, and what happens to it when the "
        "input grows a hundred times.",
        "Python: time complexity of operations",
        "https://wiki.python.org/moin/TimeComplexity",
        "big o notation explained with python examples",
    ),
}


# Where to send someone for a trait when the code is not Python. Linking the
# Python docs from a JavaScript repository would be worse than useless.
LANGUAGE_DOCS: dict[str, tuple[str, str]] = {
    "JavaScript": ("MDN JavaScript guide",
                   "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"),
    "TypeScript": ("TypeScript handbook", "https://www.typescriptlang.org/docs/handbook/intro.html"),
    "Java": ("Java tutorials", "https://docs.oracle.com/javase/tutorial/"),
    "Go": ("Effective Go", "https://go.dev/doc/effective_go"),
    "Rust": ("The Rust Book", "https://doc.rust-lang.org/book/"),
    "C": ("cppreference: C", "https://en.cppreference.com/w/c"),
    "C++": ("cppreference: C++", "https://en.cppreference.com/w/cpp"),
    "C#": ("C# documentation", "https://learn.microsoft.com/en-us/dotnet/csharp/"),
    "Ruby": ("Ruby documentation", "https://www.ruby-lang.org/en/documentation/"),
    "PHP": ("PHP manual", "https://www.php.net/manual/en/"),
    "Kotlin": ("Kotlin documentation", "https://kotlinlang.org/docs/home.html"),
    "Swift": ("The Swift Programming Language", "https://docs.swift.org/swift-book/"),
    "Scala": ("Scala documentation", "https://docs.scala-lang.org/"),
}

# trait -> (title, why, youtube search), with {lang} filled in.
NEUTRAL_TRAITS: dict[str, tuple[str, str, str]] = {
    "async": (
        "Concurrency in {lang}",
        "Your code runs work concurrently. Expect: what actually happens while "
        "it waits, and what one blocking call would do to everything else.",
        "{lang} async concurrency explained",
    ),
    "except": (
        "Error handling in {lang}",
        "Your code handles failures. Expect: why you handled that specific "
        "one, and what a catch-all would hide.",
        "{lang} error handling best practices",
    ),
    "recursion": (
        "Recursion: base cases, depth and the iterative version",
        "Your code calls itself. Expect: what stops it, what input would blow "
        "the stack, and how you would rewrite it as a loop.",
        "recursion vs iteration {lang}",
    ),
    "dict": (
        "Maps, hashing and Big-O in {lang}",
        "Your code builds key-value structures. Expect: why lookup is O(1), "
        "what makes a valid key, and when that breaks.",
        "{lang} hash map internals big o",
    ),
    "loop": (
        "Time complexity of your own loops",
        "Expect: the Big-O of the loop you wrote, and what happens when the "
        "input grows a hundred times.",
        "big o notation explained {lang}",
    ),
}


def _trait_topic(trait: str, language: str) -> Topic | None:
    """Python keeps its own wording and links; other languages get theirs."""
    if language == "Python" or trait not in NEUTRAL_TRAITS:
        return TRAIT_TOPICS.get(trait)
    title, why, search = NEUTRAL_TRAITS[trait]
    docs_label, docs_url = LANGUAGE_DOCS.get(
        language, ("Python tutorial", "https://docs.python.org/3/tutorial/"))
    return _topic(
        title.format(lang=language),
        why,
        docs_label,
        docs_url,
        search.format(lang=language),
    )


# Always worth revising, whatever the project is.
GIT_TOPIC = _topic(
        "Git: branches, merges and reading your own history",
        "Expect: how you would undo a bad commit, and what your branching looked "
        "like on this project.",
        "Pro Git book", "https://git-scm.com/book/en/v2",
        "git branching and merge conflicts explained",
)


def _always(language: str) -> list[Topic]:
    """The two topics every interview ends with, in the repo's own language."""
    label, url = LANGUAGE_DOCS.get(
        language, ("Python: idiomatic style (PEP 8)", "https://peps.python.org/pep-0008/"))
    if language != "Python":
        label = f"{language}: idiomatic style"
    return [
        _topic(
            "Explaining your own design decisions",
            "The question behind every question: why did you build it this way, "
            "and what would you do differently now?",
            label, url,
            "how to explain your project in a technical interview",
        ),
        GIT_TOPIC,
    ]


def _root_module(name: str) -> str:
    return name.split(".")[0].lower()


JS_IMPORT_RE = re.compile(
    r"""(?:^|\s)(?:import\s[^;'"]*from\s*|import\s*|require\s*\(\s*)['"]([^'"]+)['"]"""
)
OTHER_IMPORT_RE = re.compile(r"^\s*(?:import|use|using|#include)\s+[<\"]?([\w./:]+)",
                             re.MULTILINE)
_SKIP_PREFIXES = {"com", "org", "net", "io", "www", "std", "java", "javax",
                  "github", "golang", "x", "system"}


def _foreign_imports(text: str) -> set[str]:
    """Package names from import, require, using and include lines."""
    names: set[str] = set()
    for raw in JS_IMPORT_RE.findall(text):
        if raw.startswith("."):
            continue                      # a file of their own, not a library
        parts = raw.split("/")
        names.add("/".join(parts[:2]).lower() if raw.startswith("@")
                  else parts[0].lower())
    for raw in OTHER_IMPORT_RE.findall(text):
        for piece in [p for p in re.split(r"[./:]", raw) if p][:3]:
            lowered = piece.lower()
            if lowered not in _SKIP_PREFIXES:
                names.add(lowered)
                break
    return names


def collect_imports(files: Iterable) -> set[str]:
    """Libraries imported anywhere in the repository's own code."""
    found: set[str] = set()
    for file in files:
        path = file.path.replace("\\", "/")
        if should_skip_path(path):
            continue
        if not is_python(path):
            if language_for(path) is not None:
                found |= _foreign_imports(file.text)
            continue
        try:
            tree = ast.parse(file.text)
        except (SyntaxError, ValueError, RecursionError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.add(_root_module(alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(_root_module(node.module))
    return found


def suggest_topics(files: Iterable, functions: list[FunctionInfo],
                   limit: int = 7) -> list[dict]:
    """Libraries first, then what the code does, then the universals."""
    picked: list[Topic] = []
    seen: set[str] = set()

    def add(topic: Topic) -> None:
        if topic.name not in seen:
            seen.add(topic.name)
            picked.append(topic)

    imports = collect_imports(files)
    for module in sorted(imports):
        key = IMPORT_ALIASES.get(module, module)
        topic = LIBRARY_TOPICS.get(key)
        if topic is not None:
            add(topic)

    # The languages the interview actually covers, most used first.
    language_counts: dict[str, int] = {}
    for info in functions:
        language_counts[info.language] = language_counts.get(info.language, 0) + 1
    languages = sorted(language_counts, key=lambda key: -language_counts[key])
    for language in languages:
        topic = LANGUAGE_TOPICS.get(language)
        if topic is not None:
            add(topic)

    main_language = languages[0] if languages else "Python"

    # What the code does, most common first, in that language's terms.
    counts: dict[str, int] = {}
    for info in functions:
        for trait in info.traits:
            counts[trait] = counts.get(trait, 0) + 1
    for trait, _ in sorted(counts.items(), key=lambda pair: -pair[1]):
        topic = _trait_topic(trait, main_language)
        if topic is not None:
            add(topic)

    for topic in _always(main_language):
        add(topic)

    return [topic.to_dict() for topic in picked[:limit]]
