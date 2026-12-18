"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  ApiError,
  getInterview,
  submitAnswers,
  type Interview,
} from "@/lib/api";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { CodeBlock } from "@/components/CodeBlock";
import { QuestionStepper } from "@/components/QuestionStepper";
import { MarksView } from "@/components/MarksView";

const KIND_LABEL: Record<string, string> = {
  design: "Design",
  trace: "Trace",
  edge_case: "Edge case",
  change: "Change",
  debugging: "Debugging",
};

function draftKey(id: string): string {
  return `dmr-draft-${id}`;
}

export function InterviewClient({ id }: { id: string }) {
  const [interview, setInterview] = useState<Interview | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [answers, setAnswers] = useState<string[]>([]);
  const [current, setCurrent] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [confirmBlanks, setConfirmBlanks] = useState(false);
  const answerRef = useRef<HTMLTextAreaElement>(null);
  const reduced = useReducedMotion();

  // -- load -----------------------------------------------------------
  useEffect(() => {
    let cancelled = false;
    getInterview(id)
      .then((data) => {
        if (cancelled) return;
        setInterview(data);
        // Drafts saved while typing survive a refresh.
        let restored: string[] | null = null;
        try {
          const raw = window.localStorage.getItem(draftKey(id));
          if (raw) {
            const parsed: unknown = JSON.parse(raw);
            if (
              Array.isArray(parsed) &&
              parsed.every((entry) => typeof entry === "string")
            ) {
              restored = parsed as string[];
            }
          }
        } catch {
          restored = null;
        }
        const blank = Array.from({ length: data.questions.length }, () => "");
        setAnswers(
          data.answers ??
            (restored
              ? blank.map((_, index) => restored?.[index] ?? "")
              : blank),
        );
      })
      .catch((caught) => {
        if (cancelled) return;
        setLoadError(
          caught instanceof ApiError
            ? caught.message
            : "We couldn't load that interview. Please start a new one.",
        );
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  // -- drafts ----------------------------------------------------------
  useEffect(() => {
    if (!interview || interview.submitted || answers.length === 0) return;
    try {
      window.localStorage.setItem(draftKey(id), JSON.stringify(answers));
    } catch {
      // A full or blocked localStorage only costs the draft.
    }
  }, [answers, id, interview]);

  const answered = useMemo(
    () => answers.map((answer) => answer.trim().length > 0),
    [answers],
  );

  const total = interview?.questions.length ?? 0;
  const answeredCount = answered.filter(Boolean).length;

  const go = useCallback(
    (next: number) => {
      if (next < 0 || next >= total) return;
      setCurrent(next);
    },
    [total],
  );

  const submit = useCallback(async () => {
    if (!interview) return;
    const blanks = answered.filter((isAnswered) => !isAnswered).length;
    if (blanks > 0 && !confirmBlanks) {
      setConfirmBlanks(true);
      return;
    }
    setSubmitting(true);
    setSubmitError(null);
    try {
      const marked = await submitAnswers(id, answers);
      setInterview(marked);
      try {
        window.localStorage.removeItem(draftKey(id));
      } catch {
        // Nothing to do; the draft is harmless.
      }
      window.scrollTo({ top: 0 });
    } catch (caught) {
      setSubmitError(
        caught instanceof ApiError
          ? caught.message
          : "We couldn't mark your answers. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }, [answered, answers, confirmBlanks, id, interview]);

  // -- states ----------------------------------------------------------
  if (loadError) {
    return (
      <main className="mx-auto grid min-h-dvh w-full max-w-xl place-items-center px-6">
        <div className="text-center">
          <h1 className="text-[clamp(1.6rem,4vw,2.2rem)]">
            We couldn&rsquo;t open this interview
          </h1>
          <p className="mt-4 leading-relaxed text-[var(--muted)]">{loadError}</p>
          <a href="/" className="btn btn-primary mt-8 inline-flex px-4 py-2.5">
            Start a new interview
          </a>
        </div>
      </main>
    );
  }

  if (!interview) {
    return (
      <main className="mx-auto grid min-h-dvh w-full max-w-xl place-items-center px-6">
        <p className="text-[var(--muted)]">Loading your interview…</p>
      </main>
    );
  }

  const result = interview.result;
  if (interview.submitted && result) {
    return (
      <main className="min-h-dvh">
        <header className="mx-auto flex w-full max-w-3xl items-center justify-between px-6 py-5">
          <Logo />
          <ThemeToggle />
        </header>
        <MarksView
          interview={interview}
          result={result}
          topics={interview.topics ?? []}
        />
      </main>
    );
  }

  const question = interview.questions[current];
  if (!question) {
    return (
      <main className="mx-auto grid min-h-dvh place-items-center px-6">
        <p className="text-[var(--muted)]">This interview has no questions.</p>
      </main>
    );
  }

  const fn = question.function;
  const isLast = current === total - 1;
  const blanks = total - answeredCount;
  const slide = reduced ? 0 : 16;

  return (
    <main className="min-h-dvh">
      {/* A thin gradient progress bar at the very top. */}
      <div
        className="fixed inset-x-0 top-0 z-40 h-[2px] bg-[var(--line)]"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={answeredCount}
        aria-label="Questions answered"
      >
        <div
          className="progress-fill h-full"
          style={{ transform: `scaleX(${total > 0 ? answeredCount / total : 0})` }}
        />
      </div>

      <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-6 py-5">
        <Logo />
        <ThemeToggle />
      </header>

      <div className="mx-auto w-full max-w-6xl px-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <QuestionStepper
            count={total}
            current={current}
            answered={answered}
            onJump={go}
          />
          <p className="text-[13.5px] text-[var(--muted)]">
            {interview.repo} · {interview.sha.slice(0, 7)}
            {interview.mode === "practice" ? " · practice, not AI marked" : ""}
          </p>
        </div>

        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={current}
            initial={{ opacity: 0, y: slide }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: reduced ? 0 : -8 }}
            transition={{ duration: reduced ? 0 : 0.25, ease: [0.22, 1, 0.36, 1] }}
            className="mt-9"
          >
            <p className="text-[12.5px] text-[var(--muted)]">
              Question {current + 1} of {total}
              {question.kind ? ` · ${KIND_LABEL[question.kind] ?? question.kind}` : ""}
            </p>
            <h1 className="mt-2 max-w-[48ch] text-[clamp(1.3rem,2.8vw,1.75rem)] leading-tight">
              {question.question}
            </h1>

            <div className="mt-8 grid gap-7 lg:grid-cols-[1.05fr_1fr]">
              {fn ? (
                <CodeBlock
                  source={fn.source}
                  startLine={fn.line_start}
                  focusStart={question.line_start}
                  focusEnd={question.line_end}
                  path={fn.path}
                  repo={interview.repo}
                  sha={interview.sha}
                  shortened={fn.shortened}
                />
              ) : (
                <p className="text-[var(--muted)]">
                  The code for this question is unavailable.
                </p>
              )}

              <div className="min-w-0">
                <label
                  htmlFor="answer"
                  className="block text-[12.5px] font-medium text-[var(--muted)]"
                >
                  Your answer
                </label>
                <textarea
                  id="answer"
                  ref={answerRef}
                  value={answers[current] ?? ""}
                  onChange={(event) => {
                    const next = [...answers];
                    next[current] = event.target.value;
                    setAnswers(next);
                  }}
                  placeholder="Explain it the way you would to an interviewer."
                  rows={8}
                  className="mt-2 min-h-[190px] w-full resize-y rounded-[var(--radius-surface)] lg:min-h-[340px] border border-[var(--line)] bg-[var(--surface)] p-4 text-[15.5px] leading-relaxed text-[var(--text)] placeholder:text-[var(--muted)] focus:outline-none"
                />
                <p className="mt-2 text-[12.5px] text-[var(--muted)]">
                  Saved in this browser as you type.
                </p>
              </div>
            </div>
          </motion.div>
        </AnimatePresence>

        <div className="mt-10 flex flex-wrap items-center gap-4 border-t border-[var(--line)] pb-20 pt-6">
          <button
            type="button"
            onClick={() => go(current - 1)}
            disabled={current === 0}
            className="btn btn-secondary px-4 py-2.5"
          >
            Previous
          </button>

          {isLast ? (
            <button
              type="button"
              onClick={() => void submit()}
              disabled={submitting}
              className="btn btn-primary px-4 py-2.5"
            >
              {submitting
                ? "Marking your answers…"
                : confirmBlanks
                  ? "Hand in anyway"
                  : "Hand in answers"}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => go(current + 1)}
              className="btn btn-primary px-4 py-2.5"
            >
              Next question
            </button>
          )}

          {isLast && confirmBlanks && blanks > 0 && !submitting ? (
            <p role="alert" className="w-full text-[14.5px] text-[var(--muted)]">
              {blanks === 1
                ? "One question is still blank, and a blank answer scores zero."
                : `${blanks} questions are still blank, and a blank answer scores zero.`}
            </p>
          ) : null}

          {submitError ? (
            <p
              role="alert"
              className="card w-full px-4 py-3 text-[14px] leading-relaxed"
              style={{ borderColor: "var(--low)" }}
            >
              {submitError}
            </p>
          ) : null}
        </div>
      </div>
    </main>
  );
}
