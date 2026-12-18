"""The scanner that reads languages other than Python."""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

import pytest

from app.analyzer import analyze_files, pick_functions
from app.languages import (
    is_python, is_supported_source, language_for, mask_source,
)


@dataclass
class F:
    path: str
    text: str


def analyze(path: str, text: str):
    return sorted(analyze_files([F(path, text)]), key=lambda f: f.line_start)


def one(path: str, text: str, name: str):
    for info in analyze(path, text):
        if info.name == name:
            return info
    raise AssertionError(f"{name} not in {[f.name for f in analyze(path, text)]}")


def check_lines(info, text: str, first: str, last: str) -> None:
    """The stored source must be exactly those lines of the real file."""
    lines = text.split("\n")
    assert lines[info.line_start - 1].strip().startswith(first), (
        f"start line {info.line_start} is {lines[info.line_start - 1]!r}")
    assert lines[info.line_end - 1].strip().startswith(last), (
        f"end line {info.line_end} is {lines[info.line_end - 1]!r}")
    assert info.source == "\n".join(lines[info.line_start - 1: info.line_end])


# -- which files are read ---------------------------------------------------

@pytest.mark.parametrize("path,language", [
    ("src/a.js", "JavaScript"), ("src/a.jsx", "JavaScript"),
    ("src/a.ts", "TypeScript"), ("src/a.tsx", "TypeScript"),
    ("A.java", "Java"), ("main.go", "Go"), ("lib.rs", "Rust"),
    ("a.c", "C"), ("a.cpp", "C++"), ("A.cs", "C#"), ("a.rb", "Ruby"),
    ("a.php", "PHP"), ("A.kt", "Kotlin"), ("a.swift", "Swift"),
    ("a.scala", "Scala"),
])
def test_language_detected_from_extension(path, language):
    found = language_for(path)
    assert found is not None and found.name == language
    assert is_supported_source(path)


def test_python_is_not_scanned():
    assert is_python("app/main.py")
    assert language_for("app/main.py") is None


@pytest.mark.parametrize("path", ["README.md", "a.json", "a.ipynb", "a.yml", "a.css"])
def test_unsupported_files(path):
    assert not is_supported_source(path)


# -- masking ----------------------------------------------------------------

def test_braces_inside_strings_and_comments_are_ignored():
    js = language_for("a.js")
    assert js is not None
    text = 'const a = "{{{";\n// }}} comment\n/* } */\nfunction f() { return 1; }\n'
    masked = mask_source(text, js)
    assert "{" not in masked[0] and "{" not in masked[1] and "}" not in masked[2]
    assert masked[3].count("{") == 1
    # Positions are preserved, so line numbers never drift.
    assert [len(line) for line in masked] == [len(line) for line in text.split("\n")]


def test_a_brace_in_a_string_does_not_swallow_the_function():
    text = textwrap.dedent('''\
        function render(rows) {
          const open = "{";
          const close = "}";
          for (const row of rows) {
            console.log(open, row, close);
          }
          return open;
        }
    ''')
    info = one("a.js", text, "render")
    check_lines(info, text, "function render", "}")
    assert info.line_start == 1 and info.line_end == 8


# -- JavaScript -------------------------------------------------------------

EXPRESS = textwrap.dedent('''\
    const express = require("express");
    const app = express();

    app.post("/bookings", async (req, res) => {
      const beds = await countFreeBeds(req.body.roomId);
      if (beds <= 0) {
        throw new Error("No beds left");
      }
      const record = { room: req.body.roomId };
      try {
        await saveBooking(record);
      } catch (err) {
        return res.status(400).json({ error: "bad" });
      }
      return res.json(record);
    });

    function countFreeBeds(roomId) {
      let total = 0;
      for (const bed of loadBeds(roomId)) {
        if (bed.free) { total += 1; }
      }
      return total;
    }

    function walkTree(node) {
      if (!node) { return 0; }
      return 1 + walkTree(node.child);
    }

    class Tree {
      depth(node) {
        if (node === null) { return 0; }
        return 1 + this.depth(node.left);
      }
    }
''')


def test_express_route_is_named_after_its_path():
    info = one("src/server.js", EXPRESS, "POST /bookings")
    check_lines(info, EXPRESS, "app.post", "});")
    assert info.is_route is True
    for trait in ("route", "async", "except", "raise", "dict"):
        assert trait in info.traits, f"{trait} missing from {info.traits}"


def test_plain_function_lines_and_traits():
    info = one("src/server.js", EXPRESS, "countFreeBeds")
    check_lines(info, EXPRESS, "function countFreeBeds", "}")
    assert "loop" in info.traits
    assert "recursion" not in info.traits


def test_recursion_needs_a_real_self_call():
    assert "recursion" in one("src/server.js", EXPRESS, "walkTree").traits
    # this.depth() counts, exactly as self.name() does in Python.
    assert "recursion" in one("src/server.js", EXPRESS, "Tree.depth").traits \
        if any(f.name == "Tree.depth" for f in analyze("src/server.js", EXPRESS)) \
        else "recursion" in one("src/server.js", EXPRESS, "depth").traits


def test_a_declaration_is_never_counted_as_recursion():
    """Every function mentions its own name once, on its signature."""
    for info in analyze("src/server.js", EXPRESS):
        if info.name in ("countFreeBeds", "POST /bookings"):
            assert "recursion" not in info.traits


def test_language_is_recorded():
    assert all(f.language == "JavaScript" for f in analyze("a.js", EXPRESS))


# -- Go ---------------------------------------------------------------------

GO = textwrap.dedent('''\
    package main

    import "net/http"

    func CreateBooking(w http.ResponseWriter, r *http.Request) {
    \tbeds := countFreeBeds(1)
    \tif beds <= 0 {
    \t\tpanic("no beds")
    \t}
    \tw.WriteHeader(200)
    }

    func countFreeBeds(roomID int) int {
    \trows, err := db.Query("SELECT id FROM beds WHERE room_id = ?", roomID)
    \tif err != nil {
    \t\treturn 0
    \t}
    \ttotal := 0
    \tfor rows.Next() {
    \t\ttotal++
    \t}
    \treturn total
    }
''')


def test_go_functions():
    create = one("cmd/main.go", GO, "CreateBooking")
    check_lines(create, GO, "func CreateBooking", "}")
    assert "raise" in create.traits          # panic

    count = one("cmd/main.go", GO, "countFreeBeds")
    assert "sql" in count.traits
    assert "loop" in count.traits
    assert count.language == "Go"


def test_go_caller_counts():
    assert one("cmd/main.go", GO, "countFreeBeds").callers == 1


# -- Java -------------------------------------------------------------------

JAVA = textwrap.dedent('''\
    package app;

    @RestController
    public class BookingController {

        @PostMapping("/bookings")
        public Booking create(@RequestBody BookingRequest request) {
            int beds = countFreeBeds(request.getRoomId());
            if (beds <= 0) {
                throw new IllegalStateException("No beds");
            }
            Map<String, Object> record = new HashMap<>();
            try {
                save(record);
            } catch (SQLException e) {
                throw new RuntimeException(e);
            }
            return new Booking(record);
        }

        private int countFreeBeds(int roomId) {
            int total = 0;
            for (Bed bed : loadBeds(roomId)) {
                total++;
            }
            return total;
        }
    }
''')


def test_java_annotation_is_part_of_the_function():
    info = one("src/BookingController.java", JAVA, "create")
    check_lines(info, JAVA, "@PostMapping", "}")
    assert info.is_route is True
    for trait in ("route", "except", "raise", "dict"):
        assert trait in info.traits


def test_java_private_method():
    info = one("src/BookingController.java", JAVA, "countFreeBeds")
    check_lines(info, JAVA, "private int countFreeBeds", "}")
    assert "loop" in info.traits


# -- Ruby, Rust, C# ---------------------------------------------------------

RUBY = textwrap.dedent('''\
    class BookingsController
      def create
        beds = count_free_beds(params[:room_id])
        raise "no beds" if beds <= 0
        record = { room: params[:room_id] }
        begin
          save(record)
        rescue StandardError => e
          return render json: { error: e }
        end
        render json: record
      end

      def count_free_beds(room_id)
        total = 0
        load_beds(room_id).each do |bed|
          total += 1 if bed.free?
        end
        total
      end
    end
''')


def test_ruby_def_end_matching():
    create = one("app/controller.rb", RUBY, "create")
    check_lines(create, RUBY, "def create", "end")
    assert "raise" in create.traits
    assert "except" in create.traits

    count = one("app/controller.rb", RUBY, "count_free_beds")
    check_lines(count, RUBY, "def count_free_beds", "end")


RUST = textwrap.dedent('''\
    pub fn depth(node: &Node) -> usize {
        if node.children.is_empty() {
            return 0;
        }
        let mut best = 0;
        for child in &node.children {
            best = best.max(depth(child));
        }
        best + 1
    }
''')


def test_rust_function():
    info = one("src/lib.rs", RUST, "depth")
    check_lines(info, RUST, "pub fn depth", "}")
    assert "loop" in info.traits
    assert "recursion" in info.traits
    assert info.language == "Rust"


CSHARP = textwrap.dedent('''\
    public class BookingService
    {
        [HttpPost]
        public async Task<Booking> CreateAsync(BookingRequest request)
        {
            var beds = await CountFreeBedsAsync(request.RoomId);
            if (beds <= 0)
            {
                throw new InvalidOperationException("No beds");
            }
            return new Booking(request);
        }
    }
''')


def test_csharp_function():
    info = one("Services/BookingService.cs", CSHARP, "CreateAsync")
    assert info.is_route is True
    assert "async" in info.traits
    assert "raise" in info.traits


# -- the whole repository ---------------------------------------------------

def test_a_mixed_repository_is_read_as_one():
    files = [
        F("src/server.js", EXPRESS),
        F("cmd/main.go", GO),
        F("src/BookingController.java", JAVA),
        F("app/service.py", "def handle(payload):\n"
                            "    out = {}\n"
                            "    for key in payload:\n"
                            "        out[key] = key\n"
                            "    return out\n"),
    ]
    functions = analyze_files(files)
    languages = {f.language for f in functions}
    assert languages == {"JavaScript", "Go", "Java", "Python"}

    chosen = pick_functions(functions)
    assert len(chosen) >= 3
    assert len({c.id for c in chosen}) == len(chosen)


def test_a_file_that_cannot_be_scanned_is_skipped_not_fatal():
    files = [
        F("src/broken.js", "function oops( {{{ unbalanced"),
        F("cmd/main.go", GO),
    ]
    functions = analyze_files(files)
    assert functions
    assert all(f.path == "cmd/main.go" for f in functions)


def test_minified_bundles_do_not_explode():
    """One enormous line should not hang or produce nonsense."""
    blob = "function a(){return 1}" * 2000
    functions = analyze_files([F("dist/bundle.js", blob)])
    assert isinstance(functions, list)


def test_a_javascript_repo_is_never_sent_to_the_python_docs():
    """The whole point of multi-language support: no Python links on JS code."""
    from app.topics import suggest_topics

    files = [
        F(
            "src/server.js",
            "const express = require('express');\n"
            "const app = express();\n"
            "app.get('/beds', async (req, res) => {\n"
            "  try {\n"
            "    const rows = {};\n"
            "    for (const bed of await loadBeds()) {\n"
            "      rows[bed.id] = bed;\n"
            "    }\n"
            "    res.json(rows);\n"
            "  } catch (err) {\n"
            "    res.status(500).json({ error: 'failed' });\n"
            "  }\n"
            "});\n",
        )
    ]
    functions = pick_functions(analyze_files(files))
    assert functions, "expected at least one JavaScript function"
    assert all(info.language == "JavaScript" for info in functions)

    topics = suggest_topics(files, functions)
    assert topics, "expected topics for a JavaScript repository"
    for topic in topics:
        assert "docs.python.org" not in topic["docs_url"], topic["name"]
        assert "peps.python.org" not in topic["docs_url"], topic["name"]
        assert "asyncio" not in topic["name"].lower(), topic["name"]
    # The language's own topic must survive the cap on how many we show.
    assert any("JavaScript" in topic["name"] for topic in topics)
