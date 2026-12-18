from __future__ import annotations

import textwrap
from dataclasses import dataclass

import pytest

from app.analyzer import (
    analyze_files,
    cyclomatic_complexity,
    pick_functions,
    score_function,
    should_skip_path,
)
from tests.conftest import SAMPLE_APP, SAMPLE_UTILS


@dataclass
class Fake:
    path: str
    text: str


def analyze(mapping: dict[str, str]):
    return analyze_files([Fake(path=p, text=t) for p, t in mapping.items()])


def by_name(functions, name):
    for info in functions:
        if info.name == name:
            return info
    raise AssertionError(f"{name} not found in {[f.name for f in functions]}")


# -- file selection ---------------------------------------------------------

@pytest.mark.parametrize("path", [
    "tests/test_app.py", "app/tests/helpers.py", "migrations/0001_init.py",
    "alembic/env.py", ".venv/lib/x.py", "docs/conf.py", "examples/demo.py",
    "build/lib/app.py", "setup.py", "conftest.py", "manage.py",
    "app/test_views.py", "app/views_test.py", "node_modules/x/y.py",
    "app/__init__.py",
])
def test_skipped_paths(path):
    assert should_skip_path(path) is True


@pytest.mark.parametrize("path", [
    "app/main.py", "src/service/booking.py", "protest/views.py", "contest.py",
])
def test_kept_paths(path):
    assert should_skip_path(path) is False


def test_skipped_folders_contribute_no_functions():
    functions = analyze({
        "app/main.py": SAMPLE_APP,
        "tests/test_main.py": SAMPLE_APP,
        "migrations/0001.py": SAMPLE_APP,
    })
    assert all(f.path == "app/main.py" for f in functions)


def test_unparseable_file_is_skipped_not_fatal():
    functions = analyze({
        "app/main.py": SAMPLE_APP,
        "app/broken.py": "def oops(:\n    this is not python\n",
    })
    assert functions
    assert all(f.path == "app/main.py" for f in functions)


# -- line numbers -----------------------------------------------------------

def test_line_numbers_include_decorators_and_match_source():
    source = SAMPLE_APP
    functions = analyze({"app/main.py": source})
    info = by_name(functions, "create_booking")

    lines = source.split("\n")
    assert lines[info.line_start - 1].startswith('@app.post("/bookings")')
    assert lines[info.line_end - 1].strip() == "return record"
    # The stored source is exactly those lines from the file.
    assert info.source == "\n".join(lines[info.line_start - 1: info.line_end])


def test_multiple_decorators_start_at_the_first_one():
    code = textwrap.dedent('''\
        import functools

        @functools.cache
        @staticmethod
        def tally(values):
            total = 0
            for value in values:
                total += value
            return total
    ''')
    info = by_name(analyze({"a.py": code}), "tally")
    assert info.line_start == 3
    assert info.source.split("\n")[0] == "@functools.cache"


def test_source_splits_on_real_newlines_only():
    # A form feed inside a string would fool str.splitlines().
    code = 'def render(rows):\n    header = "a\\x0cb"\n    for row in rows:\n        print(header, row)\n    return header\n'
    info = by_name(analyze({"a.py": code}), "render")
    assert info.line_start == 1
    assert info.line_end == 5
    assert info.source.count("\n") == 4


def test_short_functions_are_ignored():
    code = "def tiny(a):\n    return a + 1\n"
    assert analyze({"a.py": code}) == []


def test_long_function_is_shortened_to_120_lines():
    body = "\n".join(f"    step_{i} = {i}" for i in range(200))
    code = f"def huge():\n{body}\n    return step_0\n"
    info = by_name(analyze({"a.py": code}), "huge")
    assert info.shortened is True
    assert info.line_start == 1
    assert info.line_end == 120
    assert len(info.source.split("\n")) == 120


def test_shortened_function_only_reports_visible_traits():
    head = "\n".join(f"    value_{i} = {i}" for i in range(150))
    code = f"def late_loop(items):\n{head}\n    for item in items:\n        print(item)\n"
    info = by_name(analyze({"a.py": code}), "late_loop")
    assert info.shortened is True
    assert "loop" not in info.traits


# -- traits -----------------------------------------------------------------

def test_traits_on_a_route():
    info = by_name(analyze({"app/main.py": SAMPLE_APP}), "create_booking")
    assert info.is_route is True
    for trait in ("route", "async", "except", "raise", "dict"):
        assert trait in info.traits


def test_sql_and_loop_traits():
    info = by_name(analyze({"app/main.py": SAMPLE_APP}), "load_beds")
    assert "sql" in info.traits
    assert "loop" in info.traits
    assert "dict" in info.traits


def test_method_recursion_via_self():
    info = by_name(analyze({"app/tree.py": SAMPLE_UTILS}), "Tree.depth")
    assert "recursion" in info.traits


def test_plain_function_recursion():
    info = by_name(analyze({"app/tree.py": SAMPLE_UTILS}), "walk_everything")
    assert "recursion" in info.traits


def test_non_recursive_method_with_loop():
    info = by_name(analyze({"app/tree.py": SAMPLE_UTILS}), "Tree.flatten")
    assert "recursion" not in info.traits
    assert "loop" in info.traits


def test_super_call_is_not_recursion():
    code = textwrap.dedent('''\
        class Child(Parent):
            def handle(self, event):
                result = super().handle(event)
                if result is None:
                    return None
                return result
    ''')
    info = by_name(analyze({"a.py": code}), "Child.handle")
    assert "recursion" not in info.traits


def test_same_method_name_on_another_object_is_not_recursion():
    code = textwrap.dedent('''\
        class Service:
            def handle(self, event):
                other = self.delegate
                value = other.handle(event)
                if value:
                    return value
                return None
    ''')
    info = by_name(analyze({"a.py": code}), "Service.handle")
    assert "recursion" not in info.traits


# -- callers ----------------------------------------------------------------

def test_callers_counted_by_name():
    info = by_name(analyze({"app/main.py": SAMPLE_APP}), "save_booking")
    assert info.callers == 1


def test_common_names_are_never_counted_as_callers():
    code = textwrap.dedent('''\
        def get(self, key):
            if key is None:
                return None
            return self.store[key]

        def user():
            data = {}
            data.get("a")
            data.get("b")
            data.get("c")
            return data
    ''')
    info = by_name(analyze({"a.py": code}), "get")
    assert info.callers == 0


def test_recursive_self_calls_do_not_count_as_callers():
    info = by_name(analyze({"app/tree.py": SAMPLE_UTILS}), "walk_everything")
    assert info.callers == 0


# -- scoring and picking ----------------------------------------------------

def test_score_formula():
    functions = analyze({"app/main.py": SAMPLE_APP})
    for info in functions:
        expected = (
            2 * min(info.complexity, 15)
            + 3 * min(info.callers, 8)
            + 2 * len(info.traits)
            + (6 if info.is_route else 0)
        )
        assert info.score == expected == score_function(info)


def test_route_outranks_a_similar_plain_function():
    functions = analyze({"app/main.py": SAMPLE_APP})
    route = by_name(functions, "create_booking")
    plain = by_name(functions, "count_free_beds")
    assert route.score > plain.score


def test_complexity_counts_branches():
    code = textwrap.dedent('''\
        def classify(value, flag):
            if value > 10 and flag:
                return "big"
            for item in range(value):
                if item % 2:
                    continue
            try:
                return str(value)
            except TypeError:
                return "?"
    ''')
    import ast
    tree = ast.parse(code)
    node = tree.body[0]
    assert cyclomatic_complexity(node) >= 6


def test_pick_prefers_two_per_file_then_relaxes():
    files = {f"app/mod{i}.py": SAMPLE_APP for i in range(6)}
    chosen = pick_functions(analyze(files))
    assert len(chosen) == 10
    counts: dict[str, int] = {}
    for info in chosen:
        counts[info.path] = counts.get(info.path, 0) + 1
    assert max(counts.values()) == 2


def test_pick_relaxes_when_only_one_file():
    chosen = pick_functions(analyze({"app/main.py": SAMPLE_APP, "app/tree.py": SAMPLE_UTILS}))
    assert len(chosen) == 7  # every qualifying function in the two samples
    assert all(c.id for c in chosen)


def test_pick_is_capped_at_ten():
    files = {f"app/mod{i}.py": SAMPLE_APP for i in range(20)}
    assert len(pick_functions(analyze(files))) == 10


def test_ids_are_unique():
    chosen = pick_functions(analyze({f"app/mod{i}.py": SAMPLE_APP for i in range(6)}))
    assert len({c.id for c in chosen}) == len(chosen)
