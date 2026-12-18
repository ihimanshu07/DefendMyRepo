# DefendMyRepo

**Can you explain your own code?**

Paste a link to a public repository on GitHub. The app reads the code, picks
the ten functions that matter most, and asks an interview question about those
exact lines. You answer in your own words, and each answer is marked out
of ten with what you got right, what you missed, and a strong answer to compare
against.

Built for freshers and students preparing for technical interviews.

## What makes it more than a wrapper around an AI

A parser does the choosing, not the AI. Python files go through Python's own
`ast` module; the other thirteen languages go through a structural scanner that
reads declarations, braces and blocks without executing anything. Either way it
measures each function and ranks them. The AI is handed ten specific functions
with real line numbers and is asked to do two things only: write the questions
and mark the answers. It never decides what is worth asking about, and
everything it returns is checked against the real code before it is stored.

That means the questions are about *your* lines — "what happens between lines 43
and 45 when two requests arrive at once" — rather than "explain FastAPI".

## Languages it reads

Python, JavaScript, TypeScript, Java, Go, Rust, C, C++, C#, Ruby, PHP, Kotlin,
Swift and Scala — twenty-seven file extensions in all. A repository can mix
them; the ten functions are picked across the whole repository and each question
is told which language its function is written in.

Notebooks, templates and config-only repositories are not read.

## What to revise afterwards

Every result ends with up to seven topics drawn from the code that was actually
read: the libraries it imports, what the chosen functions do (routes, async,
error handling, SQL, recursion), and the languages present. Each topic links to
one page of official documentation and one YouTube **search**.

The search is deliberate. A specific video can be deleted, renamed or turn out
to be wrong, and we are not going to claim a video is good when we have not
watched it. A search for the right terms cannot rot.

## The design

Two surfaces and one ink. Light mode is warm paper (`#f4f1ea`), dark mode is
true black, and depth comes from a second tone rather than from borders or
shadow. Type is Geist, with headings at weight 480 and tight tracking so large
text does not shout. Every button is a full pill. The signature motion is the
headline: each word arrives blurred and grey, then settles into sharp ink.

Colour is reserved for things that are not body text — the score bands and the
highlighted lines in a code block. All body text clears 4.5:1 in both themes,
and `prefers-reduced-motion` removes every animation rather than merely
shortening it.

## Not in this version

Logins, payments, private repositories, voice, and leaderboards.

---

## How the analyzer works

Everything in this section happens in `backend/app/analyzer.py` and
`languages.py`, with no AI and no execution of your code. Repository files are
parsed as text and never imported or run.

Python uses the standard library's `ast`. The other languages use a structural
scanner: it first blanks out every string and comment while keeping each
character in place, so a brace inside a string can never be mistaken for code,
then matches declarations and walks braces (or `def`/`end`, for Ruby) to find
where each function begins and ends.

**1. Files are filtered.** Tests, migrations, virtual environments, docs,
examples, build folders, `setup.py`, `conftest.py`, `manage.py` and `__init__.py`
are skipped, along with test files in any of the languages — `test_*.py`,
`*.test.ts`, `*.spec.tsx`, `*_test.go`, `*_spec.rb` and the rest. A file that
does not parse is skipped on its own and never fails the whole repository.

**2. Every function and method is measured.** For each one the analyzer records
its path, its name (`Class.method` for methods), its first line *including any
decorators*, its last line, its source, its cyclomatic complexity, roughly how
many places call it, and its traits.

**3. Traits** are the interesting things a function does: `route`, `async`,
`loop`, `except`, `raise`, `dict`, `sql` and `recursion`.

Two details matter here. Recursion means a real self-call: a plain function
calling its own name, or a method calling `self.name()`. A `super().name()` call
or a call to the same method on a different object does not count. And caller
counts ignore names shared with built-ins and common methods, because knowing
that something called `get` appears 400 times tells you nothing.

**4. Functions are scored:**

```
score = 2 × min(complexity, 15)
      + 3 × min(callers, 8)
      + 2 × (number of traits)
      + 6 if it is a route
```

Functions shorter than four lines are ignored. Functions longer than 120 lines
are cut to their first 120, marked as shortened, and only report traits found in
the part that is actually shown — so you are never asked about code you cannot
see.

**5. Ten are picked**, at most two per file. If that does not fill ten, the limit
relaxes to four per file, then to no limit at all. Fewer than three qualifying
functions and the app says *"There isn't enough code here for an interview."*

Source is split on real newlines only, never with `str.splitlines()`, so a form
feed or an unusual character inside a string cannot shift the numbering. Line
numbers match what you see on GitHub, and every line number in the app links
straight to that line at that exact commit.

---

## Running it locally

You need Python 3.12 or newer and Node 20 or newer.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # app + pytest
cp .env.example .env
```

Open `.env` and set `IP_SALT` to any long random string:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

A Gemini key is optional. Without one the app runs in practice mode only. Then:

```bash
uvicorn app.main:app --reload --port 8000
```

Check it with `curl http://127.0.0.1:8000/api/health`.

The database defaults to a SQLite file. Tables are created on startup, so there
is no migration step.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local       # already points at http://127.0.0.1:8000
npm run dev
```

Open http://localhost:3000.

### Tests

```bash
cd backend && pytest             # 158 tests, GitHub and Gemini both mocked
cd frontend && npm run build     # must pass with no type errors
```

No test touches the network. Nothing in the test suite needs an API key.

---

## Deploying

### 1. Database on Neon

1. Create a free project at [neon.tech](https://neon.tech) and pick a region
   near your Render region.
2. Copy the pooled connection string. It starts with `postgresql://`.
3. Keep it for the next step. Both `postgres://` and `postgresql://` links work;
   the app rewrites them to `postgresql+psycopg://` itself.

Supabase works the same way — use its connection pooler string.

### 2. API on Render

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and point it at the repository. It
   reads `render.yaml`.
3. Fill in the variables Render marks as required:
   - `DATABASE_URL` — the Neon string from step 1
   - `GEMINI_API_KEY` — from [Google AI Studio](https://aistudio.google.com/apikey),
     or leave blank to run in practice mode only
   - `GITHUB_TOKEN` — optional, see the limits below
   - `ALLOWED_ORIGINS` — your Vercel URL, with no trailing slash. You will not
     have it until step 3, so come back and set it then.
4. Deploy, and check `https://your-service.onrender.com/api/health`.

`IP_SALT` is generated for you. Do not copy it anywhere.

### 3. Frontend on Vercel

1. In Vercel, import the repository and set the **root directory** to
   `frontend`.
2. Add one environment variable:
   `NEXT_PUBLIC_API_URL = https://your-service.onrender.com`
3. Deploy, then go back to Render and put the Vercel URL in `ALLOWED_ORIGINS`.
   The browser cannot call the API until you do.

Anything prefixed `NEXT_PUBLIC_` is visible in the browser, so never put a key
there. The only API key the frontend ever handles is one a visitor types in
themselves, which is held in that tab's `sessionStorage` and sent as a header.

---

## Known limits

**Render's free plan sleeps.** After about fifteen minutes of no traffic the
service shuts down, and the next request waits roughly fifty seconds for it to
wake. This is why the loading screen says the first visit can take up to a
minute.

**Gemini's free tier returns 503 fairly often** when the model is busy. The app
retries once after a short pause, and if it still fails the interview stays open
so you can hand your answers in again — nothing is lost. If it keeps happening,
practice mode always works, or set `GEMINI_MODEL=gemini-3.6-flash`.

**GitHub allows 60 requests an hour** from an unauthenticated server, shared by
everyone using your deployment. A `GITHUB_TOKEN` raises that to 5000. A
fine-grained token with no scopes at all is enough, because only public data is
ever read.

**Ten AI interviews per visitor per day** on the server's own key. Practice mode
has no limit, and a visitor using their own Gemini key is not counted. Visitors
are identified by a salted hash of their IP address; the address itself is never
stored.

**Repository limits:** 30 MB download, 250 MB unpacked, 300 KB per file, 1000
source files. All are enforced while the archive is being read, not afterwards.

**Readable source only.** A repository with no file in a supported language is
refused with an explanation naming the languages that do work.

**Anyone with an interview link can read it,** including the answers and the
marks. The id is 32 random hex characters so it cannot be guessed, but the app
warns you before it copies the link.

---

## Troubleshooting

**Animations do not play.** Check `prefers-reduced-motion` first. Laptops and
tablets often have it switched on without their owner knowing, and macOS turns
it on with "Reduce motion" in Accessibility. With it on this is working as
intended: words appear in place instead of settling in, and every other effect
becomes an instant change.

**The browser cannot reach the API.** Almost always `ALLOWED_ORIGINS` on Render
not matching your Vercel URL exactly. No trailing slash, and `https` not `http`.

**`next build` fails with "Failed to load SWC binary".** Windows Smart App
Control blocks Next.js's unsigned native compiler. It cannot be allowed for a
single file, and turning it off is irreversible. Build inside WSL instead:
install Node there with nvm, then run `npm install` and `npm run build` from
WSL, making sure WSL's own Node is first on `PATH` rather than the Windows one.
Vercel builds on Linux and is unaffected.

**Marking fails and the interview stays unmarked.** That is deliberate. If the
AI cannot be reached, nothing is saved, so press "Hand in answers" again.

---

## Project layout

```
backend/
  app/
    main.py       the HTTP API and all four endpoints
    config.py     settings, and the DATABASE_URL rewriting
    db.py         the two tables, and the visitor hashing
    errors.py     every error, each with a code and a next step
    github.py     link parsing, and reading the tarball in memory
    analyzer.py   choosing and ranking functions, in any language
    languages.py  the structural scanner for the thirteen non-Python languages
    topics.py     what to revise, from the imports and traits that were found
    ai.py         the two Gemini calls, and validating what comes back
    practice.py   template questions, for when there is no AI
  tests/          158 tests, with GitHub and Gemini mocked
frontend/
  app/            the three pages, and the design system in globals.css
  components/     the pieces each page is built from
  lib/api.ts      the only file that talks to the backend
render.yaml       the API's deployment, as a Render blueprint
screenshots/      every page, in both themes, at three widths
```

## A note on safety

Repository code and student answers are treated as data everywhere. The AI is
told to ignore any instruction inside them, answers are escaped before being
sent, and every value that comes back is validated in Python: unknown function
ids are dropped, line numbers are pulled back inside the real function, scores
are clamped to 0–10, blank answers always score zero, and the total is added up
in Python rather than taken from the model. If the AI skips even one answer, the
whole marking is rejected and the interview stays open.

Your code is read into memory, analysed, and discarded. It is never written to
disk, never imported, and never executed.
